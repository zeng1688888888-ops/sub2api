import io
import json
import os
import queue
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import windows_direct as direct
from astrbot_plugin_velora import probe
from astrbot_plugin_velora.probe import PRIVATE, RECEIVED, ProbeGate


class DirectTest(unittest.TestCase):
    ids = ("2200001", "1200001", "3200001")

    def test_piped_approval_is_ignored_and_wrong_confirmation_stops(self):
        group = self.ids[0]
        with patch("sys.stdin", io.StringIO(f"PROBE {group}\n")):
            self.assertTrue(direct.receive_only(group))
        with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=EOFError):
            self.assertTrue(direct.receive_only(group))
        with (patch("sys.stdin.isatty", return_value=True),
              patch("builtins.input", side_effect=["", "YES", "PROBE 2200002", f"PROBE {group}"])):
            self.assertTrue(direct.receive_only(group))
            for _ in range(2):
                with self.assertRaises(SystemExit):
                    direct.receive_only(group)
            self.assertFalse(direct.receive_only(group))

    def test_no_sender_no_listener(self):
        with self.assertRaises(SystemExit):
            direct.run({"group": self.ids[0], "bot": self.ids[1]}, None)

    def test_reply_requirement_cannot_authorize_redirected_input(self):
        cfg = dict(zip(('group', 'bot', 'test_sender'), self.ids))
        with (patch('sys.stdin', io.StringIO('PROBE 2200001\n')), patch('sys.stdout', io.StringIO()),
              patch.object(direct.subprocess, 'Popen') as start, self.assertRaisesRegex(SystemExit, '交互终端')):
            direct.run(cfg, None, launch_node=True, require_reply=True)
        start.assert_not_called()

    def test_reply_check_before_qr_and_distinct_receipts(self):
        cfg = dict(zip(('group', 'bot', 'test_sender'), self.ids))
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for first in ('CONFIRMATION_REJECTED', 'RECEIVE_ONLY', 'ONE_RESPONSE'):
            with (self.subTest(first=first), patch('sys.stdin.isatty', return_value=True),
                  patch('sys.stdout', io.StringIO()), patch.object(direct, 'listening', return_value=True),
                  patch.object(direct.subprocess, 'Popen') as start, patch('windows_napcat.NodeProbe') as node):
                def launch(*args, cwd, **kwargs):
                    client = cwd / 'profile/client' / f"onebot11_{cfg['bot']}.json"
                    client.parent.mkdir(parents=True)
                    client.touch()
                    proc = start.return_value
                    proc.poll.return_value = None
                    lines = [first, probe.TRIGGERED, probe.PRIVATE_UNCONFIRMED, probe.CONFIRMED, probe.STOPPED]
                    proc.stdout = io.BytesIO('\n'.join(lines).encode())
                    return proc

                start.side_effect = launch
                if first == 'ONE_RESPONSE':
                    outcome = direct.run(cfg, work, launch_node=True, require_reply=True)
                    node.assert_called_once()
                    self.assertIs(node.call_args.args[-1], False)
                    self.assertEqual(outcome, f'{probe.PRIVATE_UNCONFIRMED}\n{probe.CONFIRMED}')
                else:
                    with self.assertRaisesRegex(SystemExit, '未启动扫码'):
                        direct.run(cfg, work, launch_node=True, require_reply=True)
                    node.assert_not_called()
                self.assertEqual(list(work.iterdir()), [])

    def test_direct_requires_current_ids_and_starts_a_fresh_probe_only(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(direct, "WORK", work))
        self.enterContext(patch.dict(os.environ, QQ_CLUB_BOT_SECRET="", QQ_CLUB_BACKEND_PORT="",
                                      VELORA_PROBE_RECEIVE_ONLY="0", QQ_CLUB_LOCAL_WEB_PORT="8080"))
        (work / "qq.local.json").write_text(json.dumps(dict(zip(("group", "bot", "test_sender"), self.ids))))
        root = work / "test"
        with patch.object(direct.start, "run_cli") as cli, patch("sys.stdin", io.StringIO()), patch("sys.stdout", io.StringIO()):
            with self.assertRaises(SystemExit):
                direct.serve(root, 6210, self.ids)
            with self.assertRaises(SystemExit):
                direct.serve(root, 6211, (*self.ids[:2], "4200001"))
            with patch.dict(os.environ, QQ_CLUB_BOT_SECRET="unexpected"), self.assertRaises(SystemExit):
                direct.serve(root, 6211, self.ids)
            self.assertFalse(root.exists())
            direct.serve(root, 6211, self.ids)
            cli.assert_called_once_with(root)
        self.assertEqual(os.environ["VELORA_PROBE_RECEIVE_ONLY"], "1")
        self.assertNotIn("QQ_CLUB_LOCAL_WEB_PORT", os.environ)
        self.assertNotIn("QQ_CLUB_BOT_SECRET", os.environ)
        self.assertTrue((root / ".velora-probe").is_file())
        self.assertFalse((root / "onebot.token").exists())
        self.assertFalse((root / "client").exists())

    def test_passive_event_never_reaches_astrbot_or_triggers_actions(self):
        group, bot, sender = map(int, self.ids)
        gate = ProbeGate(None, {"ws_reverse_token": "test"}, *self.ids, receive_only=True)
        event = dict(post_type="message", message_type="group", sub_type="normal", group_id=group,
                     user_id=sender, sender={"user_id": sender}, self_id=bot, time=int(time.time()), message_id=3,
                     message=[{"type": "at", "data": {"qq": str(bot)}}, {"type": "text", "data": {"text": " 联调"}}])
        with patch("sys.stdout", io.StringIO()) as status:
            for extra in ({"group_id": group + 1}, {"user_id": sender + 1, "sender": {"user_id": sender + 1}},
                          {"self_id": bot + 1}, {"message": event["message"][1:]}):
                self.assertIsNone(gate.incoming(event | extra))
            self.assertFalse(gate.finished.is_set())
            self.assertIsNone(gate.incoming(event))
            self.assertTrue(gate.finished.is_set())
            self.assertIsNone(gate.incoming(event))
            self.assertEqual(status.getvalue().splitlines(), [RECEIVED])
        for action in ("send_private_msg", "send_group_msg", "get_group_member_info"):
            self.assertFalse(gate.permit_action(action, sender, PRIVATE))
        self.assertFalse(gate.sent)

    def test_reply_progress_separates_private_and_group_receipts(self):
        for private_ok, group_ok in ((False, True), (True, False), (True, True)):
            with self.subTest(private=private_ok, group=group_ok), patch('sys.stdout', io.StringIO()) as status:
                gate = ProbeGate(object(), {"ws_reverse_token": "test"}, *self.ids)
                self.assertTrue(gate.permit_command(gate.group, gate.sender, 1, '联调'))
                gate.acknowledged('get_group_member_info', True)
                gate.acknowledged('send_private_msg', private_ok)
                self.assertFalse(gate.finished.is_set())
                gate.acknowledged('send_group_msg', group_ok)
                self.assertTrue(gate.finished.is_set())
                events = queue.SimpleQueue()
                direct.read_status(io.BytesIO(status.getvalue().encode()), events)
                self.assertEqual(events.get_nowait(), probe.TRIGGERED)
                self.assertEqual(events.get_nowait(), probe.PRIVATE_CONFIRMED if private_ok else probe.PRIVATE_UNCONFIRMED)
                self.assertEqual(events.get_nowait(), probe.CONFIRMED if group_ok else probe.UNCONFIRMED)
                self.assertTrue(events.empty())

    def test_output_only_exports_known_markers(self):
        events = queue.SimpleQueue()
        direct.read_status(io.BytesIO(b"other output\r\nRECEIVE_ONLY\r\nunknown\xff\n"), events)
        self.assertEqual(events.get_nowait(), "RECEIVE_ONLY")
        self.assertTrue(events.empty())


if __name__ == "__main__":
    unittest.main()
