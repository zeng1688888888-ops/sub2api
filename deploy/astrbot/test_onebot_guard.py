"""Safety tests for the Windows Docker egress guard. Does not run Docker or make DNS queries."""

import asyncio
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import docker_onebot as docker
import onebot_guard as guard

NODE = "sha256:" + "1" * 64
GUARD = "sha256:" + "2" * 64
CLIENT = "sha256:" + "3" * 64
NETWORK, RELAY = "4" * 64, "5" * 64
NAME = "velora-qq-" + "a" * 16
PIN = {"host": "unit.qq.com", "ip": "1.2.3.4", "port": 443}  # synthetic, DNS mocked below
PEERS = [(PIN["ip"], PIN["port"])]


def snapshot():
    return {"nftables": [
        {"chain": {"name": "incoming", "family": "inet", "hook": "input", "prio": -10, "policy": "drop"}},
        {"chain": {"name": "outgoing", "family": "inet", "hook": "output", "prio": -150, "policy": "drop"}},
        {"set": {"name": "peers", "timeout": 600, "elem": [{"elem": {"expires": 599, "val": {"concat": PEERS[0]}}}]}},
        *[{"rule": {"chain": key, "expr": rule}} for key, rows in guard.expected_rules(53121).items() for rule in rows],
    ]}


