"""Run only the pinned, standalone Windows Node distribution in a fresh per-run directory."""

import hashlib
import json
import os
import queue
import re
import secrets
import subprocess
import threading
import time
import zipfile
from pathlib import Path

from astrbot_plugin_velora import probe
from astrbot_plugin_velora.onebot import OneBotGate
from local_guards import QQ_NUMBER
from windows_local import WORK, stop

# Archived v4.18.42 Windows.Node release, not the server's Shell-only zip.
ARCHIVE = WORK.parent / 'napcat-41842/NapCat.Shell.Windows.Node.zip'
DIGEST = '77397ac38d66f46383e48f08f35d5f9d37ec575c22069f62d6c600e73b4521ed'
RUNTIME = {
    'node.exe', 'index.js', 'config.json', 'package.json', 'wrapper.node', 'QQNT.dll',
    'avif_convert.dll', 'broadcast_ipc.dll', 'crypto.dll', 'libglib-2.0-0.dll', 'libgobject-2.0-0.dll',
    'libvips-42.dll', 'LightQuic.dll', 'ncnn.dll', 'opencv.dll', 'QBar.dll', 'ssl.dll',
    'napcat/napcat.mjs', 'napcat/package.json', 'napcat/conout-wiJ7YKRd.js', 'napcat/worker/conoutSocketWorker.mjs',
}


def include(name):
    # No batch launchers, boot hooks, optional native extensions, plugins, UI or bundled settings.
    return name in RUNTIME or (name.startswith('napcat/node_modules/') and name.endswith(('.js', '.mjs', '.json'))
                               and all(re.fullmatch(r'[\w@.-]+', part) and part not in ('.', '..')
                                       for part in name.split('/')))


def unpack(root):
    try:
        source = ARCHIVE.open('rb')
    except FileNotFoundError:
        raise SystemExit(f'没有独立 Windows Node 包：{ARCHIVE}。不能使用 NapCat.Shell.zip 替代。') from None
    with source:
        if hashlib.file_digest(source, 'sha256').hexdigest() != DIGEST:
            raise SystemExit('Windows Node 发行包校验不符，未解压或启动。')
        root.mkdir(mode=0o700)
        with zipfile.ZipFile(source) as bundle:
            for name in bundle.namelist():
                if include(name):
                    bundle.extract(name, root)


def configure(root, client, port, *, resident=False):
    # Take only a verified export from our own AstrBot instance. Do not merge old networks or plugin settings.
    probe.check_client_dir(client)
    try:
        config = json.loads(client.read_bytes())
        token = config['network']['websocketClients'][0]['token']
        if not re.fullmatch(r'[A-Za-z0-9_-]{32,128}', token):
            raise ValueError
    except (ValueError, TypeError, KeyError, IndexError):
        raise SystemExit('无效的本机 OneBot 配置。') from None
    expected = probe.client_config(port, token)
    if resident:
        expected['network']['websocketClients'][0]['name'] = 'velora-windows-local'
    probe.write_client_files(client, expected, existing_only=True)
    if resident:
        # The dedicated runtime reconnects to the same authenticated listener, not a new QQ login.
        expected['network']['websocketClients'][0]['reconnectInterval'] = 5000
    target = root / 'state/config' / client.name
    target.parent.mkdir(mode=0o700, parents=True)
    probe.write_client_files(target, expected)


def environment(root):
    # NAPCAT_WORKDIR alone only moves NapCat state, not the QQ account database.
    home = root / 'profile'
    for directory in ('Local', 'Roaming', 'Temp', 'QQ'):
        (home / directory).mkdir(parents=True, mode=0o700)
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'SYSTEMDRIVE', 'OS', 'NUMBER_OF_PROCESSORS', 'PATHEXT',
    }}
    env.update(PATH=str(Path(os.environ['SystemRoot']) / 'System32'), USERPROFILE=str(home), HOME=str(home),
               APPDATA=str(home / 'Roaming'), LOCALAPPDATA=str(home / 'Local'), TEMP=str(home / 'Temp'),
               TMP=str(home / 'Temp'), NAPCAT_WORKDIR=str(root / 'state'), NAPCAT_QQ_DATA_DIR=str(home / 'QQ'),
               NAPCAT_DISABLE_BYPASS='1', NAPCAT_DISABLE_MULTI_PROCESS='1', NAPCAT_DISABLE_PIPE='1',
               NAPCAT_DISABLE_TIME_SYNC='1', NAPCAT_DISABLE_FFMPEG_DOWNLOAD='1')
    return env


