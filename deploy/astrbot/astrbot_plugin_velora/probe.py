"""One-use, loopback-only OneBot transport check. No business API or QQ client code."""

import asyncio
import json
import stat
import time
from pathlib import Path

from .onebot import OneBotGate

PRIVATE = "Velora 私聊测试 · 看到这条消息即表示已收到，无需回复或输入任何信息。"
RECEIVED = "已收到指定测试人的联调事件，只收模式未发送任何消息。"
TRIGGERED = "已收到指定测试人的联调事件，等待私聊和群回复回执。"
PRIVATE_CONFIRMED = "客户端已确认私聊，请在 QQ 中核对实收。"
PRIVATE_UNCONFIRMED = "私聊未获客户端确认。"
CONFIRMED = "客户端已确认群回复，请在 QQ 中核对实收。"
UNCONFIRMED = "群回复未获客户端确认。"
STOPPED = "已请求关闭测试监听。请断开客户端，按 Ctrl+C 退出 AstrBot。"
SUCCESS = "已收到群消息。私聊已提交，请在 QQ 中确认是否收到。"
FAILURE = "已收到群消息。私聊未确认，请检查私聊权限。"
WINDOW = 600

# NapCat.Shell 4.18.2 reads these independently of OneBot: network.plugins=[]
# does NOT disable NapCat's built-in plugin or its WebUI.
NAPCAT_CONTROLS = {
    "napcat.json": {
        "fileLog": False, "consoleLog": True, "fileLogLevel": "error", "consoleLogLevel": "info",
        "packetBackend": "disable", "packetServer": "", "o3HookMode": 0, "autoTimeSync": False,
        "bypass": {k: False for k in ("hook", "window", "module", "process", "container", "js")},
    },
    "plugins.json": {"napcat-plugin-builtin": False},
    "webui.json": {
        "disableWebUI": True, "host": "127.0.0.1", "autoLoginAccount": "",
        "accessControlMode": "whitelist", "ipWhitelist": ["127.0.0.1"], "enableXForwardedFor": False,
    },
}


def client_config(port: int, token: str) -> dict:
    # Build from scratch: never merge a client's existing networks, plugins or URLs.
    return {
        "network": {
            "httpServers": [], "httpSseServers": [], "httpClients": [],
            "websocketServers": [], "plugins": [],
            "websocketClients": [{
                "enable": True, "name": "velora-probe", "url": f"ws://127.0.0.1:{port}/ws",
                "token": token, "messagePostFormat": "array", "reportSelfMessage": False,
                "debug": False, "heartInterval": 30000, "reconnectInterval": 30000,
            }],
        },
        "musicSignUrl": "", "enableLocalFile2Url": False, "parseMultMsg": False,
    }


def check_client_dir(path: Path) -> None:
    """Only accept our export directory, never a live NapCat installation."""
    def linked(p):
        return p.is_symlink() or getattr(p.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT

    allowed = {*NAPCAT_CONTROLS, path.name}
    if linked(path.parent) or any(
        entry.name not in allowed or linked(entry) or not entry.is_file() for entry in path.parent.iterdir()
    ):
        raise SystemExit("客户端配置目录有其他文件、账号或链接，停止以免混用。")


def write_client_files(path: Path, config: dict, *, existing_only=False) -> None:
    """Validate all existing files before adding anything. Publish the OneBot token last."""
    check_client_dir(path)
    missing = {}
    for name, value in {**NAPCAT_CONTROLS, path.name: config}.items():
        target = path.parent / name
        expected = json.dumps(value, indent=2).encode("utf-8")
        if not target.exists():
            if existing_only and target == path:
                raise SystemExit("未找到本机 OneBot 配置，请先初始化。")
            missing[target] = expected
            continue
        # The original Windows launcher wrote CRLF. Reject BOMs, duplicate keys,
        # or numeric substitutes for JSON booleans rather than silently merging.
        crlf = expected.replace(b"\n", b"\r\n")
        with target.open("rb") as stream:
            if stream.read(len(crlf) + 1) not in (expected, crlf):
                raise SystemExit(f"专用配置 {name} 与预期不匹配，未覆盖。")
    for target, data in missing.items():
        with target.open("xb") as stream:
            stream.write(data)


def export_client(root: Path, bot: int, port: int, token: str) -> Path:
    path = root / "client" / f"onebot11_{int(bot)}.json"
    path.parent.mkdir(mode=0o700)
    write_client_files(path, client_config(port, token))
    return path


class ProbeGate(OneBotGate):
    """Single-use policy for both the portable check and AstrBot's test profile."""

    def __init__(self, app, config, group: str, bot: str, sender: str, *, receive_only=False):
        super().__init__(app, config, [group], bot)
        self.group, self.sender = int(group), int(sender)
        self.deadline = time.monotonic() + WINDOW
        self.used = False
        self.receive_only = receive_only
        self.sent = set()
        self.finished = asyncio.Event()

    def accepts(self, headers):
        return not self.used and super().accepts(headers)

    def permit_command(self, group, user, mid, command):
        if self.used or user != self.sender or command != "联调":
            return False
        self.used = True
        if self.receive_only:
            # Consume the event here. Not even an AstrBot member lookup may go out.
            print(RECEIVED, flush=True)
            self.finished.set()
            return False
        if self.app is not None:
            print(TRIGGERED, flush=True)
        return True

    def permit_action(self, action, target, text):
        if self.receive_only or not self.used or action in self.sent:
            return False
        if action == "send_private_msg" and (target != self.sender or text != PRIVATE):
            return False
        if action == "send_group_msg" and text not in (SUCCESS, FAILURE):
            return False
        self.sent.add(action)
        return True

    def acknowledged(self, action, ok):
        # The portable listener waits for its handler to exit and reports its own outcome.
        if self.app is None:
            return
        if action == "send_private_msg":
            print(PRIVATE_CONFIRMED if ok else PRIVATE_UNCONFIRMED, flush=True)
        elif action == "send_group_msg":
            print(CONFIRMED if ok else UNCONFIRMED, flush=True)
            self.finished.set()

    def disconnected(self):
        if self.used:
            self.finished.set()

    async def stop_listener(self, platform, path):
        # The deadline must apply even when no client ever connects.
        try:
            await asyncio.wait_for(self.finished.wait(), self.deadline - time.monotonic())
        except TimeoutError:
            print("联调超时。", flush=True)
        try:
            await platform.terminate()
        finally:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                print("请手动清理本次临时客户端配置。", flush=True)
        print(STOPPED, flush=True)


def install(platform, group, bot, sender, *, receive_only=False):
    config = platform.config
    if config["ws_reverse_host"] != "127.0.0.1" or not config["ws_reverse_token"]:
        raise RuntimeError("Expected a protected loopback OneBot endpoint")
    app = platform.get_client().server_app
    gate = ProbeGate(app.asgi_app, config, group, bot, sender, receive_only=receive_only)
    app.asgi_app = gate
    # Publish the token-bearing client settings only after installing the gate.
    path = export_client(Path.cwd(), int(bot), config["ws_reverse_port"], config["ws_reverse_token"])
    gate.stop_task = asyncio.create_task(gate.stop_listener(platform, path))
    print(f"仅本机使用，勿分享。配置目录：{path.parent}\n10 分钟内请由指定测试人在测试群 @机器人 联调，限一次。", flush=True)
    return gate
