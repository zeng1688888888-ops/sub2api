"""The Windows launcher must not depend on a live account, server or developer profile."""

import hashlib
import io
import json
import os
import socket
import sys
import tempfile
import unittest
from contextlib import ExitStack, nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

import windows_local as win
from astrbot_plugin_velora.club_gate import ClubGate
from astrbot_plugin_velora.velora import private_text, site_url
from smoke import USER


class WindowsLocalTests(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.cfg = {"group": "2100001", "bot": "3900000001"}

    def test_require_reply_never_falls_back_to_normal_stack(self):
        with (patch.object(sys, 'argv', ['launcher', '--require-reply']), patch('sys.stderr', io.StringIO()),
              patch.object(win, 'settings') as settings, self.assertRaises(SystemExit) as stopped):
            win.main()
        self.assertEqual(stopped.exception.code, 2)
        settings.assert_not_called()
        with (patch.object(sys, 'argv', ['launcher', '--napcat-node', '--require-reply']),
              patch.object(win, 'settings', return_value=self.cfg), patch.object(win, 'user_workspace', return_value=self.work),
              patch('windows_direct.run', return_value=None) as run):
            win.main()
            run.assert_called_once_with(self.cfg, self.work, launch_node=True, require_reply=True)

    def test_wrong_scan_reports_failure_only_after_releasing_probe(self):
        from windows_napcat import BotAccountMismatch

        tk = Mock()
        def check_released(title, message):
            with win.FileLock(self.work / ".napcat.lock", timeout=0):
                self.assertIn("联调已停止", title)
                self.assertEqual(message, "账号不一致")

        tk.messagebox.showerror.side_effect = check_released
        with (patch.object(sys, "argv", ["launcher", "--napcat-node"]), patch.dict(sys.modules, tkinter=tk),
              patch.object(win, "settings", return_value=self.cfg), patch.object(win, "user_workspace", return_value=self.work),
              patch("windows_direct.run", side_effect=BotAccountMismatch("账号不一致")), patch("sys.stdout", io.StringIO()) as out,
              self.assertRaises(SystemExit) as stopped):
            win.main()
        self.assertEqual(stopped.exception.code, 1)
        tk.messagebox.showerror.assert_called_once()
        self.assertEqual(out.getvalue().strip(), "账号不一致")

    def test_ids_and_config_errors(self):
        path = self.work / "qq.local.json"
        for value in (None, {}, self.cfg | {"group": "012345"}, self.cfg | {"bot": 12345},
                      self.cfg | {"bot": "../12345"}, self.cfg | {"group": "9999999999999"}):
            path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaises(SystemExit):
                win.settings(self.work)
        path.write_text(json.dumps(self.cfg), encoding="utf-8-sig")
        self.assertEqual(win.settings(self.work), self.cfg)
        for sender in (None, "", 123456, self.cfg["bot"], "012345", "１２３４５", "12345 \n"):
            path.write_text(json.dumps(self.cfg | {"test_sender": sender}), encoding="utf-8")
            with self.subTest(sender=sender), self.assertRaises(SystemExit):
                win.settings(self.work)
        path.write_text(json.dumps(self.cfg | {"test_sender": "123456"}), encoding="utf-8")
        self.assertEqual(win.settings(self.work)["test_sender"], "123456")

    def test_only_one_local_network_and_no_config_overwrite(self):
        path = win.prepare_client(self.work, self.cfg)
        self.assertEqual(path.name, "onebot11_3900000001.json")
        self.assertEqual({p.name for p in path.parent.iterdir()}, {path.name, "plugins.json", "webui.json", "napcat.json"})
        core = win.read_json(path.with_name("napcat.json"))
        self.assertEqual((core["packetBackend"], core["packetServer"], core["o3HookMode"]), ("disable", "", 0))
        self.assertFalse(core["fileLog"] or core["autoTimeSync"] or any(core["bypass"].values()))
        self.assertIs(win.read_json(path.with_name("plugins.json"))["napcat-plugin-builtin"], False)
        ui = win.read_json(path.with_name("webui.json"))
        self.assertIs(ui["disableWebUI"], True)
        self.assertEqual((ui["host"], ui["autoLoginAccount"]), ("127.0.0.1", ""))
        self.assertEqual((ui["accessControlMode"], ui["ipWhitelist"]), ("whitelist", ["127.0.0.1"]))
        self.assertIs(ui["enableXForwardedFor"], False)
        config = win.read_json(path)
        network = config["network"]
        self.assertEqual([name for name, entries in network.items() if entries], ["websocketClients"])
        client, = network["websocketClients"]
        self.assertEqual(client["url"], f"ws://127.0.0.1:{win.WS}/ws")
        self.assertEqual(client["messagePostFormat"], "array")
        self.assertFalse(client["reportSelfMessage"] or client["debug"] or config["enableLocalFile2Url"])
        profile = win.read_json(self.work / "profile/data/cmd_config.json")
        self.assertEqual(profile["platform_settings"]["id_whitelist"], [self.cfg["group"]])
        self.assertTrue(client["token"] == profile["platform"][0]["ws_reverse_token"])
        original = path.read_bytes()
        win.prepare_client(self.work, self.cfg)
        self.assertTrue(original == path.read_bytes())
        with self.assertRaises(SystemExit):
            win.prepare_client(self.work, self.cfg | {"bot": "1234567"})
        path.write_text("{}", encoding="ascii")
        with self.assertRaises(SystemExit):
            win.prepare_client(self.work, self.cfg)
        self.assertEqual(path.read_text(), "{}")

    def test_napcat_config_upgrades_original_export_without_restarting_or_rewriting(self):
        (self.work / "qq.local.json").write_text(json.dumps(self.cfg), encoding="utf-8")
        with (patch.object(win, "WORK", self.work), patch.object(os, "getlogin", return_value="desktop"),
              patch.object(sys, "argv", ["launcher", "--napcat-config"]), patch("sys.stdout", io.StringIO()) as out):
            with self.assertRaises(SystemExit):
                win.main()  # Cannot mint a new profile or token in this mode.
            work = win.user_workspace(self.work)
            self.assertFalse((work / "profile").exists())
            path = win.prepare_client(work, self.cfg)
            for name in ("plugins.json", "webui.json", "napcat.json"):
                path.with_name(name).unlink()
            # Legacy launcher used Windows newlines.
            original = path.read_bytes().replace(b"\n", b"\r\n")
            path.write_bytes(original)
            with (win.FileLock(self.work / ".launcher.lock"), win.FileLock(work / "profile/.start.lock"),
                  patch.object(win.start, "prepare", side_effect=AssertionError),
                  patch.object(win, "start_services", side_effect=AssertionError)):
                win.main()
                win.main()
            self.assertTrue(path.read_bytes() == original)
            self.assertIs(win.read_json(path.with_name("webui.json"))["disableWebUI"], True)
            self.assertIs(win.read_json(path.with_name("plugins.json"))["napcat-plugin-builtin"], False)
            self.assertEqual(win.read_json(path.with_name("napcat.json"))["packetBackend"], "disable")
            self.assertNotIn((work / "profile/onebot.token").read_text(), out.getvalue())

    def test_napcat_config_rejects_mixed_or_changed_files_before_writing(self):
        path = win.prepare_client(self.work, self.cfg)
        path.with_name("plugins.json").unlink()
        webui = path.with_name("webui.json")
        for target, changed in ((webui, b'{"disableWebUI":false}'), (path, b'{}'),
                                (path.with_name("onebot11_123456.json"), b'{}')):
            with self.subTest(name=target.name):
                old = target.read_bytes() if target.exists() else None
                target.write_bytes(changed)
                with self.assertRaises(SystemExit):
                    win.prepare_client(self.work, self.cfg, existing_only=True)
                self.assertFalse(path.with_name("plugins.json").exists())
                self.assertEqual(target.read_bytes(), changed)
                if old is None:
                    target.unlink()
                else:
                    target.write_bytes(old)
        path.with_name("plugins.json").write_bytes(b'{\n  "napcat-plugin-builtin": 0\n}')
        with self.assertRaises(SystemExit):
            win.prepare_client(self.work, self.cfg)

    def test_launcher_isolates_profiles_by_actual_account(self):
        (self.work / "qq.local.json").write_text(json.dumps(self.cfg), encoding="utf-8")
        # Neither the shared legacy paths nor a different account's token may be reused.
        for old in ("profile", "client"):
            (self.work / old).write_text("reserved", encoding="ascii")
        with (patch.object(win, "WORK", self.work), patch.object(sys, "argv", ["launcher", "--init-only"]),
              patch.dict(os.environ, USERNAME="desktop"), patch("sys.stdout", io.StringIO())):
            paths = []
            for account in ("builder", "desktop", "Desktop"):
                with patch.object(os, "getlogin", return_value=account):
                    win.main()
                    work = win.bot_workspace(self.work, self.cfg["bot"])
                    paths.append(work)
                    self.assertTrue((work / "client" / f"onebot11_{self.cfg['bot']}.json").is_file())
            self.assertNotEqual(paths[0], paths[1])
            self.assertEqual(paths[1], paths[2])
            self.assertFalse((paths[0] / "profile/onebot.token").read_bytes() ==
                             (paths[1] / "profile/onebot.token").read_bytes())
        for old in ("profile", "client"):
            self.assertEqual((self.work / old).read_text(), "reserved")

    def test_bot_switch_keeps_old_export_and_credentials_separate(self):
        with patch.object(os, "getlogin", return_value="desktop"):
            root = win.user_workspace(self.work)
            original = win.prepare_client(root, self.cfg)
            old = {p.name: p.read_bytes() for p in original.parent.iterdir()}
            switched = self.cfg | {"test_sender": self.cfg["bot"], "bot": "1234567"}
            with win.FileLock(root / "profile/.start.lock", timeout=0):
                with self.assertRaises(SystemExit):
                    win.bot_workspace(self.work, switched["bot"], existing_only=True)
                self.assertEqual(list(root.glob("bot-*")), [])
                new = win.bot_workspace(self.work, switched["bot"])
                self.assertNotEqual(root, new)
                win.prepare_client(new, switched)
                self.assertEqual(win.bot_workspace(self.work, switched["bot"], existing_only=True), new)
                self.assertEqual(win.bot_workspace(self.work, self.cfg["bot"]), root)
                self.assertFalse((new / "profile/onebot.token").read_bytes() == (root / "profile/onebot.token").read_bytes())
            self.assertTrue(old == {p.name: p.read_bytes() for p in original.parent.iterdir()})

    def test_configured_group_needs_interactive_scoped_consent_and_never_for_website(self):
        group = self.cfg["group"]
        cfg = self.cfg | {"test_sender": "1234567"}
        for lab, tty, answers, config in ((False, True, [group, "YES"], cfg),
                                          (False, False, [group], cfg),
                                          (True, True, [group], cfg),
                                          (False, True, [group, "1234567"], self.cfg)):
            with (self.subTest(lab=lab, answers=answers), patch("sys.stdout", io.StringIO()),
                  patch("sys.stdin.isatty", return_value=tty), patch("builtins.input", side_effect=answers),
                  self.assertRaises(SystemExit)):
                win.prompt_test_ids(config, lab=lab)
        with (patch("sys.stdin.isatty", return_value=True), patch("sys.stdout", io.StringIO()),
              patch("builtins.input", side_effect=[group, "PROBE " + group, "123456", "123456"])):
            ids, approval = win.prompt_test_ids(cfg, lab=False)
            self.assertEqual(ids, (group, group, cfg["bot"], cfg["test_sender"]))
            self.assertEqual(approval, ids[1:])
            for lab in (True, False):
                self.assertEqual(win.prompt_test_ids(cfg, lab=lab), ((group, "123456", *ids[2:]), None))

    def test_database_must_be_initialized_local_and_available(self):
        config = self.work / "config.yaml"
        config.write_text("database: {host: localhost, port: 5432}", encoding="utf-8")
        with self.assertRaises(SystemExit):
            win.check_database(self.work)
        (self.work / ".installed").touch()
        with patch.object(win, "listening", return_value=True) as listening:
            self.assertEqual(win.check_database(self.work), 5432)
            listening.assert_called_once_with(5432)
            listening.return_value = False
            with self.assertRaises(SystemExit):
                win.check_database(self.work)
            listening.reset_mock()
            for invalid in ("{host: db.example.com}", "{host: 127.0.0.1, port: 65536}", "{host: localhost, port: true}", "{"):
                config.write_text("database: " + invalid, encoding="utf-8")
                with self.assertRaises(SystemExit):
                    win.check_database(self.work)
            listening.assert_not_called()

    def test_occupied_port_is_left_alone(self):
        with socket.socket() as other:
            other.bind((win.HOST, 0))
            other.listen()
            port = other.getsockname()[1]
            with self.assertRaisesRegex(SystemExit, str(port)):
                win.check_ports([port])
            self.assertTrue(win.listening(port))

    def test_update_only_switches_after_build_and_keeps_last_good_binary_for_restart(self):
        vite = self.work / 'node_modules/vite/bin/vite.js'
        vite.parent.mkdir(parents=True)
        vite.touch()
        server = self.work / win.SERVER.name
        server.touch()
        started = []

        def spawn(cmd, *, stdout, **kwargs):
            proc = Mock(stdin=io.BytesIO())
            proc.poll.return_value = None
            name = Path(stdout.name).stem
            if name == 'astrbot':
                stdout.write(win.ClubGate.READY.encode() + b'\n')
                stdout.flush()
            if name == 'backend':
                started.append(cmd[0])
                if cmd[0].read_bytes() == b'bad build':
                    raise OSError('cannot start')
            return proc

        with (patch.object(win, 'FRONTEND', self.work), patch.object(win.shutil, 'which', return_value='node'),
              patch.object(win, 'check_database', return_value=5432), patch.object(win, 'check_ports'),
              patch.object(win, 'redis_binary', return_value='redis'), patch.object(win, 'listening', return_value=True),
              patch.object(win, 'public_ready', return_value=True), patch.object(win.subprocess, 'Popen', side_effect=spawn),
              patch('sys.stdout', io.StringIO()), ExitStack() as stack):
            services = win.managed_services(stack, self.work, self.cfg, self.work, server=server)
            original = dict(services.processes)
            with self.assertRaises(SystemExit):
                services.restart_web(Mock(side_effect=SystemExit('compile failed')))
            self.assertEqual(services.processes, original)
            original['backend'].terminate.assert_not_called()
            original['frontend'].terminate.assert_not_called()

            def stage(path):
                self.assertNotEqual(path, started[-1])
                self.assertEqual(path.parent, self.work)
                services.processes['backend'].terminate.assert_not_called()
                path.write_bytes(b'ready')

            services.restart_web(stage)
            updated = started[-1]
            services.restart_web()
            self.assertEqual(started, [server, updated, updated])
            with self.assertRaises(OSError):
                services.restart_web(lambda path: path.write_bytes(b'bad build'))
            self.assertEqual(set(services.processes), {'redis', 'astrbot'})
            services.restart_web()
            self.assertEqual(started[-1], updated)
            services.restart_web(stage)
            self.assertEqual(started[-1], server)
            for name in ('redis', 'astrbot'):
                self.assertIs(services.processes[name], original[name])
                original[name].terminate.assert_not_called()

    def test_check_uses_disposable_stack_while_normal_launcher_is_locked(self):
        (self.work / "qq.local.json").write_text(json.dumps(self.cfg), encoding="utf-8")
        with (patch.object(win, "WORK", self.work), patch.object(os, "getlogin", return_value="desktop"),
              patch.object(sys, "argv", ["launcher", "--check"]), patch("sys.stdout", io.StringIO()),
              win.FileLock(self.work / ".launcher.lock", timeout=0)):
            live = win.user_workspace(self.work)
            original = win.prepare_client(live, self.cfg)
            before = original.read_bytes()
            tmp = live / "qq-fixture-test"
            tmp.mkdir()
            data, seed, bot = tmp / "backend", Mock(), Mock()
            with (win.FileLock(live / "profile/.start.lock", timeout=0),
                  patch("verify_windows.fixture", return_value=nullcontext((tmp, data, seed))),
                  patch.object(win, "build_server") as build,
                  patch.object(win, "managed_services", return_value=win.Services({"astrbot": bot}, Mock())) as launch,
                  patch.object(win, 'stop') as stop, patch('verify_windows.exercise_without_bot') as without_bot,
                  patch("verify_windows.exercise") as exercise):
                win.main()
                stop.assert_called_once_with(bot)
                without_bot.assert_awaited_once_with(exercise.await_args.args[2])
                exercise.await_args.kwargs['restart_web']()
                launch.return_value.restart_web.assert_called_once_with(build)
            build.assert_called_once_with(tmp / win.SERVER.name)
            self.assertEqual(launch.call_args.args[1:], (tmp, self.cfg | {"test_sender": str(USER)}, data))
            self.assertEqual(launch.call_args.kwargs["server"], tmp / win.SERVER.name)
            self.assertIs(launch.call_args.kwargs["web_pairing"], True)
            ports = launch.call_args.kwargs["ports"]
            self.assertEqual(len(set(ports)), 4)
            self.assertTrue(set(ports).isdisjoint(win.DEFAULT_PORTS))
            seed.assert_called_once_with()
            exercise.assert_awaited_once()
            _, exported, base, ws = exercise.await_args.args
            self.assertEqual(base, f"http://{win.HOST}:{ports.web}")
            self.assertEqual(ws, f"ws://{win.HOST}:{ports.ws}/ws")
            client, = exported["network"]["websocketClients"]
            self.assertEqual(client["url"], ws)
            profile = win.read_json(tmp / "profile/data/cmd_config.json")["platform"][0]
            self.assertEqual(profile["ws_reverse_port"], ports.ws)
            self.assertTrue(profile["ws_reverse_token"] == client["token"])
            self.assertFalse(client["token"] == win.read_json(original)["network"]["websocketClients"][0]["token"])
            self.assertTrue(original.read_bytes() == before)

    def test_redis_fingerprint_and_path(self):
        path = self.work / "redis-server.exe"
        path.write_bytes(b"test data, not an executable")
        cfg = {"redis_exe": str(path), "redis_sha256": hashlib.sha256(path.read_bytes()).hexdigest().upper()}
        self.assertEqual(win.redis_binary(cfg), path)
        path.write_bytes(b"changed")
        for invalid in (cfg, {}, cfg | {"redis_exe": path.name}, cfg | {"redis_sha256": ""}):
            with self.assertRaises(SystemExit):
                win.redis_binary(invalid)

    def test_backend_exit_reports_migration_without_log_secrets(self):
        log = self.work / "backend.log"
        log.write_bytes(b"Failed to initialize application: migration 253_example.sql checksum mismatch (db=private)")
        proc = Mock()
        proc.poll.return_value = 1
        with self.assertRaisesRegex(SystemExit, "253_example.sql") as error:
            win.check_processes({"backend": proc}, self.work)
        self.assertNotIn("private", str(error.exception))
        log.write_bytes(b"unrelated failure")
        with self.assertRaisesRegex(SystemExit, "backend 已退出"):
            win.check_processes({"backend": proc}, self.work)

    def test_no_ambient_overrides_or_sensitive_log_output(self):
        with patch.dict(os.environ, {"PATH": "path", "PGHOST": "elsewhere", "SERVER_HOST": "0.0.0.0",
                                     "NODE_OPTIONS": "unexpected", "DATABASE_URL": "unexpected", "VITE_KEY": "secret",
                                     "QQ_CLUB_BOT_SECRET": "unexpected", "AUTO_SETUP": "true"}, clear=True):
            self.assertEqual(win.service_env(), {"PATH": "path"})
        log = io.BytesIO(f"secret\n{ClubGate.CONNECTED}\r\n{ClubGate.PAIR_RECEIVED}\n{ClubGate.PAIR_LINKED}\n{ClubGate.DISCONNECTED}\n".encode())
        with patch("sys.stdout", io.StringIO()) as output:
            win.connection_updates(log)
            win.connection_updates(log)
            self.assertNotIn("secret", output.getvalue())
            self.assertEqual(output.getvalue().count("已连接"), 1)
            self.assertIn(ClubGate.PAIR_RECEIVED, output.getvalue())
            self.assertIn(ClubGate.PAIR_LINKED, output.getvalue())
            self.assertIn("已断开", output.getvalue())

    def test_links_stay_on_the_test_computer(self):
        with patch.dict(os.environ, QQ_CLUB_LOCAL_WEB_PORT="8080"):
            self.assertEqual(site_url("/qq-binding").splitlines()[0], "http://127.0.0.1:8080/qq-binding")
            invite = private_text("affiliate", {"aff_code": "TEST_CODE", "invited_count": 0,
                                                "available_quota": 0, "history_quota": 0})
            self.assertIn("http://127.0.0.1:8080/register?aff=TEST_CODE\n", invite)
            self.assertNotIn("velora-api.com", invite)
        for bad in ("80", "65536", "8080@example.com"):
            with patch.dict(os.environ, QQ_CLUB_LOCAL_WEB_PORT=bad), self.assertRaises(ValueError):
                site_url("/qq-binding")


if __name__ == "__main__":
    unittest.main()
