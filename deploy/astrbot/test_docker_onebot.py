"""Docker admission and loopback sessions. No Docker daemon, real profile, database or QQ required."""

import asyncio
import json
import socket
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from unittest.mock import AsyncMock, Mock, patch

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import InvalidStatus

import docker_onebot as docker
import onebot_lab
import windows_probe
from smoke import BOT, GROUP, USER, send
from verify_club import exchange

IDS = docker.FAKE_IDS
PIN = "sha256:" + "a" * 64
RELAY = "b" * 64
DIRECTORY = PureWindowsPath("D:/private/client")
MOUNT = {"Type": "bind", "RW": False, "Source": str(DIRECTORY)}


class DockerPolicyTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(docker, "docker_exe", return_value="docker.exe"))
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_networkless_check_never_pulls_or_mounts(self):
        pipe = docker.DockerPipe(self.tmp, {}, offline=True)
        pipe.read = Mock(return_value=("linux/amd64 " + PIN).encode())
        pipe.preflight("a configured image must be ignored")
        self.assertEqual(pipe.network, "none")
        self.assertEqual(pipe.image, PIN)
        pipe.read.assert_called_once()
        self.assertIn(docker.IMAGE, pipe.read.call_args.args)
        self.assertIn(docker.ENGINE, pipe.cli)
        args = docker.run_args("test", pipe.network, "onebot_pipe.cjs", "56789")
        for flag in ("--network=none", "--pull=never", "--cap-drop=ALL", "--read-only", "--user=1000:1000",
                     "--log-driver=none", "--security-opt=no-new-privileges:true", "--rm"):
            self.assertIn(flag, args)
        self.assertFalse(any(s.split("=")[0] in {"--mount", "-v", "--volume", "--privileged", "--publish", "-p", "-e"}
                             for s in args[:args.index(docker.IMAGE)]))

    def test_online_requires_pinned_local_image_and_unused_dedicated_bridge(self):
        helper = b"linux/amd64 sha256:" + b"0" * 64
        client = ("linux/amd64 " + PIN).encode()
        network = b"bridge local 0 false false 127.0.0.1 " + RELAY.encode()
        for pin, image, bridge in [(None, helper, network), ("latest", helper, network), (PIN, b"", network),
                                   (helper.split()[1].decode(), helper, network), (PIN, client, b""),
                                   (PIN, client, network.replace(b"0 ", b"1 ")),
                                   (PIN, client, network.replace(b"false false", b"false true")),
                                   (PIN, client, network.replace(b"false false", b"true false")),
                                   (PIN, client, network.replace(b"127.0.0.1", b"0.0.0.0")),
                                   (PIN, client, network.replace(b"bridge", b"host"))]:
            with self.subTest(pin=pin, bridge=bridge):
                pipe = docker.DockerPipe(self.tmp, {}, offline=False)
                pipe.read = Mock(side_effect=[helper, image, bridge])
                with self.assertRaises(SystemExit):
                    pipe.preflight(pin, RELAY)
                self.assertIsNone(pipe.network)
        with self.assertRaises(SystemExit):
            docker.network_id(network, "c" * 64)
        pipe.read = Mock(side_effect=[helper, client, network])
        pipe.preflight(PIN, RELAY)
        self.assertEqual(pipe.network, RELAY)
        self.assertIn(docker.EGRESS, pipe.read.call_args.args)

    def test_container_policy_binds_identity_network_permissions_and_mount(self):
        peer = {"Image": PIN, "Config.User": "1000:1000", "HostConfig.NetworkMode": "container:" + RELAY,
                "HostConfig.ReadonlyRootfs": True, "HostConfig.Privileged": False, "HostConfig.CapDrop": ["ALL"],
                "HostConfig.SecurityOpt": ["no-new-privileges:true"], "HostConfig.IpcMode": "private", "Mounts": [MOUNT],
                "HostConfig.LogConfig.Type": "none", "HostConfig.AutoRemove": True}

        def accepted(changes, directory=DIRECTORY, relay_id=None):
            rows = [{"Id": RELAY}, peer | changes]
            raw = "\n".join(json.dumps([row.get(k) for k in docker.FIELDS]) for row in rows).encode()
            return docker.approved_peer(raw, PIN, directory, relay_id=relay_id)

        self.assertTrue(accepted({}))
        self.assertTrue(accepted({}, relay_id=RELAY))
        self.assertFalse(accepted({}, relay_id="9" * 64))
        self.assertTrue(accepted({"Mounts": [MOUNT | {"Source": "/run/desktop/mnt/host/d/private/client"}]}))
        self.assertTrue(accepted({"Mounts": []}, None))
        self.assertFalse(accepted({}, None))
        self.assertFalse(docker.approved_peer(b"bad data", PIN, DIRECTORY))
        for extra in ({"Image": "sha256:" + "0" * 64}, {"Config.User": "0"}, {"HostConfig.NetworkMode": "host"},
                      {"HostConfig.Privileged": True}, {"HostConfig.ReadonlyRootfs": False}, {"HostConfig.CapDrop": []},
                      {"HostConfig.CapAdd": ["NET_ADMIN"]}, {"HostConfig.SecurityOpt": ["seccomp=unconfined"]},
                      {"HostConfig.PidMode": "host"}, {"HostConfig.IpcMode": "host"}, {"HostConfig.PortBindings": {"80": []}},
                      {"HostConfig.LogConfig.Type": "json-file"}, {"HostConfig.AutoRemove": False},
                      {"HostConfig.Devices": [{}]}, {"Mounts": []}, {"Mounts": [MOUNT, {"Type": "volume"}]},
                      {"Mounts": [MOUNT | {"RW": True}]}, {"Mounts": [MOUNT | {"Source": str(DIRECTORY.parent)}]}):
            with self.subTest(extra=extra):
                self.assertFalse(accepted(extra))


class LocalLinkTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejected_peer_never_opens_a_host_connection(self):
        proc = Mock(stdout=Mock(readline=AsyncMock(return_value=b"CONNECTED\n")))
        with patch.object(asyncio, "open_connection") as dial, self.assertRaises(ConnectionError):
            await docker.forward(Mock(), proc, 50100, lambda: False)
        dial.assert_not_called()

    async def test_token_alone_cannot_bypass_checked_transport(self):
        transport = Mock(peer=None)

        async def direct(path, port):
            self.path = path
            endpoint, = json.loads(path.read_bytes())["network"]["websocketClients"]
            headers = {"X-Self-ID": str(BOT), "Authorization": "Bearer " + endpoint["token"], "X-Client-Role": "Universal"}
            for source in (None, ("127.0.0.1", 1)):
                transport.peer = source
                with self.assertRaises(InvalidStatus):
                    async with connect(endpoint["url"], additional_headers=headers, proxy=None):
                        self.fail("unverified socket admitted")

        transport.connect = direct
        with self.assertRaises(ConnectionError):
            await windows_probe.run_once(*IDS, transport=transport)
        self.assertFalse(self.path.parent.exists())

    async def test_lab_refuses_official_group_and_self_before_listening(self):
        for ids in ((IDS[1], *IDS[1:]), (*IDS[:3], IDS[2])):
            with self.assertRaises(ValueError):
                onebot_lab.LabGate(ids, "session")

    async def test_confirmed_group_transport_accepts_one_fixed_exchange_not_business(self):
        transport = Mock(peer=None, offline=False)
        ids = (IDS[1], *IDS[1:])

        async def client(path, port):
            self.path = path
            endpoint, = json.loads(path.read_bytes())["network"]["websocketClients"]
            headers = {"X-Self-ID": str(BOT), "Authorization": "Bearer " + endpoint["token"], "X-Client-Role": "Universal"}
            sock = socket.socket()
            sock.setblocking(False)
            sock.bind(("127.0.0.1", 0))
            transport.peer = sock.getsockname()
            await asyncio.get_running_loop().sock_connect(sock, ("127.0.0.1", port))
            async with connect(endpoint["url"], sock=sock, additional_headers=headers, proxy=None) as ws:
                await send(ws, "联调", sender=USER + 1)
                await send(ws, "绑定")
                await send(ws, "联调", mention=None)
                with self.assertRaises(TimeoutError):
                    await asyncio.wait_for(ws.recv(), 0.2)
                self.assertEqual(await exchange(ws, "联调"), (windows_probe.PRIVATE, windows_probe.SUCCESS))
                await ws.wait_closed()

        transport.connect = client
        with self.assertRaises(ValueError):
            await windows_probe.run_once(*IDS, transport=transport, confirmed_probe=ids[1:])
        async with asyncio.timeout(8):
            result = await windows_probe.run_once(*ids, transport=transport, confirmed_probe=ids[1:])
        self.assertEqual(result, (True, True))
        self.assertFalse(self.path.parent.exists())

    async def test_lab_only_forwards_authorized_frames_with_independent_token(self):
        transport = Mock(peer=None)
        received = []
        upstream_token = "private-upstream-key"

        async def upstream(ws):
            received.append(ws.request.headers["Authorization"])
            event = json.loads(await ws.recv())
            received.append((event["user_id"], event["group_id"], event["raw_message"], event["sender"]["nickname"]))
            for i, (action, target) in enumerate((("send_private_msg", {"user_id": USER}),
                                                   ("send_group_msg", {"group_id": GROUP}))):
                msg = [{"type": "text", "data": {"text": "private" if i == 0 else "public"}}]
                await ws.send(json.dumps(dict(action=action, params=target | {"message": msg}, echo={"seq": i})))
                received.append(json.loads(await ws.recv())["status"])

        async def client(path, port, *, lab):
            self.assertTrue(lab)
            self.path = path
            self.assertNotIn(upstream_token.encode(), path.read_bytes())
            endpoint, = json.loads(path.read_bytes())["network"]["websocketClients"]
            headers = {"X-Self-ID": str(BOT), "Authorization": "Bearer " + endpoint["token"], "X-Client-Role": "Universal"}
            sock = socket.socket()
            sock.setblocking(False)
            sock.bind(("127.0.0.1", 0))
            transport.peer = sock.getsockname()
            await asyncio.get_running_loop().sock_connect(sock, ("127.0.0.1", port))
            async with connect(endpoint["url"], sock=sock, additional_headers=headers, proxy=None) as ws:
                await send(ws, "绑定", sender=USER + 1)
                await send(ws, "绑定", group=GROUP + 1)
                await send(ws, "绑定", sender=BOT)
                await send(ws, "余额", mention=None)
                await send(ws, "联调")
                self.assertEqual(await exchange(ws, "绑定"), ("private", "public"))
                await ws.wait_closed()

        transport.connect = client
        async with asyncio.timeout(8), serve(upstream, "127.0.0.1", 0) as server:
            await onebot_lab.lab_session(IDS, transport, server.sockets[0].getsockname()[1], upstream_token, offline=True)
        self.assertEqual(received, ["Bearer " + upstream_token, (USER, GROUP, "绑定", "member"), "ok", "ok"])
        self.assertFalse(self.path.parent.exists())

    async def test_lab_timeout_removes_client_export_without_opening_upstream(self):
        async def idle(path, port, *, lab):
            self.path = path
            await asyncio.Event().wait()

        with patch.object(onebot_lab, "WINDOW", 0.15), patch.object(onebot_lab, "connect") as connect_bot:
            with self.assertRaises(TimeoutError):
                await onebot_lab.lab_session(IDS, Mock(connect=idle), 50100, "local", offline=True)
        connect_bot.assert_not_called()
        self.assertFalse(self.path.parent.exists())


if __name__ == "__main__":
    unittest.main()