class GuardTests(unittest.TestCase):
    def test_destination_pins_are_exact_and_limited(self):
        self.assertEqual(guard.destinations([PIN, PIN]), [("unit.qq.com", "1.2.3.4", 443)])
        for config in (None, [], {}, [PIN] * 33, [None], ["invalid"], [{}], [PIN | {"extra": True}]):
            with self.subTest(config=config), self.assertRaises(SystemExit):
                guard.destinations(config)
        for key, invalid in {
            "ip": [None, 1234, "::1", "127.0.0.11", "10.0.0.1", "172.16.0.1", "192.168.0.1", "169.254.169.254",
                   "100.64.1.1", "224.0.0.1", "255.255.255.255", "192.0.2.1", "1.2.3.0/24", "1.2.3.4\naccept"],
            "port": [True, "443", 0, 53, 853, 65536, "80-443"],
            "host": ["localhost", "*.qq.com", "qq.com.test", "q.qq.com\n", "a.qq.com:1234", "fooqq.com", "-a.qq.com"],
        }.items():
            for value in invalid:
                with self.subTest(key=key, value=value), self.assertRaises(SystemExit):
                    guard.destinations([PIN | {key: value}])

    def test_dns_is_veto_only_and_static_hosts_do_not_enable_dns(self):
        pins = guard.destinations([PIN, PIN | {"port": 80}])
        answers = [(None, None, None, None, (ip, 0)) for ip in (PIN["ip"], "5.6.7.8")]
        with patch.object(socket, "getaddrinfo", return_value=answers) as lookup:
            guard.verify_dns(pins)
            lookup.assert_called_once_with("unit.qq.com.", None, socket.AF_INET, socket.SOCK_STREAM)
            args = docker.run_args(NAME, NETWORK, "onebot_pipe.cjs", "50123", pins=pins)
            self.assertEqual([a for a in args if a.startswith("--add-host")], ["--add-host=unit.qq.com:1.2.3.4"])
            self.assertNotIn("--cap-add=NET_ADMIN", args)
            lookup.return_value = answers[1:]
            with self.assertRaises(ConnectionError):
                guard.verify_dns(pins)
            lookup.side_effect = socket.gaierror()
            with self.assertRaises(ConnectionError):
                guard.verify_dns(pins)

    def test_generated_table_limits_egress_before_docker_nat(self):
        text = guard.rules(53121, PEERS, 600).decode()
        self.assertIn("create table inet velora_qq", text)
        self.assertIn("hook output priority -150; policy drop;", text)
        self.assertIn("tcp dport 53121 accept", text)
        self.assertIn("timeout 600s", text)
        self.assertIn("1.2.3.4 . 443", text)
        self.assertNotIn("flush", text)
        self.assertNotIn("udp", text)
        for args in ((53, PEERS, 600), (53000, [], 600), (53000, PEERS, 601),
                     (53000, [("bad\n", 443)], 300), (53000, [("1.2.3.4", True)], 300)):
            with self.assertRaises(ValueError):
                guard.rules(*args)

    def test_incorrect_kernel_state_is_not_accepted(self):
        def accepted(data):
            return guard.installed(json.dumps(data), PEERS, 600, 53121)
        self.assertTrue(accepted(snapshot()))
        changed = snapshot()
        changed["nftables"][3]["rule"]["expr"] = [{"accept": None}]
        self.assertFalse(accepted(changed))
        self.assertFalse(guard.installed(json.dumps(snapshot()), PEERS, 600, 53122))
        for bad in (None, {}, {"nftables": [None]}, {"nftables": []}):
            self.assertFalse(accepted(bad))
        for key, val in (("policy", "accept"), ("prio", 0), ("family", "ip")):
            data = snapshot()
            data["nftables"][1]["chain"][key] = val
            self.assertFalse(accepted(data))
        for change in ({"expires": 0}, {"expires": 601}, {"val": {"concat": ["1.2.3.4", 80]}}):
            data = snapshot()
            data["nftables"][2]["set"]["elem"][0]["elem"].update(change)
            self.assertFalse(accepted(data))

    def test_helper_never_joins_an_unverified_namespace(self):
        pipe = Mock(cli=["docker.exe"], node_image=NODE, guard_image=GUARD, env={}, directory=Path.cwd())
        raw = f"{RELAY} {NODE} false 1 {NETWORK}"
        with patch.object(guard.subprocess, "run") as run:
            for row in ("", raw.replace(NODE, CLIENT), raw.replace("false", "true"), raw.replace(" 1 ", " 2 "),
                        raw.replace(NETWORK, RELAY), raw.replace(RELAY, "host")):
                pipe.read.return_value = row.encode()
                with self.assertRaises(ConnectionError):
                    guard.protect(pipe, NAME, NETWORK, 53121, PEERS)
            run.assert_not_called()
            pipe.read.return_value = raw.encode()
            run.return_value.stdout = b"{}"
            with self.assertRaises(ConnectionError):
                guard.protect(pipe, NAME, NETWORK, 53121, PEERS)
            run.return_value.stdout = json.dumps(snapshot()).encode()
            self.assertEqual(guard.protect(pipe, NAME, NETWORK, 53121, PEERS), RELAY)
            args = run.call_args.args[0]
            for value in ("--network=container:" + RELAY, "--read-only", "--pull=never", "--cap-drop=ALL", GUARD):
                self.assertIn(value, args)
            for value in (CLIENT, "--privileged", "--network=host", "--mount", "-v"):
                self.assertNotIn(value, args)

    def test_helper_requires_pinned_build_on_the_same_base_without_volumes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(docker, "docker_exe", return_value="docker.exe"):
            pipe = docker.DockerPipe(tmp, {}, offline=False)
            pipe.image, pipe.node_image = CLIENT, NODE
            path = Path(tmp) / "guard.id"
            pipe.read = Mock()
            for pin in (None, "latest", NODE, CLIENT):
                if pin:
                    path.write_text(pin, encoding="ascii")
                with self.assertRaises(SystemExit):
                    pipe.check_guard_image(path)
            pipe.read.assert_not_called()
            path.write_text(GUARD, encoding="ascii")
            base = json.dumps([NODE, ["base"], None])
            for layer, volumes in ((["other", "new"], None), (["base", "new"], {"/data": {}}), (["base", "new"], None)):
                pipe.read.return_value = (base + "\n" + json.dumps([GUARD, layer, volumes])).encode()
                if layer[0] != "base" or volumes:
                    with self.assertRaises(SystemExit):
                        pipe.check_guard_image(path)
                    self.assertIsNone(pipe.guard_image)
                else:
                    pipe.check_guard_image(path)
                    self.assertEqual(pipe.guard_image, GUARD)

    def test_online_transport_does_not_disclose_setup_if_guard_fails(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(docker, "docker_exe", return_value="docker.exe"):
            pipe = docker.DockerPipe(tmp, {}, offline=False)
            pipe.network, pipe.node_image, pipe.image = NETWORK, NODE, CLIENT
            with patch.object(pipe, "node") as node, self.assertRaises(ConnectionError):
                asyncio.run(pipe.connect(Path(tmp), 50123))
            node.assert_not_called()
            pipe.guard_image, pipe.pins = GUARD, guard.destinations([PIN])
            with (patch.object(guard, "verify_dns"), patch.object(guard, "protect", side_effect=ConnectionError),
                  patch.object(pipe, "node") as node, patch.object(docker, "forward") as forward,
                  patch("builtins.print") as show, self.assertRaises(ConnectionError)):
                node.return_value.__aenter__.return_value.stdout.readline = AsyncMock(return_value=b"READY\n")
                asyncio.run(pipe.connect(Path(tmp), 50123))
            forward.assert_not_called()
            show.assert_not_called()


if __name__ == "__main__":
    unittest.main()
