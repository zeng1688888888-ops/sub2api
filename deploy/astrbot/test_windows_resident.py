"""Desktop mode must never need a live QQ account or a developer database in tests."""

import io
import json
import queue
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

import windows_resident as app
from astrbot_plugin_velora.club_gate import ClubGate
from astrbot_plugin_velora.probe import client_config


class ResidentTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.cfg = {'group': '2200001', 'bot': '1200001', 'test_sender': '3200001'}
        self.session = app.Resident(self.cfg)
        self.enterContext(patch.object(app.site, 'WORK', self.work))
        self.enterContext(patch.object(app.site.os, 'getlogin', return_value='local-test'))
        self.path = self.work / 'qq.local.json'
        self.path.write_text(json.dumps(self.cfg))

    def test_never_defaults_to_all_members_or_uses_changed_accounts(self):
        for sender in (None, '', self.cfg['bot']):
            with self.assertRaises(SystemExit):
                app.Resident(dict(self.cfg, test_sender=sender))
        for key in self.cfg:
            self.path.write_text(json.dumps(dict(self.cfg, **{key: '5555555'})))
            with patch.object(app.site, 'check_database') as database, self.assertRaisesRegex(SystemExit, '配置已改变'):
                self.session.serve()
            database.assert_not_called()

    def test_both_locks_exclude_second_instance_before_launch(self):
        parent = app.site.user_workspace(self.work)
        for path in (parent / '.napcat.lock', self.work / '.launcher.lock'):
            with app.FileLock(path, timeout=0), patch.object(app.site, 'check_ports') as ports:
                self.session.run()
                self.assertEqual(self.session.events.get_nowait()[0], 'finished')
                ports.assert_not_called()
        with app.FileLock(parent / '.napcat.lock', timeout=0):
            pass

    def test_regular_export_is_validated_not_modified_or_replaced_by_a_probe(self):
        path = app.site.prepare_client(self.work, self.cfg)
        before = path.read_bytes()
        target = self.work / 'runtime'
        with self.assertRaises(SystemExit):
            app.napcat.configure(target, path, app.site.WS)
        app.napcat.configure(target, path, app.site.WS, resident=True)
        self.assertTrue(path.read_bytes() == before)
        cfg = json.loads((target / 'state/config' / path.name).read_bytes())
        expected = json.loads(before)
        expected['network']['websocketClients'][0]['reconnectInterval'] = 5000
        self.assertTrue(cfg == expected)
        self.assertEqual(cfg['network']['websocketClients'][0]['url'], 'ws://127.0.0.1:6210/ws')
        for invalid in (client_config(app.site.WS, 'a' * 43), expected | {'enableLocalFile2Url': True}):
            path.write_text(json.dumps(invalid, indent=2))
            with self.assertRaises(SystemExit):
                app.napcat.configure(self.work / 'other', path, app.site.WS, resident=True)
            self.assertFalse((self.work / 'other').exists())

    def test_reconnect_ignores_login_like_content_and_only_shows_known_stages(self):
        post = Mock()
        login = app.ResidentLogin(self.work, self.session.ids, post)
        login.proc, login.events = Mock(), queue.SimpleQueue()
        login.proc.poll.return_value = None
        login.seen.add('qr')
        private = ClubGate.RECEIPTS['send_private_msg', False]
        public = ClubGate.RECEIPTS['send_group_msg', True]
        notices = [ClubGate.SLOW_STEPS['site'], ClubGate.PRIVATE_PENDING, ClubGate.SLOW_STEPS['send_group_msg']]
        data = ['ignored', ClubGate.CONNECTED, 'sensitive', ClubGate.COMMAND, *notices, private, public, ClubGate.DISCONNECTED]
        login.read_updates(io.BytesIO(('\r\n'.join(data) + '\r\n').encode()))
        self.assertFalse(login.online)
        self.assertTrue(login.connected)
        login.events.put('qr')
        login.events.put('unexpected')
        login.poll_client()
        login.read_updates(io.BytesIO((ClubGate.CONNECTED + '\n').encode()))
        self.assertTrue(login.online)
        self.assertEqual([c.args[1] for c in post.call_args_list if c.args[0] == 'bot'], [
            ('已连接', True, False), ('断线重连中', False, False), ('已连接', True, False)])
        self.assertEqual([c.args for c in post.call_args_list if c.args[0] != 'bot'], [
            ('status', app.ONLINE), ('receipt', ClubGate.COMMAND), *(('receipt', label) for label in notices),
            ('receipt', private), ('receipt', public),
            ('status', app.RECONNECTING), ('status', app.ONLINE),
        ])

    def pending_login(self, stack):
        def launch(owner, root):
            proc = Mock()
            proc.poll.return_value = None
            owner.callback(proc.terminate)
            return proc, queue.SimpleQueue()

        self.enterContext(patch.object(app.napcat, 'launch', side_effect=launch))
        login = self.session.begin_login(stack, self.work / 'runtime', self.work / 'client', app.site.WS)
        login.seen.add('qr')
        login.events.put('scanned')
        with patch.object(app.time, 'monotonic', return_value=30):
            login.poll_client()
        self.assertFalse(login.retryable)
        with patch.object(app.time, 'monotonic', return_value=30 + app.CONFIRM_WAIT):
            login.poll_client()
        self.assertTrue(login.retryable)
        login.proc.terminate.assert_not_called()
        return login

    def test_timeout_keeps_waiting_and_late_login_wins_over_retry(self):
        with ExitStack() as stack, patch.object(app.napcat, 'unpack') as unpack:
            login = self.pending_login(stack)
            self.session.retry_login.set()
            login.session_path.mkdir(parents=True)
            self.assertIs(self.session.poll_login(login, io.BytesIO()), login)
            self.assertFalse(login.retryable)
            self.assertFalse(login.online)
            login.read_updates(io.BytesIO((ClubGate.CONNECTED + '\n').encode()))
            self.assertTrue(login.online)
            login.proc.terminate.assert_not_called()
            unpack.assert_not_called()

    def test_retry_only_replaces_the_unconfirmed_client_and_uses_fresh_state(self):
        site_stop = Mock()
        with ExitStack() as stack, patch.object(app.napcat, 'unpack'), patch.object(app.napcat, 'configure') as cfg:
            stack.callback(site_stop)
            login = self.pending_login(stack)
            self.session.retry_login.set()
            fresh = self.session.poll_login(login, io.BytesIO())
            login.proc.terminate.assert_called_once()
            site_stop.assert_not_called()
            self.assertNotEqual(fresh.session_path, login.session_path)
            self.assertFalse(fresh.retryable or fresh.online)
            self.assertFalse(self.session.retry_login.is_set())
            self.assertEqual(cfg.call_args.args[1:], (self.work / 'client', app.site.WS))
            fresh.proc.terminate.assert_not_called()
        fresh.proc.terminate.assert_called_once()
        site_stop.assert_called_once()

    def test_failed_retry_preparation_keeps_waiting_on_the_original_client(self):
        with ExitStack() as stack, patch.object(app.napcat, 'unpack', side_effect=SystemExit('bad archive')):
            login = self.pending_login(stack)
            self.session.retry_login.set()
            self.assertIs(self.session.poll_login(login, io.BytesIO()), login)
            self.assertTrue(login.retryable)
            login.proc.terminate.assert_not_called()

    def test_website_ready_does_not_light_the_bot_badge(self):
        window = app.Window.__new__(app.Window)
        window.bot_badge, window.badge, window.detail, window.retry_button = Mock(), Mock(), Mock(), Mock()
        window.update, window.restart, window.binding = Mock(), Mock(), Mock()
        window.receipts = ['stale']
        window.bot_state('待手机确认')
        window.web_state('ready')
        self.assertEqual(window.bot_badge.configure.call_count, 1)
        self.assertEqual(window.bot_badge.configure.call_args.kwargs['text'], '机器人 · 待手机确认')
        self.assertEqual(window.badge.configure.call_args.kwargs['text'], '网站就绪')
        self.assertFalse(window.receipts)

    def test_web_restart_retries_do_not_relaunch_qq_or_treat_a_reply_as_exit(self):
        processes = {name: Mock() for name in ('redis', 'backend', 'frontend', 'astrbot')}
        for proc in processes.values():
            proc.poll.return_value = None
        login = Mock()
        services = app.site.Services(processes, Mock(side_effect=[SystemExit('private'), None]))
        processes['backend'].poll.side_effect = [1, None]
        self.session.restart.set()

        def tick():
            if login.poll_client.call_count == 2:
                self.session.restart.set()
            if login.poll_client.call_count == 3:
                self.session.stopping.set()

        login.poll_client.side_effect = tick
        with patch.object(app.site, 'build_server') as build:
            self.session.monitor(services, login, io.BytesIO(), self.work, on_spawn=Mock())
        build.assert_not_called()
        self.assertEqual(services.restart_web.call_count, 2)
        self.assertEqual(login.read_updates.call_count, 3)
        login.start_client.assert_not_called()
        for state in ('restarting', 'failed', 'restarting', 'ready'):
            self.assertEqual(self.session.events.get_nowait(), ('web', state))
        self.assertTrue(self.session.events.empty())

    def test_update_build_failure_leaves_site_available_and_allows_retry_without_login(self):
        processes = {name: Mock() for name in ('redis', 'backend', 'frontend', 'astrbot')}
        for proc in processes.values():
            proc.poll.return_value = None
        login, attach = Mock(), Mock()
        target = self.work / 'next.exe'
        services = app.site.Services(processes, lambda rebuild: rebuild(target))
        self.session.update.set()

        def tick(log):
            if login.read_updates.call_count == 2:
                self.session.update.set()
            elif login.read_updates.call_count == 3:
                self.session.stopping.set()

        login.read_updates.side_effect = tick
        with patch.object(app.site, 'build_server', side_effect=[SystemExit('private'), None]) as build:
            self.session.monitor(services, login, io.BytesIO(), self.work, on_spawn=attach)
        self.assertEqual(build.call_count, 2)
        build.assert_called_with(target, checkpoint=self.session.checkpoint, on_spawn=attach)
        login.start_client.assert_not_called()
        for state in ('building', 'unchanged', 'building', 'restarting', 'ready'):
            self.assertEqual(self.session.events.get_nowait(), ('web', state))
        self.assertTrue(self.session.events.empty())

    def test_checkin_never_grants_permission_to_send_a_private_message(self):
        group, bot, sender = self.session.ids
        gate = ClubGate(None, {'ws_reverse_token': 'test'}, [group], bot, connected=True,
                        switches=dict(checkin=True, invites=True, balance=True))
        self.assertTrue(gate.permit_command(int(group), int(sender), 1, '签到'))
        self.assertFalse(gate.permit_action('send_private_msg', int(sender), 'private'))
        self.assertTrue(gate.permit_action('send_group_msg', int(group), 'public'))

    def test_failed_private_receipts_only_report_fixed_categories_for_the_tester(self):
        group, bot, sender = self.session.ids
        gate = ClubGate(None, {'ws_reverse_token': 'test'}, [group], bot, tester=sender, connected=True,
                        switches=dict(checkin=True, invites=True, balance=True))
        error = {'status': 'failed', 'retcode': 1200, 'wording': 'private', 'echo': {'seq': 5}}
        method = 'NTEvent serviceAndMethod:NodeIKernelMsgService/sendMsg '
        for issue, extra in (
            ('lookup', {'message': '无法获取用户信息'}),
            ('send', {'message': 'EventChecker Failed: ' + method + 'private'}),
            ('timeout', {'message': 'Timeout: ' + method + 'private'}),
            ('1200', {'message': 'private'}),
            ('1400', {'retcode': 1400}),
            ('invalid_id', {'status': 'ok', 'retcode': 0, 'data': {'message_id': True}}),
            (None, {'retcode': 987654321, 'message': 'private'}),
            (None, {'status': 'ok', 'retcode': False, 'data': {'message_id': 1}}),
        ):
            with self.subTest(issue=issue), patch('sys.stdout', io.StringIO()) as output:
                gate.pending[5] = 'send_private_msg'
                result = gate.incoming(error | extra)
                self.assertEqual(result, {'status': 'failed', 'retcode': 1, 'data': None, 'echo': {'seq': 5}})
                self.assertIsNone(gate.incoming(error | extra))
                marker = gate.PRIVATE_FAILURES[issue] if issue else gate.RECEIPTS['send_private_msg', False]
                self.assertEqual(output.getvalue().splitlines(), [marker])
                self.assertEqual(app.MARKERS[marker.encode()], marker)
        with patch('sys.stdout', io.StringIO()) as output:
            gate.private_failed(None)
            gate.tester = None
            gate.private_failed(error)
            self.assertEqual(output.getvalue().splitlines(), [gate.PRIVATE_FAILURES['timeout']])

    def test_cancel_during_build_releases_temporary_workspace_without_login(self):
        def cancel(*args, checkpoint, **kwargs):
            self.session.stopping.set()
            checkpoint()

        with (patch.object(app.site, 'check_ports'), patch.object(app.site, 'check_database'),
              patch.object(app.site, 'redis_binary'), patch.object(app.site, 'build_server', side_effect=cancel),
              patch.object(app.napcat, 'client_job'), patch.object(app.napcat, 'unpack'),
              patch.object(app.site, 'managed_services') as services, patch.object(app.napcat, 'launch') as launch):
            self.session.run()
        self.assertTrue(self.session.stopping.is_set())
        services.assert_not_called()
        launch.assert_not_called()
        self.assertFalse(list(self.work.rglob('resident-*')))
        with app.FileLock(self.work / '.launcher.lock', timeout=0):
            pass

    def test_tester_and_duplicate_checks_still_apply_after_disconnect(self):
        group, bot, sender = self.session.ids
        gate = ClubGate(None, {'ws_reverse_token': 'test'}, [group], bot, tester=sender, connected=True,
                        switches=dict(checkin=True, invites=True, balance=True))
        with patch('sys.stdout', io.StringIO()) as output:
            self.assertFalse(gate.permit_command(int(group), int(sender) + 1, 1, '帮助'))
            self.assertFalse(gate.permit_command(int(group), int(sender), 2, '联调'))
            self.assertTrue(gate.permit_command(int(group), int(sender), 3, '绑定'))
            gate.disconnected()
            self.assertFalse(gate.permit_action('send_private_msg', int(sender), 'private'))
            self.assertFalse(gate.permit_command(int(group), int(sender), 3, '绑定'))
            self.assertTrue(gate.permit_command(int(group), int(sender), 4, '帮助'))
            gate.acknowledged('send_group_msg', True)
            gate.acknowledged('get_group_member_info', True)
        self.assertEqual(output.getvalue().splitlines(), [ClubGate.COMMAND, ClubGate.DISCONNECTED, ClubGate.COMMAND,
                                                         ClubGate.RECEIPTS['send_group_msg', True]])


if __name__ == '__main__':
    unittest.main()
