"""Disposable Docker Desktop integration. Only a fake site and fake OneBot, no published ports."""

import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGE = 'velora-qq-check:local'


def fake_site():
    import hmac
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Status(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            self.send_response(200 if self.path == '/health' else 400)
            self.end_headers()

        def do_POST(self):
            body = self.rfile.read(int(self.headers['Content-Length']))
            ts, nonce = (self.headers['X-Sub2-Bot-' + k] for k in ('Timestamp', 'Nonce'))
            signed = f'{ts}\n{nonce}\nPOST\n{self.path}\n'.encode() + body
            signature = hmac.digest(os.environ['QQ_CLUB_BOT_SECRET'].encode(), signed, 'sha256').hex()
            balance = self.path == '/api/v1/bot/balance'
            expected = (dict(group_id='2200001', provider_subject='3200001') if balance else
                        dict(group_id='2200001', provider_subject='1200001', bot_id='1200001'))
            ok = (self.client_address[0] == '127.0.0.1' and (balance or self.path == '/api/v1/bot/status')
                  and self.headers.get('X-Sub2-Bot-Signature') == signature
                  and self.headers.get('X-Sub2-Group-Id') == '2200001'
                  and self.headers.get('X-Sub2-Provider-Subject') == expected['provider_subject']
                  and json.loads(body) == expected)
            self.send_response(200 if ok else 403)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            if ok:
                data = {'balance': 12.3456} if balance else {'ready': True}
                self.wfile.write(json.dumps(dict(code=0, data=data)).encode())

    HTTPServer(('127.0.0.1', 8080), Status).serve_forever()


async def fake_client():
    import asyncio
    from websockets.asyncio.client import connect
    from smoke import BOT, send, receive
    from verify_club import slow_private_receipt

    assert not Path('/run/velora-qq/backend.sock').exists() and 'QQ_CLUB_BOT_SECRET' not in os.environ
    config = Path('/app/napcat/config') / f'onebot11_{BOT}.json'
    client, = json.loads(config.read_bytes())['network']['websocketClients']
    headers = {'Authorization': 'Bearer ' + client['token'], 'X-Self-ID': str(BOT), 'X-Client-Role': 'Universal'}
    assert client['url'] == 'ws://127.0.0.1:6199/ws'
    async with connect(client['url'], additional_headers=headers, proxy=None) as ws:
        await send(ws, '帮助')
        assert '签到' in await receive(ws, timeout=15)
        await slow_private_receipt(ws)
        Path('/tmp/replied').touch()
        await asyncio.sleep(180)


def verify(docker, root):
    import docker_setup

    project = 'qq-check-' + secrets.token_hex(8)
    site = project + '-site'
    cfg = root / 'cfg'
    docker_setup.create(cfg, '1200001', '2200001', '3200001')
    env = {k: v for k, v in os.environ.items() if k.upper() in (
        'PATH', 'SYSTEMROOT', 'APPDATA', 'LOCALAPPDATA', 'USERPROFILE', 'HOME', 'TEMP', 'TMP')}
    env.update(VELORA_QQ_DIR=str(cfg), QQ_SITE_CONTAINER=site, QQ_CLIENT_REPOSITORY='fixture', QQ_CLIENT_SHA256='0' * 64)
    overlay = root / 'fixture.json'
    # The only simulated client is our own locally built worker image, with the
    # real client contract/mounts. No external network in either test namespace.
    overlay.write_text(json.dumps({'networks': {'default': {'internal': True}}, 'services': {
        'astrbot': {'image': IMAGE},
        'onebot': {'image': IMAGE, 'restart': 'no', 'entrypoint': ['python', '-B', '/opt/velora-qq/verify.py', 'client'],
                   'volumes': [f'{HERE / "verify_docker.py"}:/opt/velora-qq/verify.py:ro',
                               f'{HERE / "verify_club.py"}:/opt/velora-qq/verify_club.py:ro',
                               f'{HERE / "smoke.py"}:/opt/velora-qq/smoke.py:ro']}}}), encoding='utf-8')
    blank = root / 'empty.env'
    blank.touch()
    compose = ['compose', '--env-file', str(blank), '-p', project, '-f', 'compose.yml', '-f', 'compose.client.yml',
               '-f', str(overlay)]

    def run(*args, require=True):
        return subprocess.run([docker, '--context', 'desktop-linux', *args], check=require, cwd=HERE, env=env,
                              capture_output=True, encoding='utf-8', errors='replace', timeout=150)

    def status(site_up, online):
        result = run(*compose, 'exec', '-T', 'astrbot', 'python', '-B', 'docker_worker.py', '--status', require=False)
        assert ('网站签名通道：' + ('正常' if site_up else '未就绪')) in result.stdout
        assert ('QQ OneBot：' + ('已连接' if online else '未连接')) in result.stdout
        assert result.returncode == (0 if site_up and online else 1)

    def health():
        run('exec', container, 'python', '-c', 'import urllib.request; '
            'assert urllib.request.urlopen("http://127.0.0.1:8080/health",timeout=3).status == 200')

    def create_site():
        return run('run', '--rm', '-d', '--pull=never', '--network=none', '--read-only', '--cap-drop=ALL',
                   '--memory=96m', '--pids-limit=16', '--name', site, '--env-file', str(cfg / 'site.env'),
                   '-v', f'{HERE / "verify_docker.py"}:/verify.py:ro', '--entrypoint', 'python', IMAGE,
                   '-B', '/verify.py', 'site').stdout.strip()

    # Validate the optional website overlay using placeholder settings only.
    env.update(POSTGRES_PASSWORD='fixture', DATABASE_PASSWORD='fixture', DATABASE_HOST='fixture', REDIS_HOST='fixture')
    for base in ('docker-compose.yml', 'docker-compose.local.yml', 'docker-compose.standalone.yml'):
        run('compose', '--env-file', str(blank), '-p', project + '-web', '-f', '../' + base, '-f',
            '../docker-compose.qq-site.yml', 'config', '--quiet')
    run(*compose[:-2], 'config', '--quiet')
    run(*compose, 'config', '--quiet')
    container = create_site()
    try:
        run(*compose, 'up', '--pull', 'never', '--no-build', '--wait', '--wait-timeout', '100', 'astrbot')
        health()
        status(True, False)
        run(*compose, 'exec', '-T', 'astrbot', 'python', '-B', '-c', '''
import aiohttp, asyncio
async def check():
    link = aiohttp.UnixConnector(path='/run/velora-qq/backend.sock')
    async with aiohttp.ClientSession(connector=link) as session:
        for method, path, expected in [('GET','/api/v1/bot/status',405), ('POST','/health',404),
                                       ('POST','/api/v1/bot/status?extra=1',404)]:
            async with session.request(method, 'http://127.0.0.1' + path) as response:
                assert response.status == expected
asyncio.run(check())
''')
        print('Private signature channel ready, QQ correctly shown as disconnected.', flush=True)
        run(*compose, 'up', '--pull', 'never', '--no-build', '-d', 'onebot')
        for _ in range(20):
            if run(*compose, 'exec', '-T', 'onebot', 'test', '-f', '/tmp/replied', require=False).returncode == 0:
                break
            time.sleep(0.5)
        else:
            raise AssertionError('Simulated help or delayed private receipt check failed')
        status(True, True)
        print('Group replies and @help worked while a simulated private receipt was delayed.', flush=True)
        run(*compose, 'stop', 'bridge')
        health()
        status(False, True)
        run(*compose, 'start', 'bridge')
        status(True, True)
        # Replace only the disposable fake website. The old namespace must
        # not be assumed to point to the new container with the same name.
        run(*compose, 'stop', 'bridge')
        run('stop', '-t', '2', container)
        container = create_site()
        run(*compose, 'up', '--pull', 'never', '--no-deps', '--force-recreate', '--wait', 'bridge')
        status(True, True)
        print('Relinked the bridge after replacing the mock site; QQ remained connected.', flush=True)
        run(*compose, 'stop', '-t', '2', 'onebot')
        status(True, False)
        run(*compose, 'stop', '-t', '3', 'astrbot', 'bridge')
        health()
        print('Website still healthy with all QQ services stopped.', flush=True)
    except subprocess.CalledProcessError as err:
        print(err.stderr[-1200:], flush=True)
        raise
    finally:
        try:
            # Only the unique test project above. No pre-existing containers or volumes.
            run(*compose, 'down', '--volumes', '--timeout', '3')
        finally:
            run('stop', '-t', '2', container, require=False)


if __name__ == '__main__':
    if sys.argv[1:] == ['site']:
        fake_site()
    elif sys.argv[1:] == ['client']:
        import asyncio
        asyncio.run(fake_client())
    else:
        with tempfile.TemporaryDirectory(prefix='qq-check-', dir=HERE.parents[1] / 'output/astrbot-local') as tmp:
            verify(sys.argv[1] if len(sys.argv) == 2 else 'docker', Path(tmp))
