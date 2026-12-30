"""Independent Windows QQ worker. It never starts, owns or administers the website."""

import asyncio
import os
import re
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

from filelock import FileLock

import windows_local as site
import windows_napcat as napcat
from astrbot_plugin_velora.velora import ClubClient
from windows_resident import ResidentLogin, Session, main


# The private transport is managed separately. Never fall back to a development
# server, the public site, offline attendance, or a URL supplied by QQ.
BRIDGE_PORT = 18199
ONEBOT_PORT = 6211


class BotLogin(ResidentLogin):
    online_text = 'OneBot 已连接。请在正式网站查看绑定和签到结果。'


class BotOnly(Session):
    title = 'Velora · 独立 QQ 机器人'
    notice = '仅启动 AstrBot 和 QQ 客户端，将通过专用通道处理真实业务。\n请核对账号、群和响应范围。此窗口不管理网站。'
    running_notice = '仅管理机器人。业务请求以网站为准，通道不可用时不会离线发奖。'
    footer = '关闭窗口只停止本次机器人，不会停止网站。再次启动需扫码。'

    @staticmethod
    def read_config():
        return site.settings(site.WORK, 'qq.bot.json')

    @staticmethod
    def accounts(cfg):
        # A missing or misspelled test_sender must never silently open the group.
        if set(cfg) == {'group', 'bot', 'test_sender'} and cfg['test_sender'] and cfg['test_sender'] != cfg['bot']:
            return cfg['group'], cfg['bot'], cfg['test_sender']
        if set(cfg) == {'group', 'bot', 'allow_group'} and cfg['allow_group'] is True:
            return cfg['group'], cfg['bot'], None
        raise SystemExit('请单独配置 qq.bot.json，首次联调必须填写 group、bot 和 test_sender。详见 PRODUCTION.md。')

    def serve(self):
        self.verify_config()
        secret = os.environ.get('QQ_CLUB_BOT_SECRET', '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', secret):
            raise SystemExit('缺少独立机器人专用密钥或格式无效。未启动 QQ，也不会切换到离线模式。')
        parent = site.user_workspace(site.WORK)
        # Share only the client exclusion lock with the lab. Separate profiles,
        # OneBot tokens, logs and ports; no website lock or site config file.
        with FileLock(parent / '.napcat.lock', timeout=0), ExitStack() as stack:
            site.check_ports((ONEBOT_PORT,))
            self.post('status', '正在验证专用通道和机器人身份…')
            api = ClubClient({'QQ_CLUB_BOT_SECRET': secret, 'QQ_CLUB_BACKEND_PORT': str(BRIDGE_PORT)})
            try:
                ready = asyncio.run(api.ready(self.cfg['bot'], self.cfg['group']))
            except Exception:
                ready = False  # Never expose a proxy response or transport error in the UI.
            if not ready:
                raise SystemExit('专用通道验证失败。请检查本机 18199、站点版本、群号、机器人号和专用密钥。未启动 QQ。')
            self.verify_config()
            base = site.bot_workspace(site.WORK, self.cfg['bot'])
            work = base / 'independent'
            if work.is_symlink() or work.is_junction() or work.resolve().parent != base.resolve():
                raise SystemExit('独立机器人目录不能是链接。')
            work.mkdir(mode=0o700, exist_ok=True)
            self.post('status', '正在校验独立机器人配置…')
            client = site.prepare_client(work, self.cfg, ws_port=ONEBOT_PORT)
            temp = stack.enter_context(tempfile.TemporaryDirectory(dir=work, prefix='bot-'))
            root = Path(temp) / 'runtime'
            napcat.unpack(root)
            napcat.configure(root, client, ONEBOT_PORT, resident=True)
            job = napcat.client_job(stack)
            processes = {}
            launch = site.service_launcher(stack, work, processes, checkpoint=self.checkpoint,
                                           on_spawn=lambda proc: napcat.attach_job(job, proc))
            site.launch_astrbot(launch, work, self.cfg, secret=secret, ws_port=ONEBOT_PORT, api_port=BRIDGE_PORT)
            self.verify_config()
            log = stack.enter_context((work / 'astrbot.log').open('rb'))
            login = self.begin_login(stack, root, client, ONEBOT_PORT, BotLogin)
            next_check = time.monotonic() + 3
            while not self.stopping.wait(0.15):
                if time.monotonic() >= next_check:
                    self.verify_config()
                    next_check = time.monotonic() + 3
                site.check_processes(processes, work)
                login = self.poll_login(login, log)


if __name__ == '__main__':
    main(BotOnly)
