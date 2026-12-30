import hashlib
import io
import json
import os
import queue
import tempfile
import unittest
import zipfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

import windows_napcat as node
from astrbot_plugin_velora import probe
from astrbot_plugin_velora.onebot import OneBotGate


class NodeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.tmp / 'runtime'

    def test_archive_must_be_pinned_before_any_extraction(self):
        path = self.tmp / 'archive.zip'
        self.enterContext(patch.object(node, 'ARCHIVE', path))
        with self.assertRaisesRegex(SystemExit, '没有独立'):
            node.unpack(self.root)
        with zipfile.ZipFile(path, 'w') as bundle:
            for name in ('index.js', 'napcat/config/napcat.json', 'napcat/node_modules/js/main.js',
                         'napcat/node_modules/../../outside.js', 'napcat/node_modules/pkg/addon.node',
                         'napcat/plugins/test.js', 'napcat/NapCatWinBootHook.dll', 'napcat/native/packet/node.dll',
                         'napcat/launcher.bat', 'napcat.bat', 'napcat/static/index.js', 'login.dat'):
                bundle.writestr(name, 'not executable')
        with self.assertRaisesRegex(SystemExit, '校验不符'):
            node.unpack(self.root)
        self.assertFalse(self.root.exists())
        with patch.object(node, 'DIGEST', hashlib.sha256(path.read_bytes()).hexdigest()):
            node.unpack(self.root)
            with self.assertRaises(FileExistsError):
                node.unpack(self.root)
        self.assertEqual({f.relative_to(self.root).as_posix() for f in self.root.rglob('*') if f.is_file()},
                         {'index.js', 'napcat/node_modules/js/main.js'})

    @unittest.skipUnless(os.name == 'nt', 'Windows job objects')
    def test_process_tree_should_exit_with_launcher(self):
        import win32job

        with ExitStack() as stack:
            job = node.client_job(stack)
            info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
            self.assertTrue(info['BasicLimitInformation']['LimitFlags'] & win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)

    def test_transfer_only_current_export(self):
        source = probe.export_client(self.tmp, 1200001, 45678, 's' * 43)
        with self.assertRaises(SystemExit):
            node.configure(self.root, source, 45679)
        old = source.parent / 'extra.json'
        old.touch()
        with self.assertRaises(SystemExit):
            node.configure(self.root, source, 45678)
        old.unlink()
        self.assertFalse(self.root.exists())
        node.configure(self.root, source, 45678)
        target = self.root / 'state/config'
        self.assertEqual({x.name for x in target.iterdir()}, {*probe.NAPCAT_CONTROLS, source.name})
        self.assertTrue(json.loads((target / 'webui.json').read_bytes())['disableWebUI'])
        self.assertEqual(json.loads((target / source.name).read_bytes()), probe.client_config(45678, 's' * 43))

    def test_environment_does_not_reuse_accounts_or_forward_options(self):
        with patch.dict(os.environ, {'SystemRoot': 'test', 'NODE_OPTIONS': 'old', 'NAPCAT_QUICK_ACCOUNT': '12345',
                                      'NAPCAT_QUICK_PASSWORD': 'sensitive', 'QQ_CLUB_BOT_SECRET': 'test',
                                      'NAPCAT_PRELOAD_NODE_ADDON_PATH': 'old', 'NAPCAT_DISABLE_BYPASS': '0',
                                      'APPDATA': 'old', 'USERPROFILE': 'old', 'PATH': 'old'}, clear=True):
            env = node.environment(self.root)
        for key in ('NODE_OPTIONS', 'NAPCAT_QUICK_ACCOUNT', 'NAPCAT_QUICK_PASSWORD', 'QQ_CLUB_BOT_SECRET',
                    'NAPCAT_PRELOAD_NODE_ADDON_PATH'):
            self.assertNotIn(key, env)
        self.assertEqual(env['NAPCAT_DISABLE_BYPASS'], '1')
        self.assertEqual(env['NAPCAT_DISABLE_MULTI_PROCESS'], '1')
        self.assertNotIn('old', env.values())
        self.assertEqual(Path(env['NAPCAT_QQ_DATA_DIR']), self.root / 'profile/QQ')
        self.assertEqual(Path(env['NAPCAT_WORKDIR']), self.root / 'state')

    def test_no_raw_login_output_and_no_qr_before_verified_startup(self):
        events = queue.SimpleQueue()
        node.read_status(io.BytesIO('二维码解码URL: private\n\n二维码已保存到 secret\n'.encode()), events)
        self.assertEqual(events.get_nowait(), 'qr')
        self.assertTrue(events.empty())
        ui = node.NodeProbe.__new__(node.NodeProbe)
        for missing in ui.REQUIRED:
            ui.seen = ui.REQUIRED - {missing}
            with self.assertRaisesRegex(SystemExit, '安全配置'):
                ui.display_qr()

    def test_login_status_is_redacted_and_expiry_is_not_a_generic_failure(self):
        events = queue.SimpleQueue()
        values = [
            ('[Core] [Login] 二维码已被扫描，等待确认...', 'scanned'),
            ('[Core] [Login] Login Error,ErrType:  1  ErrCode: 3', 'expired'),
            ('[Core] [Login] Login Error,ErrType: 1 ErrCode: 31', ('qr_error', 1, 31)),
            ('[Core] [Login] Login Error,ErrType: 1 ErrCode: 3\x1b[0m', 'expired'),
            ('[Core] [Login] Login Error,ErrType: 4 ErrCode: 123456', 'qr_error'),
            ('[Core] [Login] Login Error , ErrInfo: [{"errCode":-8,"uin":123456}]', ('login_failed', None, -8)),
            ('[Core] [Login] Login Error , ErrInfo: [{"errCode":"123456"}]', 'login_failed'),
            ('[Core] [Login] Login Error , ErrInfo: [{"errCode":true}]', 'login_failed'),
            ('[Core] [Login] Login Error , ErrInfo: [1234,"unknown"]', 'login_failed'),
            ('[Core] [Login] Login Error , ErrInfo: {"secret":"incomplete', 'login_failed'),
            ('[Core] [Login] Login Error , ErrInfo: [{"url":"secret","body":"启动失败"}]', 'login_failed'),
            ('当前账号(1234567)已登录,无法重复登录', 'duplicate_login'),
            ('[Core] [Login] 登录服务已断开，将允许重新获取二维码', 'disconnected'),
            ('[Core] [Login] 登录服务重连完成，正在获取二维码', 'reconnected'),
            ('[ServerTime] 自动对时已禁用', 'core_ready'),
            ('[OneBot] [WebSocket Client] 反向WebSocket (secret) 连接错误', 'ws_error'),
        ]
        node.read_status(io.BytesIO('\n'.join(x[0] for x in values).encode()), events)
        self.assertEqual([events.get_nowait() for _ in values], [x[1] for x in values])
        self.assertTrue(events.empty())

    def waiting_probe(self):
        ui = node.NodeProbe.__new__(node.NodeProbe)
        ui.window, ui.proc, ui.show, ui.display_qr = Mock(), Mock(), Mock(), Mock()
        ui.group, ui.bot, ui.sender = '2200001', '1200001', '3200001'
        ui.events, ui.seen = queue.SimpleQueue(), {'qr'}
        ui.connected = ui.closed = False
        ui.session_path = self.tmp / 'new-profile'
        ui.config_dir = self.root / 'state/config'
        ui.config_dir.mkdir(parents=True)
        (ui.config_dir / f'onebot11_{ui.bot}.json').touch()
        ui.stage = 'qr'
        ui.proc.poll.return_value = None
        return ui

    def test_show_scan_and_login_before_astrbot_without_leaking_login_info(self):
        ui = self.waiting_probe()
        with patch('sys.stdout', io.StringIO()) as output:
            ui.events.put('scanned')
            ui.tick()
            ui.show.assert_called_with(node.LOGIN_MESSAGE['scanned'])
            ui.session_path.mkdir()
            ui.tick()
            ui.show.assert_called_with(node.LOGIN_MESSAGE['session'])
            self.assertFalse(ui.connected)
            ui.events.put('core_ready')
            ui.tick()
            ui.show.assert_called_with(node.LOGIN_MESSAGE['core_ready'])
            self.assertFalse(ui.connected)
            self.assertEqual(output.getvalue().splitlines(),
                             [node.LOGIN_MESSAGE[x] for x in ('scanned', 'session', 'core_ready')])

    def test_other_profile_created_after_login_stops_without_disclosing_account(self):
        ui = self.waiting_probe()
        with patch('sys.stdout', io.StringIO()) as output:
            ui.events.put('core_ready')
            ui.tick()
            wrong = ui.config_dir / 'onebot11_4200001.json'
            wrong.write_bytes(b'not a profile to read or change')
            with self.assertRaisesRegex(node.BotAccountMismatch, '扫码账号与配置的机器人 QQ 不一致') as failure:
                ui.tick()
        self.assertNotIn('4200001', str(failure.exception) + output.getvalue())
        self.assertEqual(wrong.read_bytes(), b'not a profile to read or change')
        self.assertFalse(ui.connected)

    def test_expected_profile_and_unrelated_files_do_not_block_connection(self):
        ui = self.waiting_probe()
        for name in ('napcat_1200001.json', 'onebot11_default.json', 'onebot11_4200001.json.bak'):
            (ui.config_dir / name).touch()
        ui.session_path.mkdir()
        with patch('sys.stdout', io.StringIO()):
            ui.tick()
            ui.notify(OneBotGate.CONNECTED)
            ui.tick()
        self.assertTrue(ui.connected)

    def test_disconnect_after_scan_does_not_offer_another_qr_and_late_confirmation_wins(self):
        ui = self.waiting_probe()
        for marker in ('scanned', 'disconnected', 'reconnected', ('qr_error', 1, 31), 'qr', 'expired',
                       ('qr_error', 1, 5), 'login_failed'):
            ui.events.put(marker)
        with patch('sys.stdout', io.StringIO()) as output:
            ui.tick()
            ui.display_qr.assert_not_called()
            self.assertIn('ErrType=1，ErrCode=31', output.getvalue())
            self.assertEqual(ui.stage, ('qr_error', 1, 31))
            self.assertIn(node.LOGIN_MESSAGE['scan_interrupted'], output.getvalue())
            ui.session_path.mkdir()
            ui.tick()
            ui.show.assert_called_with(node.LOGIN_MESSAGE['session'])
            self.assertFalse(ui.connected)

    def test_window_controls_and_astrbot_connection_are_distinct(self):
        ui = self.waiting_probe()
        ui.seen.clear()
        ui.stage = None
        ui.events.put('unexpected')
        with self.assertRaisesRegex(SystemExit, '环境异常'):
            ui.tick()
        ui.events.put('qr')
        ui.tick()
        self.assertFalse(ui.connected)
        ui.notify(OneBotGate.CONNECTED)
        ui.events.put('qr')
        ui.tick()
        ui.display_qr.assert_called_once()
        self.assertTrue(ui.connected)
        ui.cancel()
        with self.assertRaisesRegex(SystemExit, '已关闭'):
            ui.tick()


if __name__ == '__main__':
    unittest.main()
