"""Independent QQ worker: simulated processes only, no accounts or site credentials."""

import asyncio
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import windows_bot as app
from windows_resident import Window
from astrbot_plugin_velora.club_gate import ClubGate
from astrbot_plugin_velora.velora import ClubClient, ClubError


class IndependentBotTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(app.site, 'WORK', self.work))
        self.enterContext(patch.object(app.site.os, 'getlogin', return_value='worker-test'))
        self.enterContext(patch.dict(os.environ, {'QQ_CLUB_BOT_SECRET': 'k' * 43, 'REDIS_PASSWORD': 'ignored',
                                                 'DATABASE_URL': 'ignored', 'JWT_SECRET': 'ignored',
                                                 'QQ_CLUB_LOCAL_WEB_PORT': '3000', 'QQ_CLUB_BACKEND_PORT': '3000'}))
        self.cfg = {'group': '2200001', 'bot': '1200001', 'test_sender': '3200001'}
        self.path = self.work / 'qq.bot.json'
        self.path.write_text(json.dumps(self.cfg))
        for name in ('build_server', 'check_database', 'redis_binary', 'managed_services', 'public_ready'):
            self.enterContext(patch.object(app.site, name, side_effect=AssertionError(name)))

    def test_separate_config_and_no_implicit_group_access(self):
        self.assertFalse(app.BotOnly.manages_site)
        self.assertEqual(app.BotOnly.read_config(), self.cfg)
        ids = {'group': self.cfg['group'], 'bot': self.cfg['bot']}
        for cfg in (ids, ids | {'allow_group': 1}, ids | {'allow_group': 'true'},
                    self.cfg | {'allow_group': True}, self.cfg | {'backend': 'not allowed'}):
            with self.assertRaises(SystemExit):
                app.BotOnly(cfg)
        self.assertIsNone(app.BotOnly(ids | {'allow_group': True}).ids[2])
        self.path.rename(self.work / 'qq.local.json')
        with self.assertRaises(SystemExit):
            app.BotOnly.read_config()

    def test_missing_secret_or_transport_stops_before_login(self):
        with (patch.object(ClubClient, 'ready', side_effect=TimeoutError('private')) as ready,
              patch.object(app.site, 'check_ports'),
              patch.object(app.napcat, 'unpack') as unpack, patch.object(app.site, 'launch_astrbot') as launch):
            with patch.dict(os.environ, {'QQ_CLUB_BOT_SECRET': ''}), self.assertRaisesRegex(SystemExit, '密钥'):
                app.BotOnly(self.cfg).serve()
            with self.assertRaisesRegex(SystemExit, '专用通道'):
                app.BotOnly(self.cfg).serve()
        ready.assert_awaited_once_with(self.cfg['bot'], self.cfg['group'])
        unpack.assert_not_called()
        launch.assert_not_called()

    def test_window_has_no_website_buttons(self):
        tk = Mock()
        tk.Button.side_effect = [Mock(), Mock()]
        with patch.dict(sys.modules, {'tkinter': tk}):
            window = Window(Mock(), self.cfg, app.BotOnly)
        self.assertEqual(window.site_buttons, ())
        self.assertEqual([c.kwargs['text'] for c in tk.Button.call_args_list], ['重新获取登录码', '启动并扫码'])
        window.retry_button.pack.assert_not_called()

    def test_only_owns_bot_process_and_never_inherits_site_settings(self):
        session, worker = app.BotOnly(self.cfg), Mock()
        worker.poll.return_value = None

        def spawn(cmd, *, env, stdout, **kwargs):
            self.assertIn(app.site.HERE / 'start.py', cmd)
            self.assertIn('independent', cmd[-1].parts)
            self.assertEqual(env['QQ_CLUB_BACKEND_PORT'], str(app.BRIDGE_PORT))
            self.assertEqual(env['QQ_CLUB_TESTER_ID'], self.cfg['test_sender'])
            self.assertTrue(env['QQ_CLUB_BOT_SECRET'] == 'k' * 43)
            self.assertFalse({'REDIS_PASSWORD', 'DATABASE_URL', 'JWT_SECRET', 'QQ_CLUB_LOCAL_WEB_PORT'} & env.keys())
            self.assertNotIn('k' * 43, str(cmd))
            stdout.write(ClubGate.READY.encode() + b'\n')
            stdout.flush()
            return worker

        with (app.FileLock(self.work / '.launcher.lock', timeout=0),
              patch.object(ClubClient, 'ready', return_value=True),
              patch.object(app.site, 'check_ports') as ports, patch.object(app.site, 'listening', return_value=True),
              patch.object(app.napcat, 'unpack'), patch.object(app.napcat, 'client_job'),
              patch.object(app.napcat, 'attach_job') as attach,
              patch.object(app.site.subprocess, 'Popen', side_effect=spawn) as popen,
              patch.object(app.BotLogin, 'start_client', side_effect=lambda *_: session.stopping.set()) as start):
            session.serve()
        ports.assert_called_once_with((app.ONEBOT_PORT,))
        self.assertEqual(popen.call_count, 1)
        start.assert_called_once()
        self.assertIs(attach.call_args.args[1], worker)
        worker.terminate.assert_called_once()
        self.assertFalse(list(self.work.rglob('runtime')))
        self.assertFalse(hasattr(session, 'restart'))
        self.assertFalse(hasattr(session, 'update'))


class BotBudgetTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.dict(os.environ, QQ_CLUB_BOT_SECRET='t' * 43, QQ_CLUB_BACKEND_PORT='18199'):
            self.client = ClubClient()
        self.args = ('checkin', '3200001', '2200001')

    async def test_no_backlog_when_two_commands_are_busy(self):
        release = asyncio.Event()

        async def block(*args):
            await release.wait()
            return {}

        self.client._post = AsyncMock(side_effect=block)
        tasks = [asyncio.create_task(self.client.query(*self.args)) for _ in range(2)]
        await asyncio.sleep(0)
        with self.assertRaisesRegex(ClubError, 'QQ_BUSY'):
            await self.client.query('balance', '3200001', '2200001')
        release.set()
        await asyncio.gather(*tasks)
        self.assertEqual(self.client._post.await_count, 2)
        self.assertEqual(self.client.in_flight, 0)

    async def test_timeout_does_not_retry_or_credit_offline(self):
        self.client._post = AsyncMock(side_effect=[TimeoutError(), {'bound': True}])
        with self.assertRaises(TimeoutError):
            await self.client.query(*self.args)
        with self.assertRaisesRegex(ClubError, 'QQ_BUSY'):
            await self.client.query(*self.args)
        self.assertEqual(self.client._post.await_count, 1)
        self.assertEqual(self.client.in_flight, 0)
        self.client.pause_until = 0
        self.assertTrue((await self.client.query('status', '3200001', '2200001'))['bound'])


if __name__ == '__main__':
    unittest.main()
