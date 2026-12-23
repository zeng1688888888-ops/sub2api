"""Regression tests for the existing-installation Worker deployment helper.

Docker results below model a web-updated API: the container was created from
0.2.24, while its executable is now 0.2.37. No Docker daemon is used by tests.
"""

from copy import deepcopy
import importlib.util
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from unittest.mock import Mock, patch


HELPER_PATH = Path(__file__).resolve().parents[1] / "enable_credential_worker.py"
SPEC = importlib.util.spec_from_file_location("enable_credential_worker", HELPER_PATH)
helper = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = helper
SPEC.loader.exec_module(helper)


OLD_IMAGE = "ghcr.io/zeng1688888888-ops/sub2api:0.2.24"
NEW_IMAGE = "ghcr.io/zeng1688888888-ops/sub2api:0.2.37"
TOKEN = "fixture-worker-token-" + "a" * 48
DATABASE_PASSWORD = "fixture-database-password-must-never-be-printed"
TOTP_KEY = "fixture-totp-encryption-key-must-remain-unchanged"
IMAGE_ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"}
FIXTURE_ROOT = Path("/opt/sub2api").resolve()


def deployment_fixture(root=FIXTURE_ROOT):
    """Return independent Compose, container-inspect and image-inspect objects."""
    environment = {
        "AUTO_SETUP": "true", "SERVER_HOST": "0.0.0.0", "SERVER_PORT": "8080",
        "DATABASE_HOST": "postgres", "DATABASE_PORT": "5432",
        "DATABASE_USER": "sub2api", "DATABASE_DBNAME": "sub2api",
        "DATABASE_PASSWORD": DATABASE_PASSWORD, "DATABASE_SSLMODE": "disable",
        "REDIS_HOST": "redis", "REDIS_PORT": "6379",
        "JWT_SECRET": "fixture-jwt-secret-preserved", "TOTP_ENCRYPTION_KEY": TOTP_KEY,
    }
    config = {
        "name": "sub2api",
        "services": {
            "sub2api": {
                "image": OLD_IMAGE, "container_name": "sub2api",
                "environment": environment, "restart": "unless-stopped",
                "networks": {"default": None},
                "ports": [{"mode": "ingress", "target": 8080, "published": "8080", "protocol": "tcp"}],
                "volumes": [{"type": "bind", "source": str(root / "data"), "target": "/app/data", "bind": {"create_host_path": True}}],
                "security_opt": ["no-new-privileges:true"],
            },
            "postgres": {"image": "postgres:18-alpine", "container_name": "sub2api-postgres"},
            "redis": {"image": "redis:8-alpine", "container_name": "sub2api-redis"},
        },
        "networks": {"default": {"name": "sub2api_default"}},
    }
    image = {
        "Id": "sha256:" + "2" * 64,
        "Config": {
            "Env": [f"{key}={value}" for key, value in IMAGE_ENV.items()],
            "Entrypoint": ["/app/docker-entrypoint.sh"], "Cmd": ["/app/sub2api"],
            "WorkingDir": "/app", "User": "",
        },
    }
    api = {
        "Id": "a" * 64, "Name": "/sub2api", "Image": image["Id"],
        "Config": {
            **deepcopy(image["Config"]), "Image": OLD_IMAGE,
            "Env": [f"{key}={value}" for key, value in {**IMAGE_ENV, **environment}.items()],
            "Labels": {
                "com.docker.compose.project": "sub2api",
                "com.docker.compose.service": "sub2api",
                "com.docker.compose.project.working_dir": str(root),
                "com.docker.compose.project.config_files": str(root / "docker-compose.yml"),
                "com.docker.compose.config-hash": "f" * 64,
            },
        },
        "State": {"Status": "running", "Running": True, "Health": {"Status": "healthy"}},
        "Mounts": [{"Type": "bind", "Source": str(root / "data"), "Destination": "/app/data", "Mode": "rw", "RW": True}],
        "HostConfig": {
            "NetworkMode": "sub2api_default", "RestartPolicy": {"Name": "unless-stopped", "MaximumRetryCount": 0},
            "PortBindings": {"8080/tcp": [{"HostIp": "", "HostPort": "8080"}]},
            "SecurityOpt": ["no-new-privileges:true"], "ReadonlyRootfs": False,
            "Privileged": False, "CapAdd": None, "CapDrop": None,
        },
        "NetworkSettings": {"Networks": {"sub2api_default": {"IPAddress": "172.20.0.2", "Aliases": ["sub2api"]}}},
    }
    return config, api, image


