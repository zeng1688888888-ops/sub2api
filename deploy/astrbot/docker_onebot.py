"""One disposable Docker loopback -> Windows loopback pipe. No third-party client launcher."""

import asyncio
import json
import os
import re
import secrets
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path

import onebot_guard
from astrbot_plugin_velora.probe import PRIVATE, SUCCESS, WINDOW

HERE = Path(__file__).resolve().parent
ENGINE = "npipe:////./pipe/dockerDesktopLinuxEngine"
IMAGE = "node@sha256:1e2a191da7ef812346099744c3eabe9206ad21fdde53e9c2f5d2eaa76aeb60e0"
EGRESS = "velora-qq-egress"
BRIDGE_FORMAT = ('{{.Driver}} {{.Scope}} {{len .Containers}} {{.EnableIPv6}} '
                 '{{index .Options "com.docker.network.bridge.enable_icc"}} '
                 '{{index .Options "com.docker.network.bridge.host_binding_ipv4"}} {{.Id}}')
IMAGE_ID = re.compile(r"sha256:[0-9a-f]{64}")
# Offline checks never use configured account IDs.
FAKE_IDS = ("2200002", "2200001", "1200001", "3200001")


def docker_exe():
    # Don't search the working directory or accept a DOCKER_HOST/CONTEXT override.
    for base, directory in (("LOCALAPPDATA", "Programs/DockerDesktop"), ("PROGRAMFILES", "Docker/Docker")):
        if os.getenv(base):
            path = Path(os.environ[base]) / directory / "resources/bin/docker.exe"
            if path.is_absolute() and path.is_file():
                return path
    raise SystemExit("未找到本机 Docker Desktop。请用安装它的 Windows 账户运行。")


def run_args(name, network, script, *args, pins=()):
    hosts = sorted({f"--add-host={host}:{ip}" for host, ip, _ in pins})
    return ["run", "--rm", "-i", "--pull=never", f"--name={name}", f"--network={network}",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user=1000:1000",
            "--pids-limit=32", "--memory=96m", "--cpus=0.5", "--log-driver=none", "--entrypoint=node",
            *hosts, IMAGE, "-e", (HERE / script).read_text(encoding="utf-8"), *args]


def network_id(raw, approved):
    # Dedicated IPv4 bridge with inter-container communication off and loopback-only default publishing.
    # This is not the firewall. protect() still has to succeed for each new relay.
    match = re.fullmatch(rb"bridge local 0 false false 127\.0\.0\.1 ([0-9a-f]{64})", raw.strip())
    if not match or match[1].decode("ascii") != approved:
        raise SystemExit(f"{EGRESS} 必须是符合隔离要求的空闲专用网桥，且匹配 onebot_network_id。")
    return match[1].decode("ascii")


# Ask for selected attributes of our two random container names, never Docker's full
# inspect output (which can include credentials, environment variables and commands).
FIELDS = ("Id", "Image", "Config.User", "HostConfig.NetworkMode", "HostConfig.Privileged",
          "HostConfig.ReadonlyRootfs", "HostConfig.CapDrop", "HostConfig.CapAdd", "HostConfig.SecurityOpt",
          "HostConfig.PidMode", "HostConfig.IpcMode", "HostConfig.Devices", "HostConfig.PortBindings", "Mounts",
          "HostConfig.LogConfig.Type", "HostConfig.AutoRemove", "HostConfig.DeviceRequests", "HostConfig.VolumesFrom")
FORMAT = "[" + ",".join("{{json ." + key + "}}" for key in FIELDS) + "]"


