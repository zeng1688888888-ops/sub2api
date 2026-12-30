"""No Docker daemon needed. The separate opt-in container test is verify_docker.py."""

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import check_deploy
import docker_setup
import docker_worker as worker
import start
from astrbot_plugin_velora.velora import BACKEND_SOCKET, ClubClient


class DeploymentCheckTest(unittest.TestCase):
    def setUp(self):
        self.fields = ['running', 'healthy', 'site_default', 'private.registry/site:0.2.35', 'old-site',
                       'sub2api', '/srv/private/docker-compose.yml,/srv/private/docker-compose.override.yml',
                       '', '0.0.0.0;', 'END']
        self.output = self.enterContext(patch('sys.stdout', io.StringIO()))
        self.run = self.enterContext(patch.object(check_deploy.subprocess, 'run'))

    def prepare(self, version='2.24.0'):
        self.run.side_effect = [check_deploy.subprocess.CompletedProcess([], 0, stdout=x)
                                for x in (version, 'linux/x86_64 4 4294967296', '\n'.join(self.fields))]

    def test_no_config_credentials_or_paths_in_report(self):
        self.fields[6] = r'/srv/private/docker-compose.yml,D:\private\docker-compose.override.yml'
        self.prepare('v5.6.0')
        check_deploy.check()
        report = self.output.getvalue()
        self.assertIn('docker-compose.yml → docker-compose.override.yml', report)
        self.assertIn('0.2.35', report)
        self.assertIn('防火墙', report)
        self.assertNotIn('private', report)
        self.assertEqual([call.args[0][1:3] for call in self.run.call_args_list],
                         [['compose', 'version'], ['info', '--format'], ['container', 'inspect']])
        self.assertNotIn('.Env', check_deploy.SITE)

    def test_unsupported_or_unhealthy_site_stops_before_any_changes(self):
        with self.assertRaises(SystemExit):
            check_deploy.check('--help')
        self.run.assert_not_called()
        self.prepare('2.23.9')
        with self.assertRaisesRegex(SystemExit, '2.24.0'):
            check_deploy.check()
        for index, value in ((0, 'exited'), (1, 'unhealthy'), (2, 'host'), (4, 'velora-qq'),
                             (5, 'other'), (6, ''), (7, 'mounted')):
            saved = self.fields[index]
            self.fields[index] = value
            self.prepare()
            with self.subTest(index=index), self.assertRaises(SystemExit):
                check_deploy.check()
            self.fields[index] = saved


class DockerWorkerTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = {'QQ_CLUB_BOT_ID': '1200001', 'QQ_CLUB_GROUP_ID': '2200001', 'QQ_CLUB_TESTER_ID': '3200001',
                    'QQ_CLUB_BOT_SECRET': 'a' * 43}
        self.token = 'b' * 43

    def test_default_accounts_are_shared_by_the_site_worker_and_client(self):
        cfg = self.root / 'new'
        with patch('builtins.input', side_effect=['', '', '3200001']):
            docker_setup.create(cfg, *docker_setup.prompt_accounts())
        settings = dict(row.split('=', 1) for f in ('site.env', 'scope.env') for row in (cfg / f).read_text().splitlines())
        self.assertEqual(worker.configure(settings, (cfg / 'onebot.token').read_text()), ('3916619461', '334378441'))
        self.assertTrue((cfg / 'client/onebot11_3916619461.json').is_file())
        self.assertEqual(settings['QQ_CLUB_TESTER_ID'], '3200001')
        self.assertEqual(settings['QQ_CLUB_ALLOW_GROUP'], 'false')

    def test_defaults_require_a_distinct_tester_and_allow_overrides(self):
        for tester in ('', '3916619461'):
            with patch('builtins.input', side_effect=['', '', tester]), self.assertRaises(SystemExit):
                docker_setup.create(self.root / 'new', *docker_setup.prompt_accounts())
            self.assertFalse((self.root / 'new').exists())
        with patch('builtins.input', side_effect=[' 1200001 ', '2200001', '3200001']):
            self.assertEqual(docker_setup.prompt_accounts(), ('1200001', '2200001', '3200001'))

    def test_provision_once_no_business_key_in_client_or_bundled_plugins(self):
        cfg = self.root / 'new'
        docker_setup.create(cfg, '1200001', '2200001', '3200001')
        self.assertEqual(set(p.name for p in (cfg / 'client').iterdir()),
                         {'onebot11_1200001.json', 'webui.json', 'napcat.json', 'plugins.json'})
        bot = (cfg / 'client/onebot11_1200001.json').read_text()
        settings = dict(row.split('=', 1) for f in ('site.env', 'scope.env') for row in (cfg / f).read_text().splitlines())
        token = (cfg / 'onebot.token').read_text()
        self.assertEqual(worker.configure(settings, token), ('1200001', '2200001'))
        self.assertNotIn(settings['QQ_CLUB_BOT_SECRET'], bot)
        self.assertEqual(settings['QQ_CLUB_TESTER_ID'], '3200001')
        client, = json.loads(bot)['network']['websocketClients']
        self.assertEqual(client['url'], 'ws://127.0.0.1:6199/ws')
        self.assertEqual(client['token'], token)
        self.assertTrue(json.loads((cfg / 'client/webui.json').read_text())['disableWebUI'])
        with self.assertRaises(FileExistsError):
            docker_setup.create(cfg, '1200001', '2200001', '4200001')
        self.assertEqual((cfg / 'onebot.token').read_text(), token)

    def test_bad_settings_never_start_all_group_or_offline(self):
        for change in ({'QQ_CLUB_TESTER_ID': ''}, {'QQ_CLUB_TESTER_ID': '1200001'}, {'QQ_CLUB_BOT_ID': ''},
                       {'QQ_CLUB_BOT_SECRET': ''}, {'QQ_CLUB_BOT_SECRET': self.token}, {'QQ_CLUB_GROUP_ID': ''},
                       {'QQ_CLUB_ALLOW_GROUP': 'true'}, {'QQ_CLUB_ALLOW_GROUP': '1'}, {'QQ_CLUB_BACKEND_PORT': '8080'},
                       {'QQ_CLUB_LOCAL_WEB_PORT': '9000'}, {'VELORA_PROBE_BOT': '1200001'}):
            with self.subTest(fields=tuple(change)), self.assertRaises(SystemExit):
                worker.configure(self.env | change, self.token)
        group = self.env | {'QQ_CLUB_TESTER_ID': '', 'QQ_CLUB_ALLOW_GROUP': 'true'}
        worker.configure(group, self.token)
        self.assertNotIn('QQ_CLUB_TESTER_ID', group)

    def test_only_fixed_local_socket_no_fallback(self):
        worker.configure(self.env, self.token)
        self.assertEqual(ClubClient(self.env).socket, BACKEND_SOCKET)
        for bad in ({'QQ_CLUB_BACKEND_SOCKET': '/other'}, {'QQ_CLUB_BACKEND_PORT': '8080'}, {'QQ_CLUB_BOT_SECRET': ''}):
            with self.assertRaises(ValueError):
                ClubClient(self.env | bad)
        with patch.dict(os.environ, {'QQ_CLUB_BACKEND_SOCKET': BACKEND_SOCKET}, clear=True):
            self.assertTrue(start.backend_configured())

    def test_status_distinguishes_site_listener_and_online(self):
        key = self.root / 'token'
        key.write_text(self.token)
        with (patch.dict(os.environ, self.env, clear=True), patch.object(worker, 'TOKEN', key),
              patch.object(worker, 'ONLINE', self.root / 'online'), patch.object(worker, 'listener_ready', return_value=True),
              patch.object(worker, 'site_ready', return_value=True) as ready, patch.object(start, 'run_cli') as cli,
              patch('builtins.print')):
            self.assertEqual(worker.main(['--status']), 1)
            worker.ONLINE.touch()
            self.assertEqual(worker.main(['--status']), 0)
            ready.return_value = False
            self.assertEqual(worker.main(['--status']), 1)
            with self.assertRaisesRegex(SystemExit, '签名通道'):
                worker.main([])
            cli.assert_not_called()

    def test_seeding_is_only_for_a_fresh_business_profile(self):
        start.prepare(self.root, ['2200001'], 6199, initial_token=self.token)
        config = json.loads((self.root / 'data/cmd_config.json').read_text())
        self.assertEqual(config['platform'][0]['ws_reverse_token'], self.token)
        with self.assertRaises(SystemExit):
            start.prepare(self.root, ['2200001'], 6199, initial_token='x' * 43)
        self.assertEqual((self.root / 'onebot.token').read_text(), self.token)


if __name__ == '__main__':
    unittest.main()