class RuntimeValidationTests(unittest.TestCase):
    def test_accepts_web_updated_container_configuration(self):
        base, api, image = deployment_fixture()
        helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_accepts_empty_runtime_user_when_image_user_is_unset(self):
        for image_user in ("missing", None):
            with self.subTest(image_user=image_user):
                base, api, image = deployment_fixture()
                if image_user == "missing":
                    image["Config"].pop("User")
                else:
                    image["Config"]["User"] = None
                api["Config"]["User"] = ""
                helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_accepts_site_null_startup_fields_and_unset_image_user(self):
        for image_user in ("missing", None):
            with self.subTest(image_user=image_user):
                base, api, image = deployment_fixture()
                base["services"]["sub2api"].update(entrypoint=None, command=None)
                if image_user == "missing":
                    image["Config"].pop("User")
                else:
                    image["Config"]["User"] = None
                api["Config"]["User"] = ""
                helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_empty_compose_user_and_working_dir_inherit_nonempty_image_defaults(self):
        for compose_value in (None, ""):
            for compose_field, docker_field, value in (
                ("user", "User", "10001:10001"),
                ("working_dir", "WorkingDir", "/var/lib/sub2api"),
            ):
                with self.subTest(field=compose_field, compose_value=compose_value):
                    base, api, image = deployment_fixture()
                    base["services"]["sub2api"][compose_field] = compose_value
                    image["Config"][docker_field] = value
                    api["Config"][docker_field] = value
                    helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_explicit_empty_startup_lists_do_not_inherit_image_defaults(self):
        for compose_field, docker_field in (("entrypoint", "Entrypoint"), ("command", "Cmd")):
            with self.subTest(field=compose_field):
                base, api, image = deployment_fixture()
                base["services"]["sub2api"][compose_field] = []
                # The container still uses the image default; explicit [] would
                # clear it when recreated, so these configurations are not equal.
                with self.assertRaises(helper.DeploymentError) as raised:
                    helper.validate_runtime(base, api, image, FIXTURE_ROOT)
                self.assertIn(docker_field.lower(), str(raised.exception).lower().replace("_", ""))

    def test_custom_entrypoint_with_null_command_does_not_inherit_image_command(self):
        base, api, image = deployment_fixture()
        custom_entrypoint = ["/app/custom-entrypoint"]
        base["services"]["sub2api"].update(entrypoint=custom_entrypoint, command=None)
        api["Config"]["Entrypoint"] = custom_entrypoint
        # A non-null Compose entrypoint changes how the image command applies.
        # Accepting the unchanged image Cmd here would conceal a real change.
        with self.assertRaises(helper.DeploymentError):
            helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_rejects_nonempty_runtime_user_when_image_user_is_unset(self):
        for image_user in ("missing", None, ""):
            with self.subTest(image_user=image_user):
                base, api, image = deployment_fixture()
                if image_user == "missing":
                    image["Config"].pop("User")
                else:
                    image["Config"]["User"] = image_user
                api["Config"]["User"] = TOKEN
                with self.assertRaises(helper.DeploymentError) as raised:
                    helper.validate_runtime(base, api, image, FIXTURE_ROOT)
                self.assertIn("user", str(raised.exception).lower())
                self.assertNotIn(TOKEN, str(raised.exception))

    def test_startup_drift_reports_field_without_exposing_values(self):
        changes = (
            ("User", DATABASE_PASSWORD, TOKEN),
            ("Cmd", ["/app/sub2api", DATABASE_PASSWORD], ["/app/sub2api", TOKEN]),
            ("Entrypoint", ["/app/entrypoint", DATABASE_PASSWORD], ["/app/entrypoint", TOKEN]),
            ("WorkingDir", "/app/" + DATABASE_PASSWORD, "/app/" + TOKEN),
        )
        for field, image_value, runtime_value in changes:
            with self.subTest(field=field):
                base, api, image = deployment_fixture()
                image["Config"][field] = image_value
                api["Config"][field] = runtime_value
                with self.assertRaises(helper.DeploymentError) as raised:
                    helper.validate_runtime(base, api, image, FIXTURE_ROOT)
                message = str(raised.exception)
                self.assertIn(field.lower(), message.lower().replace("_", ""))
                self.assertNotIn(TOKEN, message)
                self.assertNotIn(DATABASE_PASSWORD, message)

    def test_rejects_environment_drift_without_disclosing_secrets(self):
        base, api, image = deployment_fixture()
        base["services"]["sub2api"]["environment"]["DATABASE_PASSWORD"] = "changed-secret"
        with self.assertRaises(helper.DeploymentError) as raised:
            helper.validate_runtime(base, api, image, FIXTURE_ROOT)
        self.assertNotIn(DATABASE_PASSWORD, str(raised.exception))
        self.assertNotIn("changed-secret", str(raised.exception))

    def test_rejects_changed_data_directory(self):
        base, api, image = deployment_fixture()
        base["services"]["sub2api"]["volumes"][0]["source"] = "/opt/empty-data"
        with self.assertRaises(helper.DeploymentError):
            helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_rejects_published_port_drift(self):
        base, api, image = deployment_fixture()
        api["HostConfig"]["PortBindings"]["8080/tcp"][0]["HostPort"] = "9090"
        with self.assertRaises(helper.DeploymentError):
            helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_rejects_missing_or_additional_runtime_environment(self):
        for change in ("remove", "add"):
            with self.subTest(change=change):
                base, api, image = deployment_fixture()
                if change == "remove":
                    api["Config"]["Env"] = [item for item in api["Config"]["Env"] if not item.startswith("TOTP_ENCRYPTION_KEY=")]
                else:
                    api["Config"]["Env"].append("DATABASE_SCHEMA=custom")
                with self.assertRaises(helper.DeploymentError):
                    helper.validate_runtime(base, api, image, FIXTURE_ROOT)

    def test_rejects_existing_worker_token_instead_of_rotating_it(self):
        base, api, image = deployment_fixture()
        base["services"]["sub2api"]["environment"][helper.TOKEN_KEY] = TOKEN
        api["Config"]["Env"].append(helper.TOKEN_KEY + "=" + TOKEN)
        with self.assertRaises(helper.DeploymentError) as raised:
            helper.validate_runtime(base, api, image, FIXTURE_ROOT)
        self.assertNotIn(TOKEN, str(raised.exception))


class MergedConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.base, _, _ = deployment_fixture()
        self.merged = deepcopy(self.base)
        self.merged["services"]["sub2api"]["image"] = NEW_IMAGE
        self.merged["services"]["sub2api"]["environment"][helper.TOKEN_KEY] = TOKEN
        self.merged["services"]["openai-reauth-worker"] = {"environment": {helper.TOKEN_KEY: TOKEN}}

    def test_accepts_only_intended_api_image_and_shared_token_change(self):
        helper.validate_merged(self.base, self.merged, TOKEN, NEW_IMAGE)
        self.assertEqual(self.base["services"]["sub2api"]["image"], OLD_IMAGE)
        self.assertNotIn(helper.TOKEN_KEY, self.base["services"]["sub2api"]["environment"])

    def test_rejects_database_redis_volume_and_encryption_changes(self):
        mutations = (
            lambda data: data["services"]["postgres"].update(image="postgres:19-alpine"),
            lambda data: data["services"]["redis"].update(command=["redis-server", "--save", ""]),
            lambda data: data["services"]["sub2api"]["volumes"][0].update(source="/opt/new-empty-data"),
            lambda data: data["services"]["sub2api"]["environment"].update(TOTP_ENCRYPTION_KEY="replacement-key"),
        )
        for change in mutations:
            with self.subTest(change=change):
                merged = deepcopy(self.merged)
                change(merged)
                with self.assertRaises(helper.DeploymentError) as raised:
                    helper.validate_merged(self.base, merged, TOKEN, NEW_IMAGE)
                self.assertNotIn(TOKEN, str(raised.exception))
                self.assertNotIn(TOTP_KEY, str(raised.exception))

    def test_rejects_worker_token_mismatch(self):
        self.merged["services"]["openai-reauth-worker"]["environment"][helper.TOKEN_KEY] = "wrong-token"
        with self.assertRaises(helper.DeploymentError):
            helper.validate_merged(self.base, self.merged, TOKEN, NEW_IMAGE)


class CommandAndCliTests(unittest.TestCase):
    def test_subprocess_failure_redacts_output_and_credentials(self):
        deployment = helper.Deployment(FIXTURE_ROOT)
        result = subprocess.CompletedProcess(["docker", "inspect"], 1, stdout=TOKEN.encode(), stderr=DATABASE_PASSWORD.encode())
        with patch.object(helper.subprocess, "run", return_value=result):
            with self.assertRaises(helper.DeploymentError) as raised:
                deployment.run(["docker", "inspect", "sub2api"], "Inspect API")
        self.assertIn("Inspect API", str(raised.exception))
        self.assertNotIn(TOKEN, str(raised.exception))
        self.assertNotIn(DATABASE_PASSWORD, str(raised.exception))

    def test_default_and_explicit_check_do_not_apply_or_write(self):
        for args in ([], ["--check"]):
            with self.subTest(args=args):
                deployment = Mock()
                deployment.preflight.return_value = {"secret": TOKEN}
                deployment.backup = None
                output = io.StringIO()
                with patch.object(helper, "Deployment", return_value=deployment), \
                        patch.object(Path, "write_bytes", side_effect=AssertionError("check wrote a file")), \
                        patch.object(Path, "write_text", side_effect=AssertionError("check wrote a file")), \
                        patch.object(helper.subprocess, "run", side_effect=AssertionError("unexpected process")), \
                        redirect_stdout(output):
                    self.assertEqual(helper.main(args), 0)
                deployment.preflight.assert_called_once()
                deployment.apply.assert_not_called()
                self.assertNotIn(TOKEN, output.getvalue())

    def test_preflight_failure_prevents_apply(self):
        deployment = Mock()
        deployment.preflight.side_effect = helper.DeploymentError("Compose configuration drift.")
        deployment.backup = None
        output = io.StringIO()
        with patch.object(helper, "Deployment", return_value=deployment), redirect_stderr(output):
            self.assertEqual(helper.main(["--apply"]), 1)
        deployment.apply.assert_not_called()
        message = output.getvalue().lower()
        self.assertIn("preflight", message)
        self.assertIn("no deployment changes", message)
        self.assertNotIn("backup/overlay", message)
        self.assertNotIn("preserved backup directory", message)