# Only forward known stages and short numeric error codes. Never relay login URLs or chat content.
MARKERS = {
    'NapCat Shell App Loading...': 'shell', 'NapCat.Core Version: 4.18.42': 'core',
    'WebUI is disabled by configuration.': 'webui_off', 'Bypass已通过环境变量禁用': 'extensions_off',
    '二维码已保存到': 'qr', '二维码已被扫描': 'scanned', '将使用二维码登录方式': 'login_service',
    '[Core] [Login] 登录服务已断开': 'disconnected', '[Core] [Login] 登录服务重连完成': 'reconnected',
    '已登录,无法重复登录': 'duplicate_login', '[AdapterManager] OneBot11 适配器初始化失败': 'adapter_error',
    '[OneBot] [WebSocket Client] 反向WebSocket': 'ws_error',
    '[ServerTime] 自动对时已禁用': 'core_ready',
    'Module did not self-register': 'incompatible', '启动失败': 'failed',
    'ERR_MODULE_NOT_FOUND': 'dependency', 'ERR_DLOPEN_FAILED': 'dependency',
    '[PacketHandler] 加载成功': 'unexpected', '[Napi2NativeLoader] 加载成功': 'unexpected',
    '可用于快速登录 of QQ': 'unexpected', '已启用数据库辅助支持能力': 'unexpected',
}


# The v4.18.42 QR callback requests a new code on the specific (1, 3) timeout.
# Never relay ErrInfo, which may contain URLs, identifiers or authentication data.
LOGIN_MESSAGE = {
    'expired': '上一张二维码已过期，正在等待新码。',
    'scanned': '已收到扫码通知，请在手机 QQ 上确认登录。',
    'login_error': 'QQ 登录失败，未返回可显示的错误码。请勿重复扫码。',
    'qr_error': 'QQ 二维码会话失败。请勿重复扫码。',
    'login_failed': 'QQ 登录服务返回失败。请勿重复扫码。',
    'scan_interrupted': '扫码后登录会话中断，尚未收到登录确认。请勿重复扫码。',
    'scan_expired': '扫码后登录确认超时。请勿重复扫码。',
    'duplicate_login': 'QQ 提示该账号已登录，无法重复登录。请在手机上检查登录设备。',
    'disconnected': 'QQ 登录服务已断开，等待重新连接。',
    'reconnected': 'QQ 登录服务已恢复，正在获取新码。',
    'session': '已收到 QQ 登录确认，正在初始化会话。无需再次扫码。',
    'core_ready': 'QQ 会话已初始化，正在等待 AstrBot 连接。',
    'adapter_error': 'QQ 已登录，但 OneBot 适配器启动失败。无需再次扫码。',
    'ws_error': 'QQ 已登录，但 OneBot 未连上 AstrBot，等待重试。',
}


def login_failure(detail):
    # The two callback formats are different. Never print the arguments of onLoginFailed:
    # some contain device data, nicknames, links and other private values.
    detail = re.sub(r'\x1b\[[0-9;]*m', '', detail).strip()
    pair = re.fullmatch(r',\s*ErrType:\s*(-?[0-9]{1,4})\s+ErrCode:\s*(-?[0-9]{1,4})', detail)
    if pair:
        kind, code = map(int, pair.groups())
        return 'expired' if (kind, code) == (1, 3) else ('qr_error', kind, code)
    if detail.startswith(',ErrType:'):
        return 'qr_error'
    if not detail.startswith(', ErrInfo:'):
        return 'login_error'
    try:
        args = json.loads(detail.partition(':')[2])
    except (ValueError, RecursionError):
        return 'login_failed'
    if isinstance(args, list):
        for arg in args:
            if not isinstance(arg, dict):
                continue
            for key in ('errCode', 'errorCode'):
                code = arg.get(key)
                if type(code) in (int, str) and re.fullmatch(r'-?[0-9]{1,4}', str(code)):
                    return ('login_failed', None, int(code))
    return 'login_failed'


