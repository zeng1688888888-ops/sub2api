#!/usr/bin/env python3
"""Enable the external credential worker for the verified 0.2.37 deployment.

Run --check first. This intentionally supports only the existing single-file
Compose deployment shown in the accompanying instructions; ambiguous layouts
are rejected instead of guessed. Docker output may contain credentials and is
never copied to error messages.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

VERSION = "0.2.37"
COMMIT = "e21b087bbc06829ae2ddb16f0d6af2efd5356053"
API_IMAGE = "ghcr.io/zeng1688888888-ops/sub2api:0.2.37"
WORKER_IMAGE = "python:3.12-slim-bookworm"
WORKER_SHA256 = "ab8dd53624979b1bcf3b8df9fcb09b81523d63a25e4e43d538c74c970d7b2aba"
WORKER_URL = ("https://raw.githubusercontent.com/zeng1688888888-ops/sub2api/"
              + COMMIT + "/tools/openai_oauth_reauth_worker.py")
TOKEN_KEY = "OPENAI_REAUTH_WORKER_TOKEN"
API = "sub2api"
POSTGRES = "sub2api-postgres"
REDIS = "sub2api-redis"
BACKUP_RESERVE_BYTES = 2 * 1024 ** 3
PG_DUMP_COMMAND = ('PGPASSWORD="$POSTGRES_PASSWORD" exec pg_dump --format=custom --host=127.0.0.1 --port=5432 '
                   '--username="$POSTGRES_USER" --dbname="$POSTGRES_DB"')


class DeploymentError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise DeploymentError(message)


def env_dict(values):
    return dict(item.split("=", 1) for item in (values or []) if "=" in item)


def version_matches(output):
    return ("Sub2API " + VERSION + " (commit: " + COMMIT + ",") in output


def critical_files(root):
    """Hash persistent configuration/keys without exposing their contents."""
    data = root / "data"
    result = {}
    for path in data.rglob("*"):
        relative = path.relative_to(data)
        if path.is_file() and (path.name == "config.yaml" or "secrets" in relative.parts or path.suffix == ".key"):
            require(not path.is_symlink(), "Critical configuration/key path became a symlink.")
            result[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def size_bytes(value):
    if isinstance(value, int):
        return value
    match = re.fullmatch(r"(-?\d+)([kmgt]i?b?)?", str(value or "0"), re.IGNORECASE)
    require(match is not None, "Unsupported Compose memory limit format.")
    suffix = (match.group(2) or "").lower()
    return int(match.group(1)) * (1024 ** ("kmgt".index(suffix[0]) + 1) if suffix else 1)


def startup_value(config, key):
    """Normalize only absent Docker string defaults, never command lists."""
    value = config.get(key)
    if key in ("User", "WorkingDir") and value is None:
        return ""
    return value


def validate_runtime(base, api, image, root):
    """Reject configuration drift before recreating the existing API."""
    service = base["services"][API]
    require(api["Config"].get("Image") == service.get("image"), "API base image differs from Compose.")
    actual_env = env_dict(api["Config"].get("Env"))
    expected_env = env_dict(image["Config"].get("Env"))
    configured_env = service.get("environment", {})
    require(isinstance(configured_env, dict), "Unsupported Compose environment format.")
    require(all(value is not None for value in configured_env.values()),
            "Compose contains unresolved environment entries.")
    expected_env.update({key: str(value) for key, value in configured_env.items()})
    require(actual_env == expected_env,
            "API environment differs from Compose plus its original image defaults.")
    require(not actual_env.get(TOKEN_KEY, "").strip() and TOKEN_KEY not in configured_env,
            "A Worker token already exists; preserve and review that configuration.")
    require(actual_env.get("SERVER_PORT", "8080") == "8080", "Only API port 8080 is supported.")
    require(actual_env.get("DATA_DIR", "/app/data") == "/app/data", "Unexpected API DATA_DIR.")
    for compose_key, docker_key in (("entrypoint", "Entrypoint"), ("command", "Cmd"),
                                    ("working_dir", "WorkingDir"), ("user", "User")):
        # Compose null inherits the image; an explicit empty command/entrypoint
        # does not. Docker also inherits empty User/WorkingDir string settings.
        desired = service.get(compose_key)
        if docker_key == "Cmd" and desired is None and service.get("entrypoint") is not None:
            raise DeploymentError("API startup setting Cmd with an explicit Compose Entrypoint needs manual review.")
        if desired is None or (docker_key in ("User", "WorkingDir") and desired == ""):
            desired = startup_value(image["Config"], docker_key)
        require(startup_value(api["Config"], docker_key) == desired,
                "API startup setting " + docker_key + " differs from Compose or image defaults (values withheld).")
    mounts = api.get("Mounts", [])
    require(len(mounts) == 1 and mounts[0].get("Type") == "bind"
            and mounts[0].get("Destination") == "/app/data"
            and Path(mounts[0].get("Source", "")).resolve() == root / "data"
            and mounts[0].get("RW") is True, "Expected only ./data mounted read-write at /app/data.")
    volumes = service.get("volumes", [])
    require(len(volumes) == 1 and volumes[0].get("type") == "bind"
            and volumes[0].get("target") == "/app/data"
            and Path(volumes[0].get("source", "")).resolve() == root / "data"
            and not volumes[0].get("read_only", False), "Compose data mount differs from the running API.")
    require(not service.get("network_mode"), "Existing custom network_mode needs manual review.")
    declared_networks = service.get("networks", {})
    desired_networks = {base["networks"][name]["name"] for name in declared_networks}
    require(desired_networks == set(api["NetworkSettings"]["Networks"]),
            "API networks differ from Compose.")
    def host(value):
        return "0.0.0.0" if value in (None, "", "0.0.0.0") else value
    expected_ports = {(host(p.get("host_ip")), str(p["published"]),
                       str(p["target"]) + "/" + p.get("protocol", "tcp"))
                      for p in service.get("ports", [])}
    actual_ports = {(host(p.get("HostIp")), p["HostPort"], target)
                    for target, bindings in api["HostConfig"].get("PortBindings", {}).items()
                    for p in (bindings or [])}
    require(expected_ports == actual_ports, "API published ports differ from Compose.")
    runtime = api["HostConfig"]
    require(not service.get("deploy"), "Compose deploy resource settings need manual review.")
    restart = service.get("restart", "no")
    restart_name, _, retry_count = restart.partition(":")
    policy = runtime.get("RestartPolicy", {})
    require(policy.get("Name", "no") == restart_name
            and policy.get("MaximumRetryCount", 0) == int(retry_count or 0), "Runtime restart policy differs from Compose.")
    normalize_security = lambda values: sorted(value.removesuffix(":true") for value in (values or []))
    require(normalize_security(runtime.get("SecurityOpt")) == normalize_security(service.get("security_opt")),
            "Runtime security options differ from Compose.")
    for compose_key, runtime_key in (("cap_drop", "CapDrop"), ("cap_add", "CapAdd")):
        require(sorted(value.upper() for value in (service.get(compose_key) or []))
                == sorted(value.upper() for value in (runtime.get(runtime_key) or [])), "Runtime capabilities differ from Compose.")
    for compose_key, runtime_key in (("read_only", "ReadonlyRootfs"), ("privileged", "Privileged")):
        require(bool(service.get(compose_key, False)) == bool(runtime.get(runtime_key, False)), "Runtime privilege settings differ from Compose.")
    for compose_key, runtime_key in (("mem_limit", "Memory"), ("mem_reservation", "MemoryReservation"),
                                    ("memswap_limit", "MemorySwap")):
        require(size_bytes(service.get(compose_key, 0)) == (runtime.get(runtime_key) or 0), "Runtime memory limits differ from Compose.")
    for compose_key, runtime_key in (("cpu_period", "CpuPeriod"), ("cpu_quota", "CpuQuota"), ("cpu_shares", "CpuShares")):
        require(int(service.get(compose_key, 0)) == (runtime.get(runtime_key) or 0), "Runtime CPU limits differ from Compose.")
    require(int(float(service.get("cpus", 0)) * 1_000_000_000) == (runtime.get("NanoCpus") or 0)
            and service.get("cpuset", "") == runtime.get("CpusetCpus", ""), "Runtime CPU allocation differs from Compose.")
    expected_pids = service.get("pids_limit")
    actual_pids = runtime.get("PidsLimit")
    require((expected_pids is None and actual_pids in (None, 0, -1))
            or (expected_pids is not None and int(expected_pids) == actual_pids), "Runtime PID limit differs from Compose.")
    require(not runtime.get("Devices") and not service.get("devices"), "Custom device mappings need manual review.")
    expected_ulimits = {}
    for name, value in service.get("ulimits", {}).items():
        expected_ulimits[name] = (value, value) if isinstance(value, int) else (value["soft"], value["hard"])
    actual_ulimits = {value["Name"]: (value["Soft"], value["Hard"]) for value in (runtime.get("Ulimits") or [])}
    require(expected_ulimits == actual_ulimits, "Runtime ulimits differ from Compose.")


def validate_merged(base, merged, token, api_image):
    expected = copy.deepcopy(base)
    expected["services"][API]["image"] = api_image
    expected["services"][API].setdefault("environment", {})[TOKEN_KEY] = token
    worker = merged.get("services", {}).get("openai-reauth-worker", {})
    require(worker.get("environment", {}).get(TOKEN_KEY) == token,
            "Worker did not receive the shared token.")
    actual = copy.deepcopy(merged)
    actual.get("services", {}).pop("openai-reauth-worker", None)
    require(actual == expected, "Merged Compose changes more than the API image and Worker token.")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Deployment:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.compose = ["docker", "compose", "--project-name", API,
                        "--project-directory", str(self.root), "-f",
                        str(self.root / "docker-compose.yml")]
        self.backup = None

    def run(self, args, label, timeout=120, stdin=None, stdout=None, output_limit=None):
        child_options = {}
        if output_limit is not None:
            require(sys.platform.startswith("linux") and stdout is not None
                    and isinstance(output_limit, int) and output_limit > 0,
                    "Bounded backup output requires Linux and a positive file-size limit.")
            try:
                import resource
            except ImportError:
                raise DeploymentError("The backup file-size limit is unavailable on this host.") from None
            def limit_output_file():
                resource.setrlimit(resource.RLIMIT_FSIZE, (output_limit, output_limit))
            child_options["preexec_fn"] = limit_output_file
        try:
            result = subprocess.run(args, cwd=self.root, stdin=stdin,
                                    stdout=stdout if stdout is not None else subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=timeout, check=False, **child_options)
        except (OSError, subprocess.SubprocessError):
            raise DeploymentError(label + " could not complete.") from None
        require(result.returncode == 0, label + " failed; detailed output is withheld to protect credentials.")
        return result.stdout or b""

    def json(self, args, label):
        try:
            return json.loads(self.run(args, label))
        except (ValueError, UnicodeError):
            raise DeploymentError(label + " returned invalid JSON.") from None

    def inspect(self, name):
        values = self.json(["docker", "inspect", "--type", "container", name], "Inspect container " + name)
        require(len(values) == 1, "Expected one container: " + name)
        return values[0]

    def compose_json(self, extra=None):
        return self.json(self.compose + (extra or []) + ["config", "--format", "json"], "Resolve Compose")

    def estimate_backup_space(self, database_size, data_size):
        required_space = 2 * (database_size + data_size) + BACKUP_RESERVE_BYTES
        free_space = shutil.disk_usage(self.root).free
        measured_dump_bytes = None
        print("Backup space bytes: free=" + str(free_space) + " required=" + str(required_space)
              + " database_physical=" + str(database_size) + " data=" + str(data_size), flush=True)
        if free_space < required_space:
            print("Physical-size estimate exceeds free space. Measuring a fresh compressed database dump without saving it.", flush=True)
            measure = "set -eu; set -o pipefail; " + PG_DUMP_COMMAND + " | wc -c"
            output = self.run(["docker", "exec", POSTGRES, "sh", "-c", measure],
                              "Measure compressed database backup", timeout=1800)
            try:
                count = output.decode("ascii").strip()
            except UnicodeError:
                raise DeploymentError("Compressed backup measurement returned an invalid byte count.") from None
            require(re.fullmatch(r"[0-9]{1,20}", count) is not None,
                    "Compressed backup measurement returned an invalid byte count.")
            measured_dump_bytes = int(count)
            require(measured_dump_bytes > 0, "Compressed backup measurement returned an empty dump.")
            required_space = 2 * (measured_dump_bytes + data_size) + BACKUP_RESERVE_BYTES
            free_space = shutil.disk_usage(self.root).free
            print("Measured backup space bytes: free=" + str(free_space) + " required=" + str(required_space)
                  + " compressed_dump=" + str(measured_dump_bytes), flush=True)
        require(free_space >= required_space,
                "Insufficient free deployment disk space for backups and a 2 GiB reserve.")
        return required_space, measured_dump_bytes

    def preflight(self):
        require(sys.version_info >= (3, 10), "Python 3.10 or newer is required.")
        require(os.name == "posix" and os.geteuid() == 0, "Run this helper as root on the Linux Docker host.")
        require(self.root == Path("/opt/sub2api"), "This helper is limited to /opt/sub2api.")
        require(shutil.which("docker") is not None, "Docker CLI is missing.")
        for key in ("COMPOSE_FILE", "COMPOSE_ENV_FILES", "COMPOSE_PROFILES", "COMPOSE_PROJECT_NAME"):
            require(not os.environ.get(key), "Unset " + key + " before running this helper.")
        for name in ("docker-compose.yml", ".env"):
            path = self.root / name
            require(path.is_file() and not path.is_symlink(), "Expected a regular existing " + name + ".")
        env_text = (self.root / ".env").read_text(encoding="utf-8-sig")
        require(re.search(r"(?m)^\s*(?:export\s+)?COMPOSE_(?:FILE|ENV_FILES|PROFILES|PROJECT_NAME)\s*=", env_text) is None,
                "The .env file contains Compose control settings; review override loading first.")
        for name in ("docker-compose.override.yml", "docker-compose.override.yaml", "compose.override.yml",
                     "compose.override.yaml", "compose.yml", "compose.yaml", ".reauth-worker"):
            require(not os.path.lexists(self.root / name), "Existing " + name + " requires review; nothing was overwritten.")
        self.run(["docker", "compose", "version"], "Check Docker Compose")
        base = self.compose_json()
        require(set((API, "postgres", "redis")).issubset(base.get("services", {})),
                "Expected API, postgres and redis services in the existing Compose file.")
        require("openai-reauth-worker" not in base["services"], "A Worker service already exists.")
        api, pg, redis = (self.inspect(name) for name in (API, POSTGRES, REDIS))
        labels = api["Config"].get("Labels", {})
        require(labels.get("com.docker.compose.project") == API
                and labels.get("com.docker.compose.service") == API
                and labels.get("com.docker.compose.project.working_dir") == str(self.root)
                and labels.get("com.docker.compose.project.config_files") == str(self.root / "docker-compose.yml"),
                "The running API does not belong to the expected single-file Compose deployment.")
        require(api.get("State", {}).get("Running") and api["State"].get("Health", {}).get("Status") == "healthy",
                "The existing API must be running and healthy.")
        for container, service in ((pg, "postgres"), (redis, "redis")):
            cl = container["Config"].get("Labels", {})
            require(cl.get("com.docker.compose.project") == API and cl.get("com.docker.compose.service") == service
                    and container.get("State", {}).get("Running"), "Unexpected database or Redis container ownership/state.")
        config_hash = self.run(self.compose + ["config", "--hash", API], "Check Compose configuration hash").decode().split()
        require(len(config_hash) == 2 and config_hash[0] == API
                and labels.get("com.docker.compose.config-hash") == config_hash[1],
                "Compose hash differs from the running API (configuration drift or Compose version change); review first.")
        old_image = self.json(["docker", "image", "inspect", api["Image"]], "Inspect original API image")[0]
        validate_runtime(base, api, old_image, self.root)
        actual_version = self.run(["docker", "exec", API, "/app/sub2api", "-version"], "Check running API version").decode()
        # Some logging configurations write version output to stderr; use a static
        # in-container redirection and never print the raw version output.
        if not version_matches(actual_version):
            actual_version = self.run(["docker", "exec", API, "sh", "-c", "/app/sub2api -version 2>&1"],
                                      "Check running API version").decode()
        require(version_matches(actual_version), "Running API version/commit does not match the verified 0.2.37 build.")
        data = self.root / "data"
        require(data.is_dir() and not data.is_symlink(), "The existing data directory is missing or symlinked.")
        for path in data.rglob("*"):
            require(not path.is_symlink(), "The data directory contains symlinks; review backup coverage first.")
        api_env, pg_env = env_dict(api["Config"].get("Env")), env_dict(pg["Config"].get("Env"))
        for key in ("DATABASE_HOST", "DATABASE_PORT", "DATABASE_USER", "DATABASE_DBNAME", "DATABASE_PASSWORD"):
            require(bool(api_env.get(key)), "Explicit API database connection settings are required for a verified backup.")
        require(api_env["DATABASE_PORT"] == "5432", "Unexpected PostgreSQL port.")
        require(api_env["DATABASE_USER"] == pg_env.get("POSTGRES_USER")
                and api_env["DATABASE_DBNAME"] == pg_env.get("POSTGRES_DB")
                and api_env["DATABASE_PASSWORD"] == pg_env.get("POSTGRES_PASSWORD"),
                "API and PostgreSQL database credentials differ; backup target needs review.")
        pg_networks = pg["NetworkSettings"]["Networks"]
        aliases = {alias for network in pg_networks.values() for alias in (network.get("Aliases") or [])}
        require(api_env["DATABASE_HOST"] in aliases or api_env["DATABASE_HOST"] == POSTGRES,
                "API database host is not an alias of this PostgreSQL container.")
        query = ('PGPASSWORD="$DATABASE_PASSWORD" psql -h "$DATABASE_HOST" -p "$DATABASE_PORT" '
                 '-U "$DATABASE_USER" -d "$DATABASE_DBNAME" -At -F "|" '
                 '-c "select current_database(), current_user, inet_server_addr(), inet_server_port()"')
        identity = self.run(["docker", "exec", API, "sh", "-c", query], "Verify the API database backup target").decode().strip().split("|")
        pg_ips = {network.get("IPAddress") for network in pg_networks.values()}
        require(len(identity) == 4 and identity[0] == api_env["DATABASE_DBNAME"]
                and identity[1] == api_env["DATABASE_USER"] and identity[2] in pg_ips and identity[3] == "5432",
                "The API database connection did not resolve to the expected PostgreSQL container.")
        database_size_query = ('PGPASSWORD="$POSTGRES_PASSWORD" psql --host=127.0.0.1 --port=5432 '
                               '--username="$POSTGRES_USER" --dbname="$POSTGRES_DB" -At '
                               '-c "select pg_database_size(current_database())"')
        database_size = int(self.run(["docker", "exec", POSTGRES, "sh", "-c", database_size_query],
                                     "Estimate database backup space").decode().strip())
        data_size = sum(path.stat().st_size for path in data.rglob("*") if path.is_file())
        require(database_size > 0, "Could not estimate database backup size.")
        required_space, measured_dump_bytes = self.estimate_backup_space(database_size, data_size)
        # Keep effective config and inspect output only in memory during --check.
        return {"base": base, "api": api, "pg": pg, "redis": redis, "old_image": old_image,
                "critical_files": critical_files(self.root), "required_space": required_space,
                "measured_dump_bytes": measured_dump_bytes,
                "files": {name: (self.root / name).read_bytes() for name in ("docker-compose.yml", ".env")}}

    def unchanged(self, state):
        for name, original in state["files"].items():
            require((self.root / name).read_bytes() == original, "Deployment configuration changed during preparation.")
        for name, key in ((API, "api"), (POSTGRES, "pg"), (REDIS, "redis")):
            require(self.inspect(name)["Id"] == state[key]["Id"], "A deployment container changed during preparation.")
        require(self.compose_json() == state["base"], "Effective Compose configuration changed during preparation.")
        require(critical_files(self.root) == state["critical_files"], "Persistent configuration or encryption keys changed during preparation.")

    def create_backup(self, state):
        require(shutil.disk_usage(self.root).free >= state["required_space"], "Free disk space fell below the backup reserve.")
        self.backup = Path(tempfile.mkdtemp(prefix="reauth-backup-", dir=self.root))
        self.backup.chmod(0o700)
        for name, content in state["files"].items():
            (self.backup / name).write_bytes(content)
            (self.backup / name).chmod(0o600)
        # Preserve full effective configuration for recovery without disclosing it.
        (self.backup / "compose.effective.json").write_text(json.dumps(state["base"], indent=2), encoding="utf-8")
        (self.backup / "compose.effective.json").chmod(0o600)
        for key in ("api", "pg", "redis"):
            path = self.backup / (key + ".inspect.json")
            path.write_text(json.dumps(state[key], indent=2), encoding="utf-8")
            path.chmod(0o600)
        dump_path = self.backup / "postgres.dump"
        measured_dump_bytes = state.get("measured_dump_bytes")
        dump_limit = 2 * measured_dump_bytes if measured_dump_bytes is not None else None
        output_options = {"output_limit": dump_limit + 1} if dump_limit is not None else {}
        with dump_path.open("xb") as stream:
            self.run(["docker", "exec", POSTGRES, "sh", "-c", PG_DUMP_COMMAND], "Back up PostgreSQL",
                     timeout=1800, stdout=stream, **output_options)
        dump_size = dump_path.stat().st_size
        require(dump_size > 0, "PostgreSQL backup is empty.")
        require(dump_limit is None or dump_size <= dump_limit, "PostgreSQL backup exceeded its measured size allowance.")
        with dump_path.open("rb") as stream:
            self.run(["docker", "exec", "-i", POSTGRES, "pg_restore", "--list"], "Validate PostgreSQL backup", timeout=300, stdin=stream)
        data_backup = self.backup / "data.tar.gz"
        require(shutil.disk_usage(self.root).free >= BACKUP_RESERVE_BYTES,
                "Free disk space fell below the 2 GiB reserve before archiving application data.")
        with tarfile.open(data_backup, "w:gz") as archive:
            archive.add(self.root / "data", arcname="data", recursive=True)
        require(shutil.disk_usage(self.root).free >= BACKUP_RESERVE_BYTES,
                "Free disk space fell below the 2 GiB reserve after archiving application data.")
        with tarfile.open(data_backup, "r:gz") as archive:
            require(bool(archive.getmembers()), "Data archive is empty.")
            for member in archive:
                if member.isfile():
                    stream = archive.extractfile(member)
                    if stream:
                        while stream.read(1024 * 1024):
                            pass
            for name, digest in state["critical_files"].items():
                stream = archive.extractfile("data/" + name)
                require(stream is not None and hashlib.sha256(stream.read()).hexdigest() == digest,
                        "Archived configuration or key content differs from the preflight snapshot.")
        require(critical_files(self.root) == state["critical_files"], "Configuration or keys changed during the backup.")
        self.run(["docker", "cp", API + ":/app/sub2api", str(self.backup / "sub2api")], "Back up current API binary", timeout=300)
        for path in self.backup.iterdir():
            if path.is_file():
                path.chmod(0o600)
        require(shutil.disk_usage(self.root).free >= BACKUP_RESERVE_BYTES,
                "Free disk space fell below the 2 GiB reserve after completing backups.")
        print("Database, data, configuration and current binary backed up to: " + str(self.backup), flush=True)

    def apply(self, state):
        self.unchanged(state)
        print("Pulling and verifying the two runtime images; the existing service stays running.", flush=True)
        self.run(["docker", "pull", API_IMAGE], "Pull API 0.2.37 image", timeout=1800)
        self.run(["docker", "pull", WORKER_IMAGE], "Pull Worker Python runtime", timeout=1800)
        api_image = self.json(["docker", "image", "inspect", API_IMAGE], "Inspect target API image")[0]
        labels = api_image["Config"].get("Labels", {})
        require(labels.get("org.opencontainers.image.version") == VERSION
                and labels.get("org.opencontainers.image.revision") == COMMIT, "Target image version/revision label mismatch.")
        output = self.run(["docker", "run", "--rm", "--network", "none", "--read-only", "--entrypoint", "sh",
                           api_image["Id"], "-c", "/app/sub2api -version 2>&1"], "Verify target image binary", timeout=90).decode()
        require(version_matches(output), "Target image binary version/commit mismatch.")
        old_defaults = state["old_image"]["Config"]
        require(env_dict(api_image["Config"].get("Env")) == env_dict(old_defaults.get("Env")),
                "New image environment defaults differ; review before recreating the API.")
        for key in ("Entrypoint", "Cmd", "WorkingDir", "User"):
            require(startup_value(api_image["Config"], key) == startup_value(old_defaults, key),
                    "New image runtime default " + key + " differs from the old image; review before recreating the API.")
        worker_image = self.json(["docker", "image", "inspect", WORKER_IMAGE], "Inspect Worker runtime")[0]
        def digest_ref(image, prefix):
            prefixes = [prefix] if prefix != "python" else ["python", "docker.io/library/python"]
            references = [value for value in image.get("RepoDigests", [])
                          if any(value.startswith(item + "@sha256:") for item in prefixes)]
            require(len(references) == 1, "Expected one immutable image digest for " + prefix + ".")
            return references[0]
        api_ref = digest_ref(api_image, API_IMAGE.rsplit(":", 1)[0])
        worker_ref = digest_ref(worker_image, "python")
        try:
            request = urllib.request.Request(WORKER_URL, headers={"User-Agent": "sub2api-worker-setup"})
            with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
                worker_code = response.read(1_000_001)
        except Exception:
            raise DeploymentError("Download of the pinned Worker script failed.") from None
        require(hashlib.sha256(worker_code).hexdigest() == WORKER_SHA256, "Worker script checksum mismatch.")
        self.unchanged(state)
        self.create_backup(state)
        self.unchanged(state)
        worker_dir = self.root / ".reauth-worker"
        worker_dir.mkdir(mode=0o755)
        worker_dir.chmod(0o755)
        (worker_dir / "worker.py").write_bytes(worker_code)
        (worker_dir / "worker.py").chmod(0o644)
        token = secrets.token_hex(32)
        token_file = worker_dir / "worker.env"
        token_file.write_text(TOKEN_KEY + "=" + token + "\n", encoding="utf-8")
        token_file.chmod(0o600)
        self.run(["docker", "run", "--rm", "--network", "none", "--read-only", "--cap-drop", "ALL",
                  "--security-opt", "no-new-privileges:true", "--user", "10001:10001", "--env-file", str(token_file),
                  "-e", "PYTHONDONTWRITEBYTECODE=1", "--mount", "type=bind,source=" + str(worker_dir / "worker.py")
                  + ",target=/app/worker.py,readonly", "--entrypoint", "python", worker_ref, "/app/worker.py", "--check"],
                 "Validate Worker configuration offline", timeout=90)
        overlay = {"services": {
            API: {"image": api_ref, "env_file": [str(token_file)]},
            "openai-reauth-worker": {
                "image": worker_ref, "init": True, "user": "10001:10001", "restart": "unless-stopped",
                "depends_on": {API: {"condition": "service_started"}}, "network_mode": "service:" + API,
                "read_only": True, "cap_drop": ["ALL"], "security_opt": ["no-new-privileges:true"],
                "env_file": [str(token_file)],
                "environment": {"SUB2API_BASE_URL": "http://127.0.0.1:8080", "OPENAI_REAUTH_WORKER_ID": "service-worker",
                                "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"},
                "volumes": [str(worker_dir / "worker.py") + ":/app/worker.py:ro"],
                "entrypoint": ["python", "/app/worker.py"], "tmpfs": ["/tmp:size=16m,mode=1777"],
                "stop_grace_period": "15s"}}}
        candidate = self.backup / "worker-overlay.candidate.json"
        candidate.write_text(json.dumps(overlay, indent=2) + "\n", encoding="utf-8")
        candidate.chmod(0o600)
        merged = self.compose_json(["-f", str(candidate)])
        validate_merged(state["base"], merged, token, api_ref)
        self.unchanged(state)
        override = self.root / "docker-compose.override.yml"
        with override.open("x", encoding="utf-8") as stream:
            # JSON is a YAML subset and avoids interpolation/escaping surprises.
            stream.write(json.dumps(overlay, indent=2) + "\n")
        override.chmod(0o600)
        active = self.compose + ["-f", str(override)]
        final_config = self.json(active + ["config", "--format", "json"], "Validate final Compose overlay")
        validate_merged(state["base"], final_config, token, api_ref)
        self.unchanged(state)
        print("Recreating only the API with 0.2.37; a brief interruption is expected.", flush=True)
        self.run(active + ["up", "-d", "--no-deps", API], "Recreate API with verified image", timeout=300)
        for _ in range(60):
            current = self.inspect(API)
            if current.get("State", {}).get("Health", {}).get("Status") == "healthy":
                break
            time.sleep(2)
        else:
            raise DeploymentError("API did not become healthy. Worker was not started; backups and overlay are preserved.")
        output = self.run(["docker", "exec", API, "sh", "-c", "/app/sub2api -version 2>&1"], "Verify recreated API version").decode()
        require(version_matches(output), "Recreated API version mismatch; Worker was not started.")
        require(env_dict(current["Config"].get("Env")).get(TOKEN_KEY) == token, "Recreated API token mismatch.")
        for name, key in ((POSTGRES, "pg"), (REDIS, "redis")):
            require(self.inspect(name)["Id"] == state[key]["Id"], "A database or Redis container changed unexpectedly.")
        self.run(active + ["up", "-d", "--no-deps", "openai-reauth-worker"], "Start credential Worker", timeout=180)
        print("Worker start command completed. Check Credential Operations for Worker online, then retry one account.")
        print("Keep .reauth-worker and docker-compose.override.yml. The API image is pinned to verified 0.2.37.")
        print("Future image upgrades must also update this override; do not recreate using the old base image alone.")


def main(argv=None):
    if sys.version_info < (3, 10):
        print("ERROR: Python 3.10 or newer is required.", file=sys.stderr)
        return 1
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="read-only preflight (default)")
    mode.add_argument("--apply", action="store_true", help="back up and enable the Worker after all preflight checks")
    parser.add_argument("--directory", default="/opt/sub2api")
    args = parser.parse_args(argv)
    os.umask(0o077)
    deployment = Deployment(Path(args.directory))
    preflight_passed = False
    try:
        state = deployment.preflight()
        preflight_passed = True
        print("Preflight passed: API 0.2.37, existing Compose configuration, persistent data and database target verified.")
        if args.apply:
            deployment.apply(state)
        else:
            print("Read-only check completed. No files, containers or images were changed. Use --apply to back up and enable Worker.")
        return 0
    except (DeploymentError, OSError, ValueError, KeyError, TypeError, tarfile.TarError) as error:
        message = str(error) if isinstance(error, DeploymentError) else "Local file or configuration validation failed."
        print("ERROR: " + message, file=sys.stderr)
        if not preflight_passed:
            print("Preflight stopped; no deployment changes were made.", file=sys.stderr)
        else:
            if deployment.backup:
                print("Preserved backup directory: " + str(deployment.backup), file=sys.stderr)
            print("No automatic rollback was attempted. Preserve the backup/overlay and report this summary before retrying.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
