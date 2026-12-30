"""Provision fresh, isolated Docker settings once, outside both build contexts."""

import os
import secrets
from pathlib import Path

from astrbot_plugin_velora import probe
from local_guards import QQ_NUMBER

ROOT = Path('/srv/velora-qq')
DEFAULT_BOT = '3916619461'
DEFAULT_GROUP = '334378441'


def prompt_accounts():
    bot = input(f'机器人 QQ [{DEFAULT_BOT}]：').strip() or DEFAULT_BOT
    group = input(f'群号 [{DEFAULT_GROUP}]：').strip() or DEFAULT_GROUP
    tester = input('测试人 QQ（必填，不能与机器人相同）：').strip()
    return bot, group, tester


def create(root, bot, group, tester):
    if not all(QQ_NUMBER.fullmatch(i) for i in (bot, group, tester)) or bot == tester:
        raise SystemExit('请填写有效的机器人、群和不同于机器人的测试人编号。')
    root.mkdir(mode=0o700, exist_ok=False)  # Never rotate a live deployment or adopt an existing directory.
    secret, token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    (root / 'site.env').write_text(f'QQ_CLUB_GROUP_ID={group}\nQQ_CLUB_BOT_ID={bot}\n'
                                   f'QQ_CLUB_BOT_SECRET={secret}\n', encoding='ascii')
    (root / 'scope.env').write_text(f'QQ_CLUB_TESTER_ID={tester}\nQQ_CLUB_ALLOW_GROUP=false\n', encoding='ascii')
    (root / 'onebot.token').write_text(token, encoding='ascii')
    (root / 'qq-data').mkdir(mode=0o700)
    (root / 'client').mkdir(mode=0o700)
    cfg = probe.client_config(6199, token)
    cfg['network']['websocketClients'][0].update(name='velora-docker', reconnectInterval=5000)
    probe.write_client_files(root / 'client' / f'onebot11_{bot}.json', cfg)
    (root / 'client.env').write_text('QQ_CLIENT_REPOSITORY=\nQQ_CLIENT_SHA256=\n', encoding='ascii')


def main():
    if os.name != 'posix' or os.geteuid() != 0:
        raise SystemExit('仅在目标 Linux 服务器上用管理员权限初始化。')
    os.umask(0o077)
    try:
        create(ROOT, *prompt_accounts())
    except FileExistsError:
        raise SystemExit('专用目录已存在，未覆盖。请核对原配置。') from None
    os.chown(ROOT / 'onebot.token', 10001, 10001)
    for path in [ROOT / 'client', ROOT / 'qq-data', *(ROOT / 'client').iterdir()]:
        os.chown(path, 10002, 10002)
    print('配置已创建，限测试人。尚未启动任何服务。请按 PRODUCTION.md 核验客户端。')


if __name__ == '__main__':
    main()
