"""Shared QQ window and local, tester-only stack. The bot-only entry point has a separate owner."""

import queue
import tempfile
import threading
import time
from contextlib import ExitStack
from pathlib import Path

from filelock import FileLock, Timeout

import windows_local as site
import windows_napcat as napcat
from astrbot_plugin_velora.club_gate import ClubGate


TITLE = 'Velora · QQ 群助手（本地联调）'
NOTICE = ('仅响应指定测试人的私聊绑定指令和群内 @，会发送私聊和群回复。\n'
          '启动会连接本机网站并执行数据库迁移，请确认是开发库。')
ONLINE = 'OneBot 已连接。请用测试 QQ 在指定群里 @机器人 发送「帮助」。'
RECONNECTING = 'OneBot 已断开，正在等待自动重连。请保留此窗口。'
CONFIRM_WAIT = 90
WAIT_NOTICE = ('仍未收到 QQ 登录确认，机器人暂时无法接收群消息。请先检查手机 QQ；'
               '若已没有确认页，可重新获取登录码。不会重启网站。')
# Never mirror framework logs, QQ content, URLs, account data or exceptions to the UI.
MARKERS = {text.encode(): text for text in (
    ClubGate.CONNECTED, ClubGate.DISCONNECTED, ClubGate.COMMAND, *ClubGate.RECEIPTS.values(),
    ClubGate.PRIVATE_PENDING, *ClubGate.SLOW_STEPS.values(), *ClubGate.PRIVATE_FAILURES.values(),
    ClubGate.PAIR_RECEIVED, ClubGate.PAIR_LINKED, ClubGate.PAIR_FAILED,
)}


class Stopped(Exception):
    pass


def accounts(cfg):
    if not cfg.get('test_sender') or cfg['test_sender'] == cfg['bot']:
        raise SystemExit('常驻模式需要在 qq.local.json 指定不同于机器人的 test_sender，不会向全群开放。')
    return cfg['group'], cfg['bot'], cfg['test_sender']


class ResidentLogin(napcat.NodeLogin):
    online_text = ONLINE

    def __init__(self, root, ids, post):
        super().__init__(root, ids)
        self.post = post
        self.online = False
        self.confirm_by = None
        self.retryable = False

    def state(self, label, *, retryable=False):
        self.retryable = retryable
        self.post('bot', (label, self.online, retryable))

    def transition(self, marker):
        if marker == self.stage:
            return
        self.confirm_by = None
        if marker == 'scanned':
            self.confirm_by = time.monotonic() + CONFIRM_WAIT
            self.state('待手机确认')
        elif marker in ('session', 'core_ready', 'ws_error'):
            self.state('等待 OneBot')
        elif marker in ('expired', 'reconnected'):
            self.state('等待新码')
        elif isinstance(marker, tuple) or marker in ('scan_interrupted', 'scan_expired', 'login_error',
                                                   'qr_error', 'login_failed'):
            self.state('登录未完成', retryable=not self.session_path.is_dir())
        else:
            self.state('未连接')
        super().transition(marker)

    def poll_client(self):
        if self.proc is None:  # Explicit retry could not launch a new client.
            return
        super().poll_client()
        if not self.connected and self.confirm_by is not None and time.monotonic() >= self.confirm_by:
            self.confirm_by = None
            # Local diagnostic deadline, not proof that QQ expired the scan.
            # Keep polling for late confirmations. Never start a new login automatically.
            self.state('确认等待超时', retryable=True)
            self.show(WAIT_NOTICE)

    def show(self, text):
        self.post('status', text)

    def show_qr(self, text):
        self.state('等待扫码')
        self.post('qr', (text, self.qr_path))

    def read_updates(self, log):
        for line in log:
            marker = MARKERS.get(line.rstrip(b'\r\n'))
            if marker == ClubGate.CONNECTED:
                # This latch permanently disables parsing client output after login,
                # including during a temporary WebSocket disconnect.
                self.connected = self.online = True
                self.confirm_by = None
                self.state('已连接')
                self.show(self.online_text)
            elif marker == ClubGate.DISCONNECTED and self.online:
                self.online = False
                self.state('断线重连中')
                self.show(RECONNECTING)
            elif marker and self.online:
                self.post('receipt', marker)


