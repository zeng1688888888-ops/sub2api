"""Windows OneBot acceptance check. Only --napcat-node starts a standalone client."""

import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import ExitStack
from importlib.metadata import version
from pathlib import Path

import start
from astrbot_plugin_velora import probe
from astrbot_plugin_velora.onebot import OneBotGate
from windows_local import HERE, HOST, WORK, listening, service_env, settings, stop, temporary_ports


def receive_only(group):
    # A pipe, redirected input or a background launch must never authorize outbound messages.
    if sys.stdin is None or not sys.stdin.isatty():
        return True
    try:
        answer = input().strip()
    except EOFError:
        # The Windows NUL device can report isatty() even without a console.
        return True
    if answer and answer != f"PROBE {group}":
        raise SystemExit("确认内容不匹配。")
    return not answer


def serve(root, port, ids):
    cfg = settings(WORK)
    if (ids != (cfg["group"], cfg["bot"], cfg.get("test_sender")) or not ids[2]
            or os.getenv("QQ_CLUB_BOT_SECRET") or os.getenv("QQ_CLUB_BACKEND_PORT")
            or not 1024 <= port <= 65535 or port in (6199, 6200, 6210)):
        raise SystemExit("测试账号、端口或环境不匹配。")
    if f"astrbot=={version('astrbot')}" != (HERE / "requirements.txt").read_text().strip():
        raise SystemExit("AstrBot 版本不匹配。")
    group, bot, sender = ids
    try:
        passive = receive_only(group)
    except SystemExit:
        print("CONFIRMATION_REJECTED", flush=True)
        raise
    env = service_env()
    os.environ.clear()
    os.environ.update(env, VELORA_PROBE_BOT=bot, VELORA_PROBE_SENDER=sender,
                      VELORA_PROBE_RECEIVE_ONLY="1" if passive else "0")
    root.mkdir(mode=0o700)
    start.prepare(root, [group], port, probe=True)
    print("RECEIVE_ONLY" if passive else "ONE_RESPONSE", flush=True)
    start.run_cli(root)


def read_status(stream, events):
    # Do not persist or forward raw framework output, even on errors.
    allowed = {"RECEIVE_ONLY", "ONE_RESPONSE", "CONFIRMATION_REJECTED", OneBotGate.CONNECTED, probe.RECEIVED, probe.TRIGGERED,
               probe.PRIVATE_CONFIRMED, probe.PRIVATE_UNCONFIRMED, probe.CONFIRMED, probe.UNCONFIRMED,
               probe.STOPPED, "联调超时。"}
    with stream:
        for line in stream:
            marker = line.rstrip(b"\r\n").decode("utf-8", errors="replace")
            if marker in allowed:
                events.put(marker)


def run(cfg, parent, *, launch_node=False, require_reply=False):
    if not cfg.get("test_sender"):
        raise SystemExit("直连收发检查需要先在 qq.local.json 指定 test_sender。")
    ids = cfg["group"], cfg["bot"], cfg["test_sender"]
    port = temporary_ports().ws
    mode = "使用独立版 NapCat，需本人扫码" if launch_node else "不启动 QQ 或 NapCat"
    print(f"本机直连：群 {ids[0]}，机器人 {ids[1]}，仅测试人 {ids[2]}。{mode}，不接网站。", flush=True)
    interactive = sys.stdin is not None and sys.stdin.isatty()
    if require_reply:
        if not launch_node or not interactive:
            raise SystemExit("回复测试需要本人在本机交互终端确认，未启动扫码。")
        print(f"本次仅测试回复。请本人输入 PROBE {ids[0]} 并按回车；直接回车取消，不会启动扫码。", flush=True)
    elif interactive:
        print(f"回车只接收；如需在 @机器人 联调 后回复一次固定私聊和一次群消息，输入 PROBE {ids[0]}：", flush=True)
    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=parent, prefix="direct-")))
        proc = subprocess.Popen([sys.executable, "-E", "-s", "-B", "-X", "utf8", HERE / "windows_direct.py",
                                 str(port), *ids], cwd=root, env=service_env(), stdout=subprocess.PIPE,
                                stdin=None if interactive else subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        events = queue.SimpleQueue()
        reader = threading.Thread(target=read_status, args=(proc.stdout, events), daemon=True)
        reader.start()
        stack.callback(reader.join, 2)
        stack.callback(stop, proc)
        client = root / "profile/client" / f"onebot11_{ids[1]}.json"
        ready = False
        node = None
        # The flag only adds a precondition. The child must still receive interactive
        # consent itself; never infer consent from a flag or the existence of a file.
        passive = None
        private_outcome = probe.PRIVATE_UNCONFIRMED
        outcome = None
        deadline = time.monotonic() + 90
        messages = {"RECEIVE_ONLY": "只接收，不发送任何 QQ 消息。", "ONE_RESPONSE": "已确认，限一次固定收发。",
                    OneBotGate.CONNECTED: "OneBot 已连接，请指定测试人在群内 @机器人 联调。"}
        while time.monotonic() < deadline:
            try:
                marker = events.get(timeout=0.1 if node else 0.25)
                if marker == "CONFIRMATION_REJECTED":
                    raise SystemExit("确认内容不匹配，已取消，未启动扫码。")
                if marker in ("RECEIVE_ONLY", "ONE_RESPONSE") and passive is None:
                    passive = marker == "RECEIVE_ONLY"
                    if require_reply and passive:
                        raise SystemExit("未收到本人的回复确认，已取消，未启动扫码。")
                if marker == probe.RECEIVED:
                    outcome = marker
                elif marker in (probe.PRIVATE_CONFIRMED, probe.PRIVATE_UNCONFIRMED):
                    private_outcome = marker
                elif marker in (probe.CONFIRMED, probe.UNCONFIRMED):
                    outcome = f"{private_outcome}\n{marker}"
                if marker == probe.STOPPED:
                    print("本次直连检查已结束。" if node else "本次直连检查已结束。请断开客户端。", flush=True)
                    return outcome
                if marker == "联调超时。":
                    raise TimeoutError
                if node:
                    node.notify(marker)
                print(messages.get(marker, marker), flush=True)
            except queue.Empty:
                pass
            if node:
                node.tick()
            if proc.poll() is not None and events.empty():
                raise SystemExit("直连监听未完成，请核对确认内容、账号和 AstrBot 版本。")
            if not ready and passive is not None and client.is_file() and listening(port):
                ready = True
                deadline = time.monotonic() + probe.WINDOW + 5
                print(f"AstrBot 等待连接 ws://{HOST}:{port}/ws，10 分钟内有效。", flush=True)
                if launch_node:
                    from windows_napcat import NodeProbe

                    node = NodeProbe(stack, root / "runtime", client, port, ids, passive)
                else:
                    print(f"本次客户端配置（勿分享）：{client.parent}", flush=True)
        raise TimeoutError


if __name__ == "__main__":
    serve(Path.cwd() / "profile", int(sys.argv[1]), tuple(sys.argv[2:]))