def approved_peer(raw, expected_image, directory, *, relay_id=None):
    try:
        relay, peer = [dict(zip(FIELDS, json.loads(line), strict=True)) for line in raw.splitlines()]
    except (TypeError, ValueError):
        return False
    if (not re.fullmatch(r"[0-9a-f]{64}", str(relay["Id"]))
            or (relay_id is not None and relay["Id"] != relay_id)
            or peer["HostConfig.NetworkMode"] != "container:" + relay["Id"]
            or peer["Image"] != expected_image or not IMAGE_ID.fullmatch(str(expected_image))
            or peer["Config.User"] != "1000:1000" or peer["HostConfig.Privileged"] is not False
            or peer["HostConfig.ReadonlyRootfs"] is not True or peer["HostConfig.CapDrop"] != ["ALL"]
            or peer["HostConfig.SecurityOpt"] not in (["no-new-privileges:true"], ["no-new-privileges"])
            or peer["HostConfig.IpcMode"] not in ("private", "none")
            or peer["HostConfig.LogConfig.Type"] != "none" or peer["HostConfig.AutoRemove"] is not True
            or any(peer["HostConfig." + k] for k in
                   ("CapAdd", "PidMode", "Devices", "PortBindings", "DeviceRequests", "VolumesFrom"))):
        return False
    # Docker Desktop reports either a Windows source path or the VM's translation of it.
    mounts = peer["Mounts"]
    if not isinstance(mounts, list) or not all(isinstance(m, dict) for m in mounts):
        return False
    disk = [m for m in mounts if m.get("Type") != "tmpfs"]
    if directory is None:
        return not disk
    if len(disk) != 1 or disk[0].get("Type") != "bind" or disk[0].get("RW") is not False:
        return False
    source = str(disk[0].get("Source", "")).replace("\\", "/").casefold()
    path = directory.as_posix().casefold()
    return source in (path, "/run/desktop/mnt/host/" + path.replace(":", "", 1))


async def pump(reader, writer):
    while chunk := await reader.read(16384):
        writer.write(chunk)
        await writer.drain()


async def forward(transport, proc, port, verify):
    # Don't start a WebSocket handshake timeout on Windows while the operator is still logging in.
    if await proc.stdout.readline() != b"CONNECTED\n":
        raise ConnectionError("隔离通道未收到客户端连接。")
    if not await asyncio.to_thread(verify):
        raise ConnectionError("客户端镜像、网络、权限或挂载与本次授权不符，未转交握手。")
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    transport.peer = writer.get_extra_info("sockname")
    tasks = [asyncio.create_task(pump(proc.stdout, writer)), asyncio.create_task(pump(reader, proc.stdin))]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        transport.peer = None
        for task in tasks:
            task.cancel()
        writer.close()
        proc.stdin.close()
        await asyncio.gather(*tasks, return_exceptions=True)