class BackupSpaceEstimationTests(unittest.TestCase):
    DATABASE_BYTES = 21_747_160_767
    DATA_BYTES = 85_418_398
    FREE_BYTES = 18_157_715_456
    MEASURED_BYTES = 1_401_241_878
    REQUIRED_BYTES = 5_120_804_200

    def setUp(self):
        self.deployment = helper.Deployment(FIXTURE_ROOT)
        self.output = io.StringIO()

    def test_physical_size_fast_path_does_not_measure_a_dump(self):
        required = 2 * (1_000_000 + 50_000) + 2 * 1024 ** 3
        with patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=required + 1)), \
                patch.object(self.deployment, "run") as run:
            self.assertEqual(self.deployment.estimate_backup_space(1_000_000, 50_000), (required, None))
        run.assert_not_called()

    def test_site_compressed_measurement_allows_backup_without_writing_a_dump(self):
        with patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=self.FREE_BYTES)) as disk_usage, \
                patch.object(self.deployment, "run", return_value=f"{self.MEASURED_BYTES}\n".encode()) as run, \
                redirect_stdout(self.output):
            self.assertEqual(self.deployment.estimate_backup_space(self.DATABASE_BYTES, self.DATA_BYTES),
                             (self.REQUIRED_BYTES, self.MEASURED_BYTES))
        self.assertGreaterEqual(disk_usage.call_count, 2)
        run.assert_called_once()
        args, label = run.call_args.args[:2]
        self.assertEqual(args[:3], ["docker", "exec", helper.POSTGRES])
        self.assertEqual(label, "Measure compressed database backup")
        self.assertIn("set -o pipefail", args[-1])
        self.assertIn("pg_dump", args[-1])
        self.assertIn("--format=custom", args[-1])
        self.assertIn("wc -c", args[-1])
        self.assertIsNone(run.call_args.kwargs.get("stdout"))
        self.assertNotIn(DATABASE_PASSWORD, self.output.getvalue())

    def test_measurement_process_failure_does_not_accept_partial_counter(self):
        with patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=self.FREE_BYTES)), \
                patch.object(self.deployment, "run", side_effect=helper.DeploymentError("Measurement failed.")), \
                redirect_stdout(self.output):
            with self.assertRaises(helper.DeploymentError):
                self.deployment.estimate_backup_space(self.DATABASE_BYTES, self.DATA_BYTES)

    @unittest.skipUnless(sys.platform.startswith("linux") and Path("/bin/bash").is_file(),
                         "Pipeline exit-status check requires Linux bash")
    def test_real_measurement_pipeline_rejects_failed_dump_despite_numeric_counter(self):
        completed = []
        real_subprocess_run = subprocess.run
        with tempfile.TemporaryDirectory() as directory:
            deployment = helper.Deployment(Path(directory))
            real_run = deployment.run

            def run_shell(args, label, **kwargs):
                self.assertEqual(args[:5], ["docker", "exec", helper.POSTGRES, "sh", "-c"])
                return real_run(["/bin/bash", "-c", args[-1]], label, **kwargs)

            def record_result(*args, **kwargs):
                result = real_subprocess_run(*args, **kwargs)
                completed.append(result)
                return result

            with patch.object(helper, "PG_DUMP_COMMAND", "(printf abc; exit 7)"), \
                    patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=self.FREE_BYTES)), \
                    patch.object(deployment, "run", side_effect=run_shell), \
                    patch.object(helper.subprocess, "run", side_effect=record_result), redirect_stdout(self.output):
                with self.assertRaises(helper.DeploymentError):
                    deployment.estimate_backup_space(self.DATABASE_BYTES, self.DATA_BYTES)
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0].stdout.strip(), b"3")
        self.assertEqual(completed[0].returncode, 7)

    def test_rejects_empty_zero_negative_or_malformed_measurements(self):
        for counter in (b"", b"0\n", b"-1\n", b"1.5\n", b"1 2\n", b"1\n2\n", b"\xff", TOKEN.encode()):
            with self.subTest(counter=counter), \
                    patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=self.FREE_BYTES)), \
                    patch.object(self.deployment, "run", return_value=counter), redirect_stdout(self.output):
                with self.assertRaises(helper.DeploymentError) as raised:
                    self.deployment.estimate_backup_space(self.DATABASE_BYTES, self.DATA_BYTES)
                self.assertNotIn(TOKEN, str(raised.exception))

    def test_rechecks_space_after_measurement_and_rejects_space_drop(self):
        with patch.object(helper.shutil, "disk_usage", side_effect=[
            SimpleNamespace(free=self.FREE_BYTES), SimpleNamespace(free=self.REQUIRED_BYTES - 1),
        ]) as disk_usage, patch.object(self.deployment, "run", return_value=f"{self.MEASURED_BYTES}\n".encode()), \
                redirect_stdout(self.output):
            with self.assertRaises(helper.DeploymentError):
                self.deployment.estimate_backup_space(self.DATABASE_BYTES, self.DATA_BYTES)
        self.assertEqual(disk_usage.call_count, 2)

    def test_rejects_a_measured_backup_that_still_exceeds_available_space(self):
        with patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=self.FREE_BYTES)), \
                patch.object(self.deployment, "run", return_value=b"18000000000\n"), redirect_stdout(self.output):
            with self.assertRaises(helper.DeploymentError):
                self.deployment.estimate_backup_space(self.DATABASE_BYTES, self.DATA_BYTES)


