"""Local OneBot clients only. No live account, AstrBot profile, website or database."""

import asyncio
import io
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from zipfile import ZipFile

from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

import build_windows_probe as builder
import windows_probe
from astrbot_plugin_velora import probe
from astrbot_plugin_velora.club_gate import ClubGate
from smoke import BOT, GROUP, USER, send
from verify_club import exchange

IDS = (str(GROUP + 1), str(GROUP), str(BOT), str(USER))


class WindowsProbeTests(unittest.IsolatedAsyncioTestCase):
    def read_config(self, path):
        self.path = path
        self.assertIs(json.loads(path.with_name("plugins.json").read_bytes())["napcat-plugin-builtin"], False)
        self.assertIs(json.loads(path.with_name("webui.json").read_bytes())["disableWebUI"], True)
        network = json.loads(path.read_text(encoding="utf-8"))["network"]
        client, = network.pop("websocketClients")
        self.assertTrue(all(not value for value in network.values()))
        self.assertEqual(urlsplit(client["url"]).hostname, "127.0.0.1")
        self.port = urlsplit(client["url"]).port
        return client["url"], {"Authorization": "Bearer " + client["token"], "X-Self-ID": str(BOT),
                               "X-Client-Role": "Universal"}

    async def check_cleanup(self):
        self.assertFalse(self.path.parent.parent.exists())
        with self.assertRaises(ConnectionRefusedError):
            await asyncio.wait_for(asyncio.open_connection("127.0.0.1", self.port), 5)

    async def test_ids_checked_before_export(self):
        for ids in ((IDS[1], *IDS[1:]), (*IDS[:3], IDS[2]), ("", *IDS[1:]), (*IDS[:3], "１２３４５")):
            with patch.object(windows_probe, "export_client") as export, self.assertRaises(ValueError):
                await windows_probe.run_once(*ids)
            export.assert_not_called()

    async def test_confirmed_probe_does_not_authorize_a_different_account_or_portable_listener(self):
        ids = (IDS[1], *IDS[1:])
        for approval in (None, True, IDS[1:3] + ("987654",), (ids[1], ids[3], ids[2])):
            with self.assertRaises(ValueError):
                windows_probe.check_ids(*ids, confirmed_probe=approval)
        windows_probe.check_ids(*ids, confirmed_probe=ids[1:])
        with self.assertRaises(ValueError):
            await windows_probe.run_once(*ids, confirmed_probe=ids[1:])

    async def test_handshake_and_single_failure_reply(self):
        async def client(path):
            url, headers = self.read_config(path)
            for extra in ({"Authorization": ""}, {"X-Self-ID": str(BOT + 1)}, {"X-Client-Role": "API"}):
                with self.assertRaises(InvalidStatus):
                    async with connect(url, additional_headers=headers | extra, proxy=None):
                        self.fail("Test session admitted a different identity")
            async with connect(url, additional_headers=headers, proxy=None) as ws:
                with self.assertRaises(InvalidStatus):
                    async with connect(url, additional_headers=headers, proxy=None):
                        self.fail("Test session accepted a second client")
                await send(ws, "联调", group=GROUP + 1)
                await send(ws, "联调", sender=USER + 1)
                await send(ws, "联调", mention=None)
                for word in ("绑定", "我的余额", "签到", "邀请", "帮助"):
                    await send(ws, word)
                with self.assertRaises(TimeoutError):
                    await asyncio.wait_for(ws.recv(), 0.2)
                self.assertEqual(await exchange(ws, "联调", fail_private=True), (probe.PRIVATE, probe.FAILURE))
                await ws.wait_closed()

        async with asyncio.timeout(10):
            self.assertEqual(await windows_probe.run_once(*IDS, simulate=client), (False, True))
        await self.check_cleanup()

    async def test_idle_timeout(self):
        async def idle(path):
            self.read_config(path)
        with patch.object(probe, "WINDOW", 0.2), self.assertRaises(TimeoutError):
            await windows_probe.run_once(*IDS, simulate=idle)
        await self.check_cleanup()

    async def test_disconnect_before_confirmation(self):
        async def client(path):
            url, headers = self.read_config(path)
            async with connect(url, additional_headers=headers, proxy=None) as ws:
                await send(ws, "联调")
                self.assertEqual(json.loads(await ws.recv())["action"], "send_private_msg")
                # No acknowledgement. Do not attempt a second delivery on a new connection.
        async with asyncio.timeout(10):
            self.assertEqual(await windows_probe.run_once(*IDS, simulate=client), (False, False))
        await self.check_cleanup()