class Session:
    """One owner for this run. Tk never runs on the worker thread."""

    manages_site = False

    def __init__(self, cfg):
        self.cfg = cfg
        self.ids = self.accounts(cfg)
        self.events = queue.SimpleQueue()
        self.stopping = threading.Event()
        self.retry_login = threading.Event()

    def post(self, kind, value):
        self.events.put((kind, value))

    def checkpoint(self):
        if self.stopping.is_set():
            raise Stopped

    def verify_config(self):
        self.checkpoint()
        if self.read_config() != self.cfg:
            raise SystemExit('本机配置已改变。请关闭并重新打开窗口，核对机器人、群和测试人。')

    def begin_login(self, stack, root, client, port, login_type=ResidentLogin):
        self.client_stack = stack.enter_context(ExitStack())
        self.login_source = root.parent, client, port
        self.post('bot', ('获取登录码', False, False))
        self.post('status', '正在获取 QQ 登录二维码…')
        login = login_type(root, self.ids, self.post)
        login.start_client(self.client_stack, root)
        return login

    def poll_login(self, login, log):
        login.read_updates(log)
        login.poll_client()
        if not self.retry_login.is_set():
            return login
        self.retry_login.clear()
        # A late login or a reconnect always wins over a queued button click.
        if login.connected or not login.retryable or login.session_path.is_dir():
            return login
        self.verify_config()
        parent, client, port = self.login_source
        self.post('bot', ('获取登录码', False, False))
        self.post('status', '正在重新准备 QQ 登录，其他服务保持运行…')
        with ExitStack() as attempt:
            try:
                temp = attempt.enter_context(tempfile.TemporaryDirectory(dir=parent, prefix='retry-'))
                root = Path(temp) / 'runtime'
                napcat.unpack(root)
                napcat.configure(root, client, port, resident=True)
            except (SystemExit, OSError):
                login.state('准备失败', retryable=True)
                login.show('无法准备新的 QQ 客户端，原进程未切换。请检查独立版包、配置和目录权限。')
                return login
            self.verify_config()
            login.read_updates(log)
            login.poll_client()
            if login.connected or not login.retryable or login.session_path.is_dir():
                return login
            self.client_stack.close()  # Only the previous QQ process, never AstrBot or website services.
            self.client_stack.enter_context(attempt.pop_all())
        fresh = type(login)(root, self.ids, self.post)
        try:
            fresh.start_client(self.client_stack, root)
        except OSError:
            self.client_stack.close()
            fresh.proc = None
            fresh.state('启动失败', retryable=True)
            fresh.show('QQ 客户端启动失败，请检查本机运行环境后重试。其他服务未重启。')
        return fresh

    def run(self):
        outcome = '已停止。再次启动需要重新扫码。'
        try:
            self.serve()
        except Stopped:
            pass
        except Timeout:
            outcome = '已有实例正在运行。请先在原窗口停止，未接管其他服务。'
        except (SystemExit, napcat.BotAccountMismatch) as err:
            outcome = str(err)
        except Exception as err:
            outcome = f'启动或运行失败（{type(err).__name__}）。请检查本机依赖和目录权限。'
        finally:
            self.post('finished', outcome)


class Resident(Session):
    manages_site = True
    title = TITLE
    notice = NOTICE
    running_notice = ('「更新网站」会重新编译后端并执行数据库迁移。「重启网站」沿用当前版本。\n'
                      '两者都保留 QQ 连接。完全停止后，下次启动需重新扫码。')
    footer = '本地联调模式 · 关闭窗口会停止本机网站和机器人。'
    accounts = staticmethod(accounts)

    @staticmethod
    def read_config():
        return site.settings(site.WORK)

    def __init__(self, cfg):
        super().__init__(cfg)
        self.restart = threading.Event()
        self.update = threading.Event()

    def serve(self):
        self.verify_config()
        parent = site.user_workspace(site.WORK)
        with (FileLock(parent / '.napcat.lock', timeout=0),
              FileLock(site.WORK / '.launcher.lock', timeout=0), ExitStack() as stack):
            site.check_ports(site.DEFAULT_PORTS)
            site.check_database(site.BACKEND)
            site.redis_binary(self.cfg)
            work = site.bot_workspace(site.WORK, self.cfg['bot'])
            self.post('status', '正在校验本机客户端和机器人配置…')
            client = site.prepare_client(work, self.cfg)
            temp = stack.enter_context(tempfile.TemporaryDirectory(dir=work, prefix='resident-'))
            root = Path(temp) / 'runtime'
            napcat.unpack(root)
            napcat.configure(root, client, site.WS, resident=True)
            job = napcat.client_job(stack)

            def attach(proc):
                napcat.attach_job(job, proc)

            self.post('status', '正在编译本机网站后端，首次启动可能需要一点时间…')
            server = Path(temp) / site.SERVER.name
            site.build_server(server, checkpoint=self.checkpoint, on_spawn=attach)
            self.verify_config()
            self.post('status', '正在启动本机网站和 AstrBot…')
            services = site.managed_services(stack, work, self.cfg, site.BACKEND, server=server,
                                             checkpoint=self.checkpoint, on_spawn=attach)
            self.verify_config()
            log = stack.enter_context((work / 'astrbot.log').open('rb'))
            self.post('web', 'ready')
            login = self.begin_login(stack, root, client, site.WS)
            self.monitor(services, login, log, work, on_spawn=attach)

    def monitor(self, services, login, log, work, *, on_spawn):
        processes = services.processes

        def rebuild(target):
            site.build_server(target, checkpoint=self.checkpoint, on_spawn=on_spawn)
            self.verify_config()
            self.post('web', 'restarting')

        def web_running():
            return all(key in processes and processes[key].poll() is None for key in ('backend', 'frontend'))

        web_ready = True
        next_check = time.monotonic() + 3
        while not self.stopping.wait(0.15):
            if time.monotonic() >= next_check:
                self.verify_config()
                next_check = time.monotonic() + 3
            site.check_processes({k: processes[k] for k in ('redis', 'astrbot')}, work)
            login = self.poll_login(login, log)
            if self.restart.is_set() or self.update.is_set():
                updating = self.update.is_set()
                self.restart.clear()
                self.update.clear()
                self.verify_config()
                self.post('web', 'building' if updating else 'restarting')
                try:
                    if updating:
                        services.restart_web(rebuild)
                    else:
                        services.restart_web()
                except (SystemExit, OSError):
                    self.verify_config()
                    web_ready = web_running()
                    self.post('web', 'unchanged' if web_ready else 'failed')
                else:
                    web_ready = True
                    self.post('web', 'ready')
            elif web_ready and not web_running():
                web_ready = False
                self.post('web', 'failed')