@unittest.skipUnless(sys.platform.startswith("linux"), "RLIMIT_FSIZE backup limiting requires Linux")
class LimitedDumpProcessTests(unittest.TestCase):
    def test_real_child_is_limited_without_changing_parent_limits(self):
        import resource
        parent_limits = resource.getrlimit(resource.RLIMIT_FSIZE)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "partial.dump"
            deployment = helper.Deployment(Path(directory))
            with target.open("xb") as stream:
                with self.assertRaises(helper.DeploymentError):
                    deployment.run([sys.executable, "-c", "import os; os.write(1, b'x' * 4096); os.write(1, b'x')"],
                                   "Limited dump", stdout=stream, output_limit=129)
            self.assertGreater(target.stat().st_size, 0)
            self.assertLessEqual(target.stat().st_size, 129)
        self.assertEqual(resource.getrlimit(resource.RLIMIT_FSIZE), parent_limits)

    def test_output_below_limit_is_retained_intact(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "small.dump"
            deployment = helper.Deployment(Path(directory))
            with target.open("xb") as stream:
                deployment.run([sys.executable, "-c", "import os; os.write(1, b'PGDMP-small-fixture')"],
                               "Small dump", stdout=stream, output_limit=129)
            self.assertEqual(target.read_bytes(), b"PGDMP-small-fixture")


class ReadOnlyPreflightTests(unittest.TestCase):
    def test_real_preflight_only_inspects_existing_deployment(self):
        self.assert_preflight_is_readonly(compressed_fallback=False)

    def test_compressed_measurement_preflight_leaves_files_and_services_unchanged(self):
        self.assert_preflight_is_readonly(compressed_fallback=True)

    def assert_preflight_is_readonly(self, compressed_fallback):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            (root / "data" / "secrets").mkdir(parents=True)
            (root / "data" / "secrets" / "credential-operations.key").write_text("existing-key")
            (root / "docker-compose.yml").write_text("services: {}\n")
            (root / ".env").write_text("JWT_SECRET=existing-secret\n")
            base, api, image = deployment_fixture(root)
            pg = {
                "Id": "p" * 64,
                "Config": {
                    "Labels": {"com.docker.compose.project": "sub2api", "com.docker.compose.service": "postgres"},
                    "Env": ["POSTGRES_USER=sub2api", "POSTGRES_DB=sub2api", "POSTGRES_PASSWORD=" + DATABASE_PASSWORD],
                },
                "State": {"Running": True},
                "NetworkSettings": {"Networks": {"sub2api_default": {"IPAddress": "172.20.0.3", "Aliases": ["postgres", "sub2api-postgres"]}}},
            }
            redis = {
                "Id": "r" * 64,
                "Config": {"Labels": {"com.docker.compose.project": "sub2api", "com.docker.compose.service": "redis"}},
                "State": {"Running": True},
            }
            inspections = {"sub2api": api, "sub2api-postgres": pg, "sub2api-redis": redis}
            calls = []
            def run(args, label, **kwargs):
                calls.append(list(args))
                if args == ["docker", "compose", "version"]:
                    return b"Docker Compose version v2.30.0\n"
                if args[:4] == ["docker", "inspect", "--type", "container"]:
                    return json.dumps([inspections[args[-1]]]).encode()
                if args[:3] == ["docker", "image", "inspect"]:
                    return json.dumps([image]).encode()
                if args[-3:] == ["config", "--format", "json"]:
                    return json.dumps(base).encode()
                if args[-3:] == ["config", "--hash", "sub2api"]:
                    return ("sub2api " + "f" * 64).encode()
                if label == "Check running API version":
                    return ("Sub2API " + helper.VERSION + " (commit: " + helper.COMMIT + ", built: test)").encode()
                if label == "Verify the API database backup target":
                    return b"sub2api|sub2api|172.20.0.3|5432\n"
                if label == "Estimate database backup space":
                    return b"21747160767\n" if compressed_fallback else b"1000000\n"
                if label == "Measure compressed database backup":
                    self.assertTrue(compressed_fallback)
                    self.assertIsNone(kwargs.get("stdout"))
                    return b"1401241878\n"
                self.fail("Unexpected command in read-only preflight: " + label)
            def path(value):
                return root if str(value) == "/opt/sub2api" else Path(value)
            files_before = {item.relative_to(root): item.read_bytes() for item in root.rglob("*") if item.is_file()}
            deployment = helper.Deployment(root)
            os_facade = SimpleNamespace(name="posix", geteuid=lambda: 0, environ={}, path=os.path)
            with patch.object(helper, "os", os_facade), patch.object(helper, "Path", side_effect=path), \
                    patch.object(helper.shutil, "which", return_value="/usr/bin/docker"), \
                    patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=20 * 1024 ** 3)), \
                    patch.object(deployment, "run", side_effect=run), \
                    patch.object(helper.urllib.request, "build_opener", side_effect=AssertionError("preflight downloaded content")):
                state = deployment.preflight()
            files_after = {item.relative_to(root): item.read_bytes() for item in root.rglob("*") if item.is_file()}
            self.assertEqual(files_before, files_after)
            self.assertEqual(state["api"]["Id"], api["Id"])
            self.assertEqual(set(state["critical_files"]), {"secrets/credential-operations.key"})
            self.assertEqual(state["measured_dump_bytes"], 1_401_241_878 if compressed_fallback else None)
            self.assertFalse(any(any(command in call for command in ("up", "down", "pull", "run", "cp")) for call in calls), calls)


class ApplyWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / "data" / "secrets").mkdir(parents=True)
        (self.root / "data" / "secrets" / "credential-operations.key").write_bytes(b"persisted-credential-encryption-key")
        (self.root / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")
        (self.root / ".env").write_text("JWT_SECRET=preserve-me\n", encoding="utf-8")
        base, api, old_image = deployment_fixture(self.root)
        self.state = {
            "base": base, "api": api, "old_image": old_image,
            "pg": {"Id": "p" * 64}, "redis": {"Id": "r" * 64},
            "files": {name: (self.root / name).read_bytes() for name in ("docker-compose.yml", ".env")},
            "required_space": 1024 * 1024,
            "measured_dump_bytes": None,
            "critical_files": helper.critical_files(self.root),
        }
        self.deployment = helper.Deployment(self.root)
        self.calls = []
        self.output_limits = []
        self.dump_bytes = b"PGDMP-fixture-database-backup"
        self.worker_bytes = b"# fixture Worker script\n"
        self.version_output = ("Sub2API " + helper.VERSION + " (commit: " + helper.COMMIT + ", built: fixture)\n").encode()
        self.bad_version = False
        self.fail_label = None
        self.api_ref = NEW_IMAGE.rsplit(":", 1)[0] + "@sha256:" + "3" * 64
        self.new_image = deepcopy(old_image)
        self.new_image.update(Id="sha256:" + "3" * 64, RepoDigests=[self.api_ref])
        self.new_image["Config"]["Labels"] = {
            "org.opencontainers.image.version": helper.VERSION,
            "org.opencontainers.image.revision": helper.COMMIT,
        }
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(self.deployment, "unchanged"))
        self.stack.enter_context(patch.object(self.deployment, "run", side_effect=self.fake_run))
        self.stack.enter_context(patch.object(self.deployment, "json", side_effect=self.fake_json))
        self.stack.enter_context(patch.object(self.deployment, "compose_json", side_effect=self.fake_compose_json))
        self.stack.enter_context(patch.object(self.deployment, "inspect", side_effect=self.fake_inspect))
        self.stack.enter_context(patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=20 * 1024 ** 3)))
        self.stack.enter_context(patch.object(helper.secrets, "token_hex", return_value=TOKEN))
        self.stack.enter_context(patch.object(helper, "WORKER_SHA256", hashlib.sha256(self.worker_bytes).hexdigest()))
        response = Mock()
        response.__enter__ = Mock(return_value=io.BytesIO(self.worker_bytes))
        response.__exit__ = Mock(return_value=False)
        opener = Mock()
        opener.open.return_value = response
        self.stack.enter_context(patch.object(helper.urllib.request, "build_opener", return_value=opener))
        self.output = io.StringIO()
        self.stack.enter_context(redirect_stdout(self.output))

    def fake_run(self, args, label, timeout=120, stdin=None, stdout=None, output_limit=None):
        self.calls.append(list(args))
        if output_limit is not None:
            self.output_limits.append((label, output_limit))
        if label == self.fail_label:
            raise helper.DeploymentError(label + " failed.")
        if "version" in label.lower():
            return b"Sub2API 0.2.24 (commit: old)" if self.bad_version else self.version_output
        if label == "Verify target image binary":
            return b"Sub2API 0.2.24 (commit: old)" if self.bad_version else self.version_output
        if label == "Back up PostgreSQL":
            stdout.write(self.dump_bytes)
        if label == "Back up current API binary":
            Path(args[-1]).write_bytes(b"fixture-0.2.37-binary")
        return b""

    def fake_json(self, args, label):
        if args[:3] == ["docker", "image", "inspect"]:
            if args[-1] == helper.API_IMAGE:
                return [deepcopy(self.new_image)]
            return [{"Id": "sha256:" + "4" * 64, "RepoDigests": ["python@sha256:" + "4" * 64]}]
        if label == "Validate final Compose overlay":
            return self.fake_compose_json(["-f", str(self.root / "docker-compose.override.yml")])
        self.fail("unexpected JSON request: " + label)

    def fake_compose_json(self, extra=None):
        if not extra:
            return deepcopy(self.state["base"])
        overlay = json.loads(Path(extra[-1]).read_text(encoding="utf-8"))
        merged = deepcopy(self.state["base"])
        merged["services"]["sub2api"]["image"] = overlay["services"]["sub2api"]["image"]
        merged["services"]["sub2api"]["environment"][helper.TOKEN_KEY] = TOKEN
        merged["services"]["openai-reauth-worker"] = deepcopy(overlay["services"]["openai-reauth-worker"])
        merged["services"]["openai-reauth-worker"].pop("env_file")
        merged["services"]["openai-reauth-worker"]["environment"][helper.TOKEN_KEY] = TOKEN
        return merged

    def fake_inspect(self, name):
        if name == helper.API:
            api = deepcopy(self.state["api"])
            api["Config"]["Env"].append(helper.TOKEN_KEY + "=" + TOKEN)
            return api
        return deepcopy(self.state["pg" if name == helper.POSTGRES else "redis"])

    def assert_no_service_changes(self):
        self.assertFalse(any("up" in call or "down" in call for call in self.calls), self.calls)
        self.assertFalse((self.root / "docker-compose.override.yml").exists())
        self.assertFalse((self.root / ".reauth-worker").exists())

    def test_incorrect_image_binary_stops_before_backup_or_recreation(self):
        self.bad_version = True
        with self.assertRaises(helper.DeploymentError):
            self.deployment.apply(self.state)
        self.assert_no_service_changes()
        self.assertIsNone(self.deployment.backup)

    def test_equivalent_unset_image_user_defaults_allow_apply(self):
        self.state["old_image"]["Config"]["User"] = None
        self.new_image["Config"]["User"] = ""
        self.deployment.apply(self.state)
        self.assertEqual([call[-1] for call in self.calls if "up" in call], ["sub2api", "openai-reauth-worker"])

    def test_nonempty_new_image_user_stops_before_backup_or_recreation(self):
        self.state["old_image"]["Config"]["User"] = None
        self.new_image["Config"]["User"] = TOKEN
        with self.assertRaises(helper.DeploymentError) as raised:
            self.deployment.apply(self.state)
        self.assertIn("user", str(raised.exception).lower())
        self.assertNotIn(TOKEN, str(raised.exception))
        self.assert_no_service_changes()
        self.assertIsNone(self.deployment.backup)

    def test_database_dump_and_validation_failure_never_recreate_services(self):
        for label in ("Back up PostgreSQL", "Validate PostgreSQL backup"):
            with self.subTest(label=label):
                self.fail_label = label
                with self.assertRaises(helper.DeploymentError):
                    self.deployment.apply(self.state)
                self.assert_no_service_changes()

    def test_data_archive_failure_never_recreates_services(self):
        with patch.object(helper.tarfile, "open", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.deployment.apply(self.state)
        self.assert_no_service_changes()

    def test_insufficient_disk_space_prevents_backup_and_recreation(self):
        with patch.object(helper.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            with self.assertRaises(helper.DeploymentError):
                self.deployment.apply(self.state)
        self.assert_no_service_changes()
        self.assertIsNone(self.deployment.backup)

    def test_measured_dump_at_allowance_succeeds_with_bounded_output(self):
        self.state["measured_dump_bytes"] = 10
        self.dump_bytes = b"x" * 20
        self.deployment.apply(self.state)
        self.assertEqual(self.output_limits, [("Back up PostgreSQL", 21)])
        self.assertEqual((self.deployment.backup / "postgres.dump").read_bytes(), self.dump_bytes)
        self.assertEqual([call[-1] for call in self.calls if "up" in call], ["sub2api", "openai-reauth-worker"])

    def test_measured_dump_sentinel_size_is_rejected_and_retained(self):
        self.state["measured_dump_bytes"] = 10
        self.dump_bytes = b"x" * 21
        with self.assertRaises(helper.DeploymentError):
            self.deployment.apply(self.state)
        self.assertEqual(self.output_limits, [("Back up PostgreSQL", 21)])
        self.assert_no_service_changes()
        self.assertEqual((self.deployment.backup / "postgres.dump").read_bytes(), self.dump_bytes)
        self.assertFalse((self.deployment.backup / "data.tar.gz").exists())

    def test_empty_measured_dump_is_rejected_and_retained(self):
        self.state["measured_dump_bytes"] = 10
        self.dump_bytes = b""
        with self.assertRaises(helper.DeploymentError):
            self.deployment.apply(self.state)
        self.assertEqual(self.output_limits, [("Back up PostgreSQL", 21)])
        self.assert_no_service_changes()
        self.assertEqual((self.deployment.backup / "postgres.dump").stat().st_size, 0)
        self.assertFalse((self.deployment.backup / "data.tar.gz").exists())

    def assert_reserve_drop_stops_deployment(self, completed_file, next_file):
        def remaining_space(_):
            stage_complete = self.deployment.backup is not None and (self.deployment.backup / completed_file).exists()
            return SimpleNamespace(free=helper.BACKUP_RESERVE_BYTES - 1 if stage_complete else 20 * 1024 ** 3)

        with patch.object(helper.shutil, "disk_usage", side_effect=remaining_space):
            with self.assertRaises(helper.DeploymentError):
                self.deployment.apply(self.state)
        self.assert_no_service_changes()
        self.assertTrue((self.deployment.backup / completed_file).is_file())
        self.assertEqual((self.deployment.backup / "postgres.dump").read_bytes(), self.dump_bytes)
        self.assertEqual((self.root / ".env").read_bytes(), self.state["files"][".env"])
        self.assertEqual((self.root / "docker-compose.yml").read_bytes(), self.state["files"]["docker-compose.yml"])
        if next_file:
            self.assertFalse((self.deployment.backup / next_file).exists())

    def test_reserve_drop_after_database_dump_prevents_data_archive(self):
        self.assert_reserve_drop_stops_deployment("postgres.dump", "data.tar.gz")

    def test_reserve_drop_after_data_archive_prevents_binary_copy(self):
        self.assert_reserve_drop_stops_deployment("data.tar.gz", "sub2api")

    def test_reserve_drop_after_binary_copy_prevents_service_changes(self):
        self.assert_reserve_drop_stops_deployment("sub2api", None)

    def test_invalid_offline_worker_configuration_does_not_recreate_api(self):
        self.fail_label = "Validate Worker configuration offline"
        with self.assertRaises(helper.DeploymentError):
            self.deployment.apply(self.state)
        self.assertFalse(any("up" in call for call in self.calls))
        self.assertFalse((self.root / "docker-compose.override.yml").exists())
        self.assertTrue((self.deployment.backup / "postgres.dump").exists())

    def test_recreated_api_validation_failure_does_not_start_worker(self):
        self.fail_label = "Verify recreated API version"
        with self.assertRaises(helper.DeploymentError):
            self.deployment.apply(self.state)
        self.assertEqual([call[-1] for call in self.calls if "up" in call], ["sub2api"])
        self.assertTrue((self.deployment.backup / "postgres.dump").exists())
        self.assertTrue((self.root / "docker-compose.override.yml").exists())

    def test_success_keeps_configuration_and_only_recreates_api_and_worker(self):
        self.deployment.apply(self.state)
        up_calls = [call for call in self.calls if "up" in call]
        self.assertEqual([call[-1] for call in up_calls], ["sub2api", "openai-reauth-worker"])
        self.assertTrue(all("--no-deps" in call for call in up_calls))
        self.assertFalse(any("down" in call for call in self.calls))
        self.assertEqual((self.root / ".env").read_bytes(), self.state["files"][".env"])
        self.assertEqual((self.root / "docker-compose.yml").read_bytes(), self.state["files"]["docker-compose.yml"])
        self.assertEqual((self.root / "data" / "secrets" / "credential-operations.key").read_bytes(), b"persisted-credential-encryption-key")
        self.assertTrue((self.deployment.backup / "postgres.dump").exists())
        self.assertTrue((self.deployment.backup / "data.tar.gz").exists())
        self.assertNotIn(TOKEN, self.output.getvalue())
        self.assertNotIn(DATABASE_PASSWORD, self.output.getvalue())
        self.assertNotIn(TOTP_KEY, self.output.getvalue())


if __name__ == "__main__":
    unittest.main()