class DockerPipe:
    def __init__(self, directory, env, *, offline):
        self.directory = Path(directory)
        # Empty Docker config: don't inherit registries, CLI plugins or container proxy variables.
        self.cli = [docker_exe(), "--config", self.directory, "--host", ENGINE]
        self.env = env
        self.offline = offline
        self.network = None
        self.peer = None
        self.guard_image = None
        self.pins = []

    def read(self, *args):
        try:
            return subprocess.run([*self.cli, *args], env=self.env, cwd=self.directory, check=True,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return b""

    def preflight(self, approved_image=None, approved_network=None):
        self.network = None
        self.guard_image = None
        self.pins = []
        fmt = "{{.Os}}/{{.Architecture}} {{.Id}}"
        image = self.read("image", "inspect", IMAGE, "--format", fmt).strip()
        if not re.fullmatch(rb"linux/amd64 sha256:[0-9a-f]{64}", image):
            raise SystemExit("本机 Docker Desktop Linux 引擎未就绪或缺少固定摘要的 Node 镜像，未拉取其他镜像。")
        self.node_image = image.split()[1].decode("ascii")
        if self.offline:
            self.image = self.node_image
            self.network = "none"
            return
        if not isinstance(approved_image, str) or not IMAGE_ID.fullmatch(approved_image) or approved_image == self.node_image:
            raise SystemExit("未指定已独立核验、获准使用的 onebot_image_id。请勿将旧 ZIP 的指纹填入此项。")
        if self.read("image", "inspect", approved_image, "--format", fmt).strip() != b"linux/amd64 " + approved_image.encode():
            raise SystemExit("本机未找到已核准的 Linux 客户端镜像，未拉取替代镜像。")
        self.image = approved_image
        network = self.read("network", "inspect", EGRESS, "--format", BRIDGE_FORMAT)
        self.network = network_id(network, approved_network)

    def check_guard_image(self, pin_file):
        self.guard_image = None
        try:
            pin = pin_file.read_text(encoding="ascii").strip()
            if not IMAGE_ID.fullmatch(pin) or pin in (self.image, self.node_image):
                raise ValueError
            # Explicit local build ID, same fixed Node base plus the one apt layer and no declared mounts.
            fmt = '[{{json .Id}},{{json .RootFS.Layers}},{{json (index .Config "Volumes")}}]'
            raw = self.read("image", "inspect", "--format", fmt, self.node_image, pin)
            (base_id, base, _), (guard_id, layers, volumes) = [json.loads(row) for row in raw.splitlines()]
            if (base_id != self.node_image or guard_id != pin or not base or not isinstance(layers, list)
                    or layers[:-1] != base or volumes):
                raise ValueError
        except (OSError, ValueError, TypeError):
            raise SystemExit("未核实本机构建的防火墙助手及其 onebot-guard.id，未启动客户端。") from None
        self.guard_image = pin

    @asynccontextmanager
    async def node(self, name, network, script, *args, pins=()):
        proc = await asyncio.create_subprocess_exec(
            *self.cli, *run_args(name, network, script, *args, pins=pins), env=self.env, cwd=self.directory,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        try:
            yield proc
        finally:
            # EOF terminates our listener; both scripts also have an independent hard deadline.
            proc.stdin.close()
            try:
                await asyncio.wait_for(proc.wait(), 5)
            except TimeoutError:
                proc.kill()  # This CLI process only. Never stop a container by a reused name.
                await proc.wait()

    async def exercise(self, name, path, lab):
        if not self.offline or self.network != "none":
            raise RuntimeError("模拟客户端只能在断网环境下使用。")
        endpoint, = json.loads(path.read_bytes())["network"]["websocketClients"]
        _, group, bot, sender = FAKE_IDS
        data = dict(url=endpoint["url"], token=endpoint["token"], group=int(group), bot=int(bot), sender=int(sender),
                    lab=lab, privateText=PRIVATE, groupText=SUCCESS)
        async with self.node(name + "-client", "container:" + name, "onebot_fixture.cjs") as client:
            # No credential in the command line, Docker image, filesystem mount, environment or logs.
            await client.communicate(json.dumps(data).encode("ascii"))
            if client.returncode != 0:
                raise ConnectionError("断网客户端没有收到符合预期的私聊和群回复。")

    async def connect(self, path, port, *, lab=False):
        if not self.network or not 1024 <= port <= 65535:
            raise RuntimeError("隔离通道未通过预检。")
        if not self.offline:
            if not self.guard_image or not self.pins:
                raise ConnectionError("未配置出站限制，未开放真实联调。")
            await asyncio.to_thread(onebot_guard.verify_dns, self.pins)
        name = "velora-qq-" + secrets.token_hex(8)
        relay_id = None

        def verify():
            raw = self.read("container", "inspect", "--format", FORMAT, relay_id or name, name + "-client")
            return approved_peer(raw, self.image, None if self.offline else path.parent, relay_id=relay_id)

        async with (asyncio.timeout(45 if self.offline else WINDOW),
                    self.node(name, self.network, "onebot_pipe.cjs", str(port), pins=self.pins) as relay):
            if await asyncio.wait_for(relay.stdout.readline(), 12) != b"READY\n":
                raise ConnectionError("隔离通道未成功监听，未切换到宿主网络。")
            if not self.offline:
                peers = [(ip, tcp) for _, ip, tcp in self.pins]
                relay_id = await asyncio.to_thread(onebot_guard.protect, self, name, self.network, port, peers)
                print(f"已安装并回读出站限制，限一次连接、最多 10 分钟。\n"
                      f"专用客户端使用 --name={name}-client --network=container:{relay_id}\n"
                      f"只读使用这一个临时配置目录（勿分享）：{path.parent}\n"
                      "未自动启动客户端。不要挂载上级目录、登录态、插件或 Docker 管道。", flush=True)
                await forward(self, relay, port, verify)
                return
            task = asyncio.create_task(self.exercise(name, path, lab))
            link = asyncio.create_task(forward(self, relay, port, verify))
            try:
                await asyncio.gather(task, link)
            finally:
                for t in (task, link):
                    t.cancel()
                await asyncio.gather(task, link, return_exceptions=True)
