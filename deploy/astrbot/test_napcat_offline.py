"""Safety checks for the local, account-free diagnostic. No real packages or daemon."""

import hashlib
import io
import json
import tarfile
import unittest
import zipfile
from unittest.mock import Mock, patch

import napcat_offline as offline

PIN = 'sha256:' + 'a' * 64
NODE = 'sha256:' + 'b' * 64


class OfflineTests(unittest.TestCase):
    def test_mismatch_before_build(self):
        target = io.BytesIO()
        with self.assertRaises(SystemExit):
            offline.build_context(target, io.BytesIO(b'wrong'), io.BytesIO(), PIN)
        self.assertEqual(target.getvalue(), b'')
        for name in ('', 'abc/', '../a', '/abs', 'test/../other', 'dir\\file'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                offline.add(None, name, b'')

    def test_only_selected_runtime_and_new_controls_enter_build(self):
        output, shell, package = io.BytesIO(), io.BytesIO(), io.BytesIO()
        with zipfile.ZipFile(shell, 'w') as z:
            for name in (*offline.SCRIPTS, 'node_modules/ipaddr.js/', 'node_modules/ipaddr.js/index.js',
                         'plugins/builtin/index.mjs', 'config/onebot11_123456.json', 'native/example.node',
                         'static/page.js', 'startup.bat', 'node_modules/other/app.exe'):
                z.writestr(name, b'sample')
        with tarfile.open(fileobj=package, mode='w:xz') as archive:
            for name in (*offline.QQ_FILES, 'chrome-sandbox', 'resources/app/unexpected.js'):
                entry = tarfile.TarInfo('./opt/QQ/' + name)
                entry.mode = 0o4755
                archive.addfile(entry)
        deb = io.BytesIO(b'!<arch>\n' + b'data.tar.xz/'.ljust(60) + package.getvalue())
        shell.seek(0)
        with (patch.object(offline, 'SHELL', hashlib.sha256(shell.getvalue()).hexdigest()),
              patch.object(offline, 'QQ', hashlib.sha256(deb.getvalue()).hexdigest())):
            offline.build_context(output, shell, deb, PIN)
        with tarfile.open(fileobj=output) as archive:
            names = set(archive.getnames())
            self.assertEqual(names, {'Dockerfile', 'runtime/napcat/package.json', 'runtime/napcat/node_modules/ipaddr.js/index.js',
                                     *('runtime/napcat/' + n for n in offline.SCRIPTS),
                                     *('runtime/qq/' + n for n in offline.QQ_FILES),
                                     *('runtime/state/config/' + n for n in offline.NAPCAT_CONTROLS)})
            self.assertEqual([m.name for m in archive if m.mode & 0o7111], ['runtime/qq/qq'])
            dockerfile = archive.extractfile('Dockerfile').read()
            self.assertNotIn(b'\nRUN ', dockerfile)
            self.assertIn(b'NAPCAT_DISABLE_BYPASS=1', dockerfile)
            self.assertIn(b'ENTRYPOINT ["/usr/bin/false"]', dockerfile)
            self.assertTrue(json.load(archive.extractfile('runtime/state/config/webui.json'))['disableWebUI'])

    def test_no_network_mount_or_privileged_runtime(self):
        for check_version in (True, False):
            args = offline.runtime_args(PIN, check_version=check_version)
            for required in ('--rm', '--pull=never', '--network=none', '--read-only', '--log-driver=none',
                             '--user=1000:1000', '--cap-drop=ALL', '--security-opt=no-new-privileges:true'):
                self.assertIn(required, args)
            self.assertFalse(any(s.split('=')[0] in ('--mount', '-v', '--volume', '--privileged', '--publish',
                                                    '--cap-add', '--no-sandbox', '--device') for s in args))
            self.assertEqual('/opt/check/napcat/napcat.mjs' in args, not check_version)
        with self.assertRaises(ValueError):
            offline.runtime_args('latest')

    def test_disallow_wrong_base_volumes_and_triggers(self):
        pipe = Mock(node_image=NODE)
        for layers, volumes, triggers in ((['other', 'deps'], None, None), (['base', 'deps'], {'/data': {}}, None),
                                          (['base', 'deps'], None, ['RUN unexpected'])):
            pipe.read.return_value = '\n'.join(map(json.dumps, ([NODE, ['base'], None, None], [PIN, layers, volumes, triggers]))).encode()
            with self.assertRaises(SystemExit):
                offline.check_base(pipe, PIN)

    def test_untrusted_output_is_not_printed_or_treated_as_success(self):
        self.assertEqual(offline.require_runtime(0, b'runtime:22.1.2\n'), '22.1.2')
        with self.assertRaisesRegex(SystemExit, '沙箱.*133') as failure:
            offline.require_runtime(133, b'[FATAL:zygote_host_impl_linux.cc:132] No usable sandbox! secret-test-data')
        self.assertNotIn('secret-test-data', str(failure.exception))
        for status, data in ((0, b'not a version'), (133, b'runtime:22.1.2'), (0, b'runtime:22.1.2 extra')):
            with self.assertRaises(SystemExit):
                offline.require_runtime(status, data)
        message = ('secret-test-data NapCat Shell App Loading... NapCat.Core Version: '
                   'WebUI is disabled by configuration. Bypass已通过环境变量禁用').encode()
        with patch('sys.stdout', io.StringIO()) as out:
            offline.diagnose(124, message)
            for code, text in ((0, message), (124, b''), (124, message + b'napcat-plugin-builtin')):
                with self.assertRaises(SystemExit):
                    offline.diagnose(code, text)
            self.assertNotIn('secret-test-data', out.getvalue())


if __name__ == '__main__':
    unittest.main()