def read_status(stream, events):
    with stream:
        while chunk := stream.readline(16384):
            text = chunk.decode('utf-8', errors='replace')
            _, found, detail = text.partition('[Core] [Login] Login Error')
            if found:
                events.put(login_failure(detail))
                continue
            for match, status in MARKERS.items():
                if match in text:
                    events.put(status)


def client_job(stack):
    # Close our process tree on launcher exit, including if the user closes the console.
    import win32job

    job = win32job.CreateJobObject(None, 'VeloraNapCat-' + secrets.token_hex(16))
    stack.callback(job.Close)
    info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    info['BasicLimitInformation']['LimitFlags'] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
    return job


def attach_job(job, proc):
    import win32api
    import win32con
    import win32job

    handle = win32api.OpenProcess(win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, proc.pid)
    try:
        win32job.AssignProcessToJobObject(job, handle)
    finally:
        handle.Close()


def launch(stack, root):
    job = client_job(stack)
    events = queue.SimpleQueue()
    proc = subprocess.Popen([root / 'node.exe', root / 'index.js'], cwd=root, env=environment(root),
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    reader = threading.Thread(target=read_status, args=(proc.stdout, events), daemon=True)
    reader.start()
    stack.callback(reader.join, 2)
    stack.callback(stop, proc)
    attach_job(job, proc)
    return proc, events


class BotAccountMismatch(Exception):
    """NapCat created a OneBot profile for a different account in this fresh runtime."""


class NodeLogin:
    """Only validated startup events may drive the login UI, never messages after connection."""

    REQUIRED = {'shell', 'core', 'webui_off', 'extensions_off', 'login_service'}

    def __init__(self, root, ids):
        self.group, self.bot, self.sender = ids
        self.seen = set()
        self.closed = False
        self.connected = False
        self.qr_path = root / 'state/cache/qrcode.png'
        self.config_dir = root / 'state/config'
        # In this pinned release this directory is created *after* onQRCodeLoginSucceed,
        # before session initialization. The entire profile is fresh for every run.
        self.session_path = root / 'profile/QQ/NapCat/temp'
        self.qr_count = 0
        self.stage = None

    def start_client(self, stack, root):
        self.proc, self.events = launch(stack, root)
        self.startup_deadline = time.monotonic() + 75

    def display_qr(self):
        if not self.REQUIRED <= self.seen:
            raise SystemExit('未确认 NapCat 版本或安全配置，已停止。')
        self.qr_count += 1
        refresh = '上一张已过期，' if self.stage == 'expired' else ''
        self.stage = 'qr'
        self.show_qr(f'{refresh}第 {self.qr_count} 张码 · 等待扫码\n'
                     f'请用手机 QQ {self.bot} 扫一扫并确认。请勿截图。')
        print(f'NapCat 已显示第 {self.qr_count} 张二维码，等待扫码。', flush=True)

    def transition(self, marker):
        if marker == self.stage:
            return
        self.stage = marker
        if isinstance(marker, tuple):
            source, kind, code = marker
            prefix = f'ErrType={kind}，' if kind is not None else ''
            text = f'{LOGIN_MESSAGE[source]}\n{prefix}ErrCode={code}'
        else:
            text = LOGIN_MESSAGE[marker]
        self.show(text)
        print(text, flush=True)

    def poll_client(self):
        while not self.events.empty():
            marker = self.events.get_nowait()
            if self.connected:  # Never interpret chat content as startup output.
                continue
            if marker in ('unexpected', 'failed', 'incompatible', 'dependency'):
                raise SystemExit(f'NapCat 运行环境异常（{marker}），已停止。')
            # One scan per probe. Reconnects and stale QR timeouts must not erase the
            # diagnostic for the scan or invite another login attempt in the same flow.
            if 'scanned' in self.seen:
                if marker in ('disconnected', 'reconnected', 'expired', 'qr', 'scanned'):
                    if marker == 'qr':
                        self.seen.add('replacement_qr')
                    if self.stage == 'scanned' and marker != 'scanned':
                        self.transition('scan_expired' if marker == 'expired' else 'scan_interrupted')
                    continue
                if 'replacement_qr' in self.seen and (isinstance(marker, tuple) or marker in (
                        'login_error', 'login_failed', 'qr_error', 'duplicate_login')):
                    continue
            self.seen.add(marker)
            if marker == 'qr':
                self.display_qr()
            elif isinstance(marker, tuple) or marker in LOGIN_MESSAGE:
                self.transition(marker)
        if (not self.connected and 'qr' in self.seen and 'session' not in self.seen
                and not self.seen.intersection({'core_ready', 'ws_error', 'adapter_error'})
                and self.session_path.is_dir()):
            self.seen.add('session')
            self.transition('session')
        if not self.connected and self.seen.intersection({'session', 'core_ready', 'ws_error', 'adapter_error'}):
            # Only the configured bot's OneBot file was provisioned. A different login
            # creates its own profile without our reverse WS client, sometimes *after*
            # core_ready. Check names only; never read or reconfigure the other profile.
            for profile in self.config_dir.glob('onebot11_*.json'):
                account = profile.stem.removeprefix('onebot11_')
                if QQ_NUMBER.fullmatch(account) and account != self.bot and profile.is_file():
                    raise BotAccountMismatch('QQ 已登录，但扫码账号与配置的机器人 QQ 不一致，未连接 AstrBot。'
                                             '请核对 qq.local.json 中的 bot，再用该账号重新启动扫码。')
        if self.proc.poll() is not None:
            raise SystemExit(f'独立版 NapCat 已退出（{self.proc.returncode}）。')
        if 'qr' not in self.seen and time.monotonic() >= self.startup_deadline:
            raise SystemExit('未收到登录二维码，请检查本机 QQ 网络连接。')


def qr_image(window, path):
    import tkinter as tk

    try:
        image = tk.PhotoImage(master=window, file=str(path), format='png')
    except tk.TclError:
        raise SystemExit('QQ 未生成可显示的二维码，请重新启动。') from None
    return image.zoom(2, 2) if image.width() < 210 else image


class NodeProbe(NodeLogin):
    """Show a QR only on this desktop, after the real client confirms its startup controls."""

    def __init__(self, stack, root, client, port, ids, passive):
        import tkinter as tk

        super().__init__(root, ids)
        unpack(root)
        configure(root, client, port)
        self.window = tk.Tk()
        stack.callback(self.window.destroy)
        self.window.title('Velora · QQ 本机联调')
        self.window.protocol('WM_DELETE_WINDOW', self.cancel)
        self.window.resizable(False, False)
        self.window.configure(bg='white', padx=24, pady=18)
        tk.Label(self.window, text=f'机器人 QQ  {self.bot}', font=('Microsoft YaHei UI', 14, 'bold'),
                 bg='white', fg='#142f48').pack()
        self.status = tk.Label(self.window, bg='white', fg='#174569', font=('Microsoft YaHei UI', 11),
                               text='正在启动独立版 NapCat，等待 QQ 登录服务…', wraplength=405, width=46)
        self.status.pack(pady=12)
        self.picture = tk.Label(self.window, bg='white', padx=14, pady=14)
        self.picture.pack()
        mode = '只接收，不会发消息' if passive else '限一次固定私聊和一次群回复'
        tk.Label(self.window, text=f'群 {self.group}  ·  测试 QQ {self.sender}\n{mode}  ·  关闭此窗口即停止',
                 font=('Microsoft YaHei UI', 10), bg='white', fg='#526a7b').pack(pady=8)
        self.window.update()
        self.start_client(stack, root)

    def cancel(self):
        self.closed = True

    def show(self, text):
        self.picture.configure(image='')
        self.picture.image = None
        self.status.configure(text=text)

    def show_qr(self, text):
        image = qr_image(self.window, self.qr_path)
        self.picture.configure(image=image)
        self.picture.image = image
        self.status.configure(text=text)

    def notify(self, marker):
        if marker == OneBotGate.CONNECTED:
            self.connected = True
            self.show(f'OneBot 已连接。请用 {self.sender} 在群 {self.group} 中 @机器人 发送「联调」。')
        elif marker in (probe.RECEIVED, probe.TRIGGERED, probe.PRIVATE_CONFIRMED, probe.PRIVATE_UNCONFIRMED,
                        probe.CONFIRMED, probe.UNCONFIRMED):
            self.show(marker)
            self.window.update()

    def tick(self):
        self.window.update()
        if self.closed:
            raise SystemExit('已关闭本次扫码和联调。')
        self.poll_client()