class Window:
    def __init__(self, root, cfg, mode=Resident):
        import tkinter as tk

        self.root, self.cfg = root, cfg
        self.mode = mode
        self.session = None
        self.closing = False
        self.qr_error = None
        self.receipts = []
        group, bot, sender = mode.accounts(cfg)
        root.title(mode.title)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.resizable(False, False)
        root.configure(bg='#f3f6fb', padx=22, pady=18)
        root.option_add('*Font', '{Microsoft YaHei UI} 10')
        header = tk.Frame(root, bg='#f3f6fb')
        header.pack(fill='x', pady=(0, 12))
        tk.Label(header, text='本地联调' if mode.manages_site else '独立机器人', bg='#f3f6fb', fg='#142a48',
                 font=('Microsoft YaHei UI', 16, 'bold')).pack(side='left')
        self.bot_badge = tk.Label(header, text='机器人 · 未启动', fg='#385577', bg='#e1e9f4', padx=10, pady=4)
        self.bot_badge.pack(side='right')
        if mode.manages_site:
            self.badge = tk.Label(header, text='网站未启动', fg='#385577', bg='#e1e9f4', padx=10, pady=4)
            self.badge.pack(side='right', padx=(6, 8))
        card = tk.Frame(root, bg='white', padx=18, pady=14)
        card.pack(fill='x')
        tk.Label(card, text=f'机器人 QQ  {bot}', fg='#142a48', bg='white',
                 font=('Microsoft YaHei UI', 12, 'bold')).pack()
        scope = f'仅测试人  {sender}' if sender else '已开放群指令和私聊绑定'
        tk.Label(card, text=f'群  {group}     ·     {scope}', bg='white', fg='#50627e').pack(pady=(4, 8))
        self.picture = tk.Label(card, bg='white')
        self.status = tk.Label(card, text='启动后用机器人 QQ 扫码一次，保持窗口运行即可。',
                               bg='white', fg='#1557a4', wraplength=468, justify='center')
        self.status.pack(pady=5)
        self.detail = tk.Label(card, bg='white', fg='#50627e', wraplength=468, justify='center')
        self.detail.pack()
        self.retry_button = tk.Button(card, text='重新获取登录码', command=self.retry_qq,
                                      bg='#e1e9f4', fg='#1557bf', relief='flat', padx=12, pady=6)
        self.notice = tk.Label(root, bg='#f3f6fb', fg='#425779', justify='left', anchor='w', wraplength=500,
                               text=mode.notice)
        self.notice.pack(fill='x', pady=(12, 0))
        actions = tk.Frame(root, bg='#f3f6fb')
        actions.pack(fill='x', pady=(14, 0))
        style = dict(relief='flat', borderwidth=0, cursor='hand2', padx=10, pady=8, width=9)
        self.main = tk.Button(actions, text='启动并扫码', command=self.toggle, bg='#1557bf', fg='white',
                              activebackground='#124ca6', activeforeground='white', **style)
        self.main.pack(side='left', expand=True, fill='x')
        self.site_buttons = ()
        if mode.manages_site:
            self.update = tk.Button(actions, text='更新网站', command=lambda: self.restart_site(update=True), **style)
            self.restart = tk.Button(actions, text='重启网站', command=self.restart_site, **style)
            self.binding = tk.Button(actions, text='打开绑定页', command=self.open_site, **style)
            self.site_buttons = (self.update, self.restart, self.binding)
        self.footer = tk.Label(root, bg='#f3f6fb', fg='#526783', text=mode.footer)
        self.footer.pack(pady=(12, 0))

    def clear_qr(self):
        self.picture.pack_forget()
        self.picture.configure(image='')
        self.picture.image = None

    def toggle(self):
        if self.session:
            self.session.stopping.set()
            self.bot_state('停止中')
            self.clear_qr()
            self.main.configure(text='正在停止…', state='disabled')
            for button in self.site_buttons:
                button.configure(state='disabled')
            self.status.configure(text='正在关闭本次服务…')
            return
        self.qr_error = None
        self.session = self.mode(self.cfg)
        self.receipts.clear()
        self.detail.configure(text='')
        self.main.configure(text='停止运行' if self.mode.manages_site else '停止机器人', bg='#aa343b')
        self.bot_state('启动中')
        if self.mode.manages_site:
            self.badge.configure(text='网站启动中')
        self.notice.configure(text=self.mode.running_notice)
        threading.Thread(target=self.session.run, name='velora-resident').start()
        self.root.after(100, self.pump)

    def close(self):
        self.closing = True
        if self.session:
            self.toggle()
        else:
            self.root.destroy()

    def restart_site(self, *, update=False):
        self.web_state('building' if update else 'restarting')
        action = self.session.update if update else self.session.restart
        action.set()

    def retry_qq(self):
        if self.session and not self.session.stopping.is_set():
            self.retry_button.pack_forget()
            self.session.retry_login.set()

    def bot_state(self, label, online=False, retryable=False):
        self.bot_badge.configure(text='机器人 · ' + label, fg='#185e49' if online else '#8e4b15',
                                 bg='#d9f5e8' if online else '#fff0d9')
        if retryable:
            self.retry_button.pack(pady=(8, 0))
        else:
            self.retry_button.pack_forget()
        if not online:
            self.receipts.clear()
            self.detail.configure(text='')

    def web_state(self, state):
        labels = {'ready': '网站就绪', 'building': '正在编译新后端', 'restarting': '网站重启中',
                  'unchanged': '操作失败，原网站仍在运行', 'failed': '网站异常，请重试'}
        self.badge.configure(text=labels[state], fg='#185e49' if state == 'ready' else '#8e4b15')
        for button in (self.restart, self.update):
            button.configure(state='disabled' if state in ('building', 'restarting') else 'normal')
        self.binding.configure(state='normal' if state in ('ready', 'unchanged') else 'disabled')
        self.update.pack(side='left', padx=(8, 0), expand=True, fill='x')
        self.restart.pack(side='left', padx=8, expand=True, fill='x')
        self.binding.pack(side='left', expand=True, fill='x')

    def open_site(self):
        import webbrowser
        webbrowser.open(f'http://{site.HOST}:{site.WEB}/qq-binding')

    def finish(self, text):
        self.session = None
        if self.closing:
            self.root.destroy()
            return
        self.clear_qr()
        for button in self.site_buttons:
            button.pack_forget()
        self.bot_state('已停止')
        if self.mode.manages_site:
            self.badge.configure(text='网站已停止', fg='#385577')
        self.detail.configure(text='')
        self.status.configure(text=self.qr_error or text)
        self.notice.configure(text=self.mode.notice)
        self.main.configure(text='启动并扫码', bg='#1557bf', state='normal')

    def pump(self):
        while not self.session.events.empty():
            kind, value = self.session.events.get_nowait()
            if kind == 'finished':
                self.finish(value)
                return
            if self.session.stopping.is_set():
                continue
            if kind == 'status':
                self.clear_qr()
                self.status.configure(text=value)
            elif kind == 'qr':
                text, path = value
                try:
                    image = napcat.qr_image(self.root, path)
                except SystemExit as err:
                    self.qr_error = str(err)
                    self.toggle()
                    continue
                self.picture.configure(image=image)
                self.picture.image = image
                self.picture.pack(before=self.status, pady=8)
                self.status.configure(text=text)
            elif kind == 'web' and self.mode.manages_site:
                self.web_state(value)
            elif kind == 'bot':
                self.bot_state(*value)
            elif kind == 'receipt':
                if value in (ClubGate.COMMAND, ClubGate.PAIR_RECEIVED):
                    self.receipts.clear()
                else:
                    self.receipts = [*self.receipts[-1:], value]
                summary = ' '.join(self.receipts) or value
                self.detail.configure(text=f'{time.strftime("%H:%M:%S")}  {summary}')
        self.root.after(100, self.pump)


def main(mode=Resident):
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    try:
        cfg = mode.read_config()
        Window(root, cfg, mode)
    except SystemExit as err:
        messagebox.showerror(mode.title, str(err), parent=root)
        root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == '__main__':
    main()