class BusinessGateTests(unittest.TestCase):
    def setUp(self):
        self.gate = ClubGate(None, {"ws_reverse_token": "example"}, [str(GROUP)], str(BOT),
                             switches={"checkin": True, "balance": True, "invites": False}, connected=True)
        self.event = dict(time=int(time.time()), message_id=1, post_type="message", message_type="group",
                          sub_type="normal", group_id=GROUP, self_id=BOT, user_id=USER,
                          sender={"user_id": USER, "nickname": "not forwarded"}, raw_message="not forwarded",
                          message=[{"type": "at", "data": {"qq": str(BOT)}}, {"type": "text", "data": {"text": " 绑定"}}])

    def test_only_designated_tester_can_trigger_actions(self):
        def make(tester):
            return ClubGate(None, {"ws_reverse_token": "example"}, [str(GROUP)], str(BOT), tester=tester,
                            switches={"checkin": True, "balance": True, "invites": True}, connected=True)

        for tester in ("", str(BOT), "１２３４５", USER):
            with self.subTest(tester=tester), self.assertRaises(ValueError):
                make(tester)
        gate = make(str(USER))
        outsider = self.event | {"user_id": USER + 1, "sender": {"user_id": USER + 1}}
        for word in ("帮助", "绑定", "签到", "余额", "邀请", "解绑"):
            parts = [outsider["message"][0], {"type": "text", "data": {"text": word}}]
            self.assertIsNone(gate.incoming(outsider | {"message": parts}))
        self.assertEqual(gate.recent, {})
        self.assertEqual(gate.incoming(self.event)["user_id"], USER)
        self.assertFalse(gate.permit_action("send_private_msg", USER + 1, "test"))
        self.assertTrue(gate.permit_action("send_private_msg", USER, "test"))

    def test_only_clean_commands_and_no_replay(self):
        for word in ("邀请", "我的邀请", "联调", "普通聊天"):
            parts = [self.event["message"][0], {"type": "text", "data": {"text": word}}]
            self.assertIsNone(self.gate.incoming(self.event | {"message": parts}))
        for extra in ({"time": 1}, {"post_type": "request"}, {"group_id": GROUP+1}, {"sender": {"user_id": USER+1}},
                      {"message": self.event["message"] + [{"type": "file"}]}, {"message": "绑定"}):
            self.assertIsNone(self.gate.incoming(self.event | extra))
        accepted = self.gate.incoming(self.event)
        self.assertEqual(accepted["raw_message"], "绑定")
        self.assertNotIn("not forwarded", str(accepted))
        self.assertIsNone(self.gate.incoming(self.event))
        self.gate.disconnected()
        self.assertIsNone(self.gate.incoming(self.event))

    def test_only_text_to_authorized_target_and_correlated_receipt(self):
        params = {"user_id": USER, "message": [{"type": "text", "data": {"text": "test"}}]}
        call = {"action": "send_private_msg", "params": params, "echo": {"seq": 1}}
        self.assertIsNone(self.gate.outgoing(call))
        self.gate.incoming(self.event)
        self.assertIsNone(self.gate.outgoing(call | {"action": "get_stranger_info"}))
        self.assertIsNone(self.gate.outgoing(call | {"params": params | {"user_id": USER + 1}}))
        self.assertIsNone(self.gate.outgoing(call | {"params": params | {"message": [{"type": "file"}]}}))
        self.assertEqual(self.gate.outgoing(call | {"params": params | {"extra": True}}), call)
        self.assertIsNone(self.gate.outgoing(call | {"echo": {"seq": 2}}))
        self.assertIsNone(self.gate.incoming({"echo": {"seq": True}}))
        reply = dict(status="ok", retcode=0, data={"message_id": 3, "secret": "not forwarded"}, echo={"seq": 1})
        self.assertEqual(self.gate.incoming(reply)["data"], {"message_id": 3})
        self.assertIsNone(self.gate.incoming(reply))


class PackageTests(unittest.TestCase):
    def test_reject_unverified_input(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(builder, "INPUT", Path(tmp)):
            (Path(tmp) / builder.PYTHON[0]).write_bytes(b"incorrect download")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                builder.verified(builder.PYTHON)

    @unittest.skipUnless(all((builder.INPUT / name).is_file() for name, _ in (builder.PYTHON, builder.WHEEL)),
                         "optional pinned Windows package inputs not downloaded")
    def test_package_allowlist(self):
        with ZipFile(io.BytesIO(builder.build())) as bundle:
            self.assertEqual(set(bundle.namelist()), {"README.txt", "1-Offline.cmd", "2-QQ-Test.cmd", "check.pyz",
                                                     "websockets-LICENSE.txt", *("runtime/" + s for s in builder.RUNTIME)})
            self.assertNotIn(b"--probe", bundle.read("1-Offline.cmd"))
            with ZipFile(io.BytesIO(bundle.read("check.pyz"))) as app:
                files = {s for s in app.namelist() if not s.startswith("websockets/")}
                self.assertEqual(files, {"__main__.py", "local_guards.py", "astrbot_plugin_velora/__init__.py",
                                         "astrbot_plugin_velora/onebot.py", "astrbot_plugin_velora/probe.py"})
                self.assertTrue(all(s.endswith((".py", "/LICENSE")) for s in app.namelist()))


if __name__ == "__main__":
    unittest.main()
