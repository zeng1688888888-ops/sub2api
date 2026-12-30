"""Linux worker. No website lifecycle, external HTTP targets or offline rewards."""

import asyncio
import os
import re
import secrets
import socket
import sys
import tempfile
from pathlib import Path

import start
from astrbot_plugin_velora.velora import BACKEND_SOCKET, ClubClient
from local_guards import QQ_NUMBER

PORT = 6199
TOKEN = Path('/run/secrets/onebot_token')
GATE = Path('/tmp/velora-gate.ready')
ONLINE = Path('/tmp/velora-onebot.online')


def configure(env, token):
    bot, group = (env.get(k, '') for k in ('QQ_CLUB_BOT_ID', 'QQ_CLUB_GROUP_ID'))
    tester = env.get('QQ_CLUB_TESTER_ID', '')
    allow = env.get('QQ_CLUB_ALLOW_GROUP', 'false')
    if not QQ_NUMBER.fullmatch(bot) or not QQ_NUMBER.fullmatch(group):
        raise SystemExit('请检查机器人号和群号。')
    if allow == 'false' and QQ_NUMBER.fullmatch(tester) and tester != bot:
        pass
    elif allow == 'true' and not tester:
        env.pop('QQ_CLUB_TESTER_ID', None)
    else:
        raise SystemExit('必须指定不同于机器人的测试人，或明确单独开放群指令。')
    secret = env.get('QQ_CLUB_BOT_SECRET', '')
    if (not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', token) or not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', secret)
            or secrets.compare_digest(secret, token)):
        raise SystemExit('需要两个不同的有效密钥。')
    if any(env.get(k) for k in ('QQ_CLUB_BACKEND_PORT', 'QQ_CLUB_LOCAL_WEB_PORT', 'VELORA_PROBE_BOT',
                                'VELORA_PROBE_SENDER', 'ASTRBOT_RELOAD')):
        raise SystemExit('不允许混用本地联调或探针配置。')
    env['QQ_CLUB_BACKEND_SOCKET'] = BACKEND_SOCKET
    env['VELORA_DOCKER'] = '1'
    return bot, group


def listener_ready():
    if not GATE.is_file():
        return False
    try:
        with socket.create_connection(('127.0.0.1', PORT), timeout=1):
            return True
    except OSError:
        return False


def site_ready(bot, group):
    try:
        return asyncio.run(ClubClient().ready(bot, group))
    except Exception:
        return False  # Never print upstream responses, headers, or raw exceptions.


def main(argv):
    if argv == ['--listener']:
        return 0 if listener_ready() else 1
    if argv not in ([], ['--status']):
        raise SystemExit('Usage: docker_worker.py [--status | --listener]')
    os.umask(0o077)
    try:
        token = TOKEN.read_text(encoding='ascii').strip()
    except (OSError, UnicodeError):
        raise SystemExit('无法读取 OneBot 专用令牌。') from None
    bot, group = configure(os.environ, token)
    ready = site_ready(bot, group)
    if argv:
        listening = listener_ready()
        online = listening and ONLINE.is_file()
        print('网站签名通道：' + ('正常' if ready else '未就绪'))
        print('AstrBot 接收端：' + ('就绪' if listening else '未就绪'))
        print('QQ OneBot：' + ('已连接' if online else '未连接，暂时不能接收群指令'))
        return 0 if ready and online else 1
    if not ready:
        raise SystemExit('网站签名通道未就绪，请检查专用代理、站点版本、身份和密钥。未启动接收端。')
    GATE.unlink(missing_ok=True)
    ONLINE.unlink(missing_ok=True)
    if f"astrbot=={start.version('astrbot')}" != (start.HERE / 'requirements.txt').read_text().strip():
        raise SystemExit('AstrBot 版本不匹配。')
    with tempfile.TemporaryDirectory(prefix='velora-', dir='/tmp') as path:
        root = Path(path)
        start.prepare(root, [group], PORT, initial_token=token)
        print('签名验证通过，正在启动接收端。请用 --status 单独核对 QQ 连接。', flush=True)
        # Do not ship framework logs, private commands or client data to Docker logging.
        with open(os.devnull, 'w') as sink:
            os.dup2(sink.fileno(), 1)
            os.dup2(sink.fileno(), 2)
        start.run_cli(root)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
