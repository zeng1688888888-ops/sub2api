"""Local-only checks for the real AstrBot transport profile, without a QQ login."""

import asyncio
import io
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

import start
from astrbot_plugin_velora.probe import PRIVATE, ProbeGate
from smoke import BOT, GROUP, USER, send, server
from verify_club import exchange


class ProbeTests(unittest.TestCase):
    def setUp(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.normal, self.probe = path / "ordinary", path / "probe"
        self.normal.mkdir()
        self.probe.mkdir()
        self.enterContext(patch.object(start, "DEFAULT_STATE", self.normal))
        self.enterContext(patch.dict(os.environ, QQ_CLUB_BACKEND_PORT="", QQ_CLUB_BACKEND_SOCKET="",
                                     QQ_CLUB_BOT_SECRET="", QQ_CLUB_GROUP_ID=""))

    def test_local_prompts_and_mode_selection(self):
        answers = [str(GROUP + 1), str(GROUP), str(BOT), str(USER)]
        with patch("builtins.input", side_effect=answers), patch("sys.stdout", io.StringIO()):
            args = start.parse_args(["--probe"])
        self.assertTrue(args.probe)
        self.assertEqual((args.port, args.group, args.probe_bot, args.probe_sender), (6200, [str(GROUP)], str(BOT), str(USER)))
        self.assertEqual(os.environ["QQ_CLUB_GROUP_ID"], str(GROUP + 1))
        regular = ["--group", str(GROUP)]
        self.assertFalse(start.parse_args(regular).probe)
        for flags in (["--probe", "--init-only"], regular + ["--probe-bot", str(BOT)],
                      regular + ["--probe-sender", str(USER)], ["--probe", "--state", str(self.normal)]):
            with self.subTest(flags=flags), patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                start.parse_args(flags)

    def test_protected_group_and_backend(self):
        def check(group=GROUP, bot=BOT, sender=USER, port=6200, root=None):
            start.check_probe([str(group)], str(bot), str(sender), root or self.probe, port)

        with self.assertRaises(SystemExit):
            check()  # Fail closed when we cannot identify the protected group.
        start.prepare(self.normal, [str(GROUP + 1)], 6211)
        check()
        for args in ({"group": GROUP + 1}, {"bot": "abc"}, {"sender": ""}, {"sender": BOT},
                     {"port": 6199}, {"port": 6211}, {"root": self.normal}):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                check(**args)
        for name, value in (("QQ_CLUB_BACKEND_PORT", "8080"), ("QQ_CLUB_BOT_SECRET", "set"),
                            ("QQ_CLUB_GROUP_ID", str(GROUP)), ("QQ_CLUB_BACKEND_SOCKET", '/run/velora-qq/backend.sock')):
            with self.subTest(name=name), patch.dict(os.environ, {name: value}), self.assertRaises(SystemExit):
                check()
        (self.normal / "data/cmd_config.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(SystemExit):
            check()

    def test_profiles_and_tokens_are_separate(self):
        start.prepare(self.normal, [str(GROUP + 1)], 6199)
        config = self.normal / "data/cmd_config.json"
        self.assertFalse((self.normal / "data/plugins" / start.PLUGIN / "probe.py").exists())
        before = config.read_bytes()
        with self.assertRaises(SystemExit):
            start.prepare(self.normal, [str(GROUP)], 6200, probe=True)
        start.prepare(self.probe, [str(GROUP)], 6200, probe=True)
        self.assertFalse((self.probe / "onebot.token").exists())
        self.assertFalse((self.probe / "client").exists())  # not generated until the filter is installed
        with self.assertRaises(SystemExit):
            start.prepare(self.probe, [str(GROUP)], 6200, probe=True)
        other = self.probe.parent / "other"
        other.mkdir()
        start.prepare(other, [str(GROUP)], 6200, probe=True)
        tokens = {json.loads((root / "data/cmd_config.json").read_text())["platform"][0]["ws_reverse_token"]
                  for root in (self.normal, self.probe, other)}
        self.assertEqual(len(tokens), 3)
        with self.assertRaises(SystemExit):
            start.prepare(self.probe, [str(GROUP + 1)], 6199)
        self.assertTrue(config.read_bytes() == before)

    def test_guard_limits(self):
        gate = ProbeGate(None, {"ws_reverse_token": "test"}, str(GROUP), str(BOT), str(USER))
        event = dict(time=int(time.time()), message_id=1, post_type="message", message_type="group",
                     sub_type="normal", group_id=GROUP, self_id=BOT, user_id=USER,
                     sender={"user_id": USER, "nickname": "not forwarded"}, raw_message="not forwarded",
                     message=[{"type": "at", "data": {"qq": str(BOT)}}, {"type": "text", "data": {"text": " 联调"}}])
        for update in ({"sender": {"user_id": USER + 1}}, {"time": 0}, {"post_type": "notice"},
                       {"message": event["message"] * 2}, {"message": event["message"] + [{"type": "file"}]},
                       {"message": "联调"}, {"self_id": BOT + 1}):
            self.assertIsNone(gate.incoming(event | update))
        self.assertFalse(gate.used)
        self.assertNotIn("not forwarded", str(gate.incoming(event)))
        self.assertTrue(gate.used)
        self.assertIsNone(gate.incoming(event))
        params = {"user_id": USER, "message": [{"type": "text", "data": {"text": PRIVATE}}]}
        call = {"action": "send_private_msg", "params": params, "echo": {"seq": 1}}
        self.assertIsNone(gate.outgoing(call | {"action": "get_stranger_info"}))
        self.assertIsNone(gate.outgoing(call | {"params": params | {"user_id": BOT}}))
        self.assertIsNone(gate.outgoing(call | {"params": params | {"message": "unexpected"}}))
        self.assertEqual(gate.outgoing(call)["params"]["message"][0]["data"]["text"], PRIVATE)
        self.assertIsNone(gate.outgoing(call))
        self.assertIsNone(gate.incoming({"echo": {"seq": 2}}))
        self.assertEqual(gate.incoming({"echo": {"seq": 1}, "status": "ok"})["status"], "failed")
        for event_name in ("subprocess.Popen", "os.system", "os.startfile"):
            with self.assertRaises(PermissionError):
                start.no_external_programs(event_name, ())

    def test_idle_listener_expires(self):
        gate = ProbeGate(None, {"ws_reverse_token": "test"}, str(GROUP), str(BOT), str(USER))
        path = self.probe / "client.json"
        path.touch()
        platform = AsyncMock()
        gate.deadline = 0
        with patch("sys.stdout", io.StringIO()):
            asyncio.run(gate.stop_listener(platform, path))
        platform.terminate.assert_awaited_once()
        self.assertFalse(path.exists())

    def test_transport(self):
        with server(self.probe, probe=True) as port:
            asyncio.run(self.examine(port))

    def test_private_failure(self):
        with server(self.probe, probe=True) as port:
            asyncio.run(self.examine(port, fail_private=True))

    async def examine(self, port, fail_private=False):
        path, = self.probe.glob(f"velora-qq-probe-*/client/onebot11_{BOT}.json")
        self.assertIs(json.loads(path.with_name("plugins.json").read_bytes())["napcat-plugin-builtin"], False)
        self.assertIs(json.loads(path.with_name("webui.json").read_bytes())["disableWebUI"], True)
        cfg = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(cfg["enableLocalFile2Url"] or cfg["parseMultMsg"] or cfg["musicSignUrl"])
        network = cfg["network"]
        client, = network.pop("websocketClients")
        self.assertEqual(network, dict(httpServers=[], httpSseServers=[], httpClients=[], websocketServers=[], plugins=[]))
        self.assertEqual(client["url"], f"ws://127.0.0.1:{port}/ws")
        self.assertEqual(client["messagePostFormat"], "array")
        self.assertTrue(client["enable"] and not client["debug"] and not client["reportSelfMessage"])
        token = client["token"]
        self.assertTrue(len(token) >= 32)
        self.assertFalse(token in (self.probe.parent / "startup.log").read_text(encoding="utf-8-sig"))

        def session(bot=BOT, role="Universal", credential=token):
            headers = {"Authorization": "Bearer " + credential, "X-Self-ID": str(bot), "X-Client-Role": role}
            return connect(client["url"], additional_headers=headers, proxy=None)

        for options in ({"bot": BOT + 1}, {"role": "API"}, {"credential": "invalid"}):
            with self.subTest(options=options), self.assertRaises(InvalidStatus):
                async with session(**options):
                    self.fail("unexpected connection")
        async with session() as ws:
            for command in ("帮助", "绑定", "解绑", "签到", "我的余额", "邀请", "普通聊天"):
                await send(ws, command)
            await send(ws, "联调", group=GROUP + 1)
            await send(ws, "联调", group=None, mention=None)
            await send(ws, "联调", mention=None)
            await send(ws, "联调", mention="all")
            await send(ws, "联调", sender=USER + 1)
            await send(ws, "联调", self_id=BOT + 1, mention=BOT + 1)
            await ws.send("not JSON")
            with self.assertRaises(TimeoutError):
                await asyncio.wait_for(ws.recv(), 0.3)  # not even an identity lookup
            private, public = await exchange(ws, "联调", fail_private=fail_private)
            self.assertEqual(private, PRIVATE)
            self.assertIn("私聊未确认" if fail_private else "私聊已提交", public)
            self.assertNotIn(private, public)
            self.assertNotIn("http", private + public)
            await asyncio.wait_for(ws.wait_closed(), 5)
        async with asyncio.timeout(8):
            while True:
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", port)
                except ConnectionRefusedError:
                    break
                writer.close()
                await writer.wait_closed()
                await asyncio.sleep(0.1)
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
