"""Offline integration: real AstrBot, disposable OneBot events, no live QQ account."""

import asyncio
import json
import multiprocessing
import os
import socket
import sys
import tempfile
import time
from contextlib import contextmanager
from itertools import count
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

import start
from astrbot_plugin_velora.club_gate import ClubGate

BOT, GROUP, USER = 1200001, 2200001, 3200001
IDS = count(1)


def serve(root, port, backend=None, probe=False):
    # Do not allow tests to pick up a live backend from the parent environment.
    for key in ("QQ_CLUB_BOT_SECRET", "QQ_CLUB_BACKEND_PORT", "QQ_CLUB_GROUP_ID", "QQ_CLUB_LOCAL_WEB_PORT",
                "QQ_CLUB_TESTER_ID", "QQ_CLUB_BACKEND_SOCKET", "VELORA_DOCKER",
                "VELORA_PROBE_BOT", "VELORA_PROBE_SENDER"):
        os.environ.pop(key, None)
    if backend:
        os.environ.update(backend)
    os.environ["QQ_CLUB_BOT_ID"] = str(BOT)
    # Keep even the framework's startup output in the disposable test directory.
    with (root.parent / "startup.log").open("w", encoding="utf-8") as log:
        sys.stdout = sys.stderr = log
        sys.argv = ["start.py", "--group", str(GROUP), "--port", str(port)]
        if probe:
            # Never inspect or update the developer's own AstrBot profile in a test.
            start.DEFAULT_STATE = root.parent / "ordinary"
            tempfile.tempdir = str(root)
            os.environ["QQ_CLUB_GROUP_ID"] = str(GROUP + 1)
            sys.argv.extend(["--probe-bot", str(BOT), "--probe-sender", str(USER)])
        else:
            sys.argv.extend(["--state", str(root)])
        start.main()


@contextmanager
def server(root, backend=None, *, probe=False):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    proc = multiprocessing.get_context("spawn").Process(target=serve, args=(root, port, backend, probe))
    proc.start()
    try:
        # The upstream adapter can bind before the plugin installs its gate and
        # publishes the disposable client configuration. A TCP connect alone races both.
        marker = ('仅本机使用，勿分享。配置目录：' if probe else ClubGate.READY).encode()
        log_path = root.parent / 'startup.log'
        for _ in range(240):
            if not proc.is_alive():
                raise RuntimeError("AstrBot stopped during startup")
            if log_path.is_file() and marker in log_path.read_bytes():
                with socket.socket() as ping:
                    ping.settimeout(0.1)
                    if ping.connect_ex(("127.0.0.1", port)) == 0:
                        break
            time.sleep(0.15)
        else:
            raise TimeoutError("AstrBot startup timed out")
        yield port
    except Exception:
        if log_path.exists():
            log = log_path.read_text(encoding="utf-8-sig")
            print("\n".join(line for line in log.splitlines() if "[ERRO]" in line)[-900:])
        raise
    finally:
        proc.terminate()
        proc.join(12)
        if proc.is_alive():
            proc.kill()
            proc.join()


async def send(ws, text, *, group=GROUP, sender=USER, mention=BOT, self_id=BOT):
    parts = [{"type": "text", "data": {"text": text}}]
    if mention:
        parts.insert(0, {"type": "at", "data": {"qq": str(mention)}})
    msg = dict(time=int(time.time()), post_type="message", self_id=self_id, message_id=next(IDS),
               message_type="group" if group else "private", sub_type="normal" if group else "friend",
               user_id=sender, sender={"user_id": sender, "nickname": "demo"},
               message=parts, raw_message=text, font=0)
    if group:
        msg["group_id"] = group
    await ws.send(json.dumps(msg))


async def receive(ws, timeout=5):
    async with asyncio.timeout(timeout):
        while True:
            call = json.loads(await ws.recv())
            action, params = call["action"], call["params"]
            assert action in {"get_group_member_info", "send_group_msg"}, action
            data = {"user_id": BOT, "card": "demo"} if action == "get_group_member_info" else {"message_id": next(IDS)}
            await ws.send(json.dumps(dict(status="ok", retcode=0, data=data, echo=call["echo"])))
            if action == "send_group_msg":
                assert params["group_id"] == GROUP
                return params["message"][0]["data"]["text"]


async def exercise(root, port, *, restarted=False):
    token = (root / "onebot.token").read_text(encoding="ascii")
    cfg = json.loads((root / "data/cmd_config.json").read_text(encoding="utf-8-sig"))
    assert cfg["disable_metrics"] and cfg["disable_builtin_commands"]
    assert not cfg["provider_settings"]["enable"] and not cfg["dashboard"]["enable"]
    assert cfg["plugin_set"] == [start.PLUGIN] and not cfg["provider_sources"] and not cfg["provider"]
    assert not cfg["trace_enable"] and not cfg["t2i"]
    learning = cfg["provider_ltm_settings"]
    assert not learning["group_icl_enable"] and not learning["group_message_history_enable"]
    assert not learning["image_caption"] and not learning["active_reply"]["enable"]
    assert cfg["platform"][0]["ws_reverse_host"] == "127.0.0.1"
    headers = {"Authorization": "Bearer " + token, "X-Self-ID": str(BOT), "X-Client-Role": "Universal"}
    url = f"ws://127.0.0.1:{port}/ws"
    try:
        async with connect(url, additional_headers=headers | {"X-Self-ID": str(BOT + 1)}, proxy=None):
            raise AssertionError("Wrong bot connected to the business profile")
    except InvalidStatus:
        pass
    async with connect(url, additional_headers=headers, proxy=None) as ws:
        await send(ws, "帮助")
        help_text = await receive(ws)
        assert "签到" in help_text and ("邀请" in help_text) != restarted
        if not restarted:
            await send(ws, "签到")
            await send(ws, "签到")
            replies = [await receive(ws), await receive(ws)]
            assert sum("签到成功" in r for r in replies) == 1
            assert sum("已经签过" in r for r in replies) == 1
            await send(ws, "签到", sender=USER+1)
            assert "签到成功" in await receive(ws)
            await send(ws, "我的邀请")
            assert "https://velora-api.com/affiliate" in await receive(ws)
            await send(ws, "我的余额")
            assert "https://velora-api.com/dashboard" in await receive(ws)
        else:
            await send(ws, "签到")
            assert "已经签过" in await receive(ws)
            await send(ws, "邀请")
        await send(ws, "签到", group=GROUP+1)
        await send(ws, "签到", sender=BOT)
        await send(ws, "签到", mention=None)
        await send(ws, "签到", mention="all")
        await send(ws, "签到", mention=USER)
        await send(ws, "签到", mention=BOT+1, self_id=BOT+1)
        await send(ws, "签到", group=None, mention=None)
        await send(ws, "普通聊天")
        await send(ws, "联调")
        await send(ws, "绑定")
        await send(ws, "解绑")
        await send(ws, "/help")
        try:
            reply = await asyncio.wait_for(ws.recv(), 1.0)  # not even a member lookup
        except TimeoutError:
            return
        raise AssertionError(f"Unexpected reply: {reply!r}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "profile"
        with server(root) as port:
            asyncio.run(exercise(root, port))
        settings = root / "data/config/astrbot_plugin_velora_config.json"
        options = json.loads(settings.read_text(encoding="utf-8-sig"))
        options["invites"] = False
        settings.write_text(json.dumps(options), encoding="utf-8")
        with server(root) as port:
            asyncio.run(exercise(root, port, restarted=True))
    print("OK: AstrBot OneBot, filters, concurrency, restart persistence and feature switches")
