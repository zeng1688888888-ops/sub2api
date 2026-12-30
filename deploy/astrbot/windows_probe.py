"""Portable Windows OneBot acceptance check. Never starts a QQ client or loads a business plugin."""

import argparse
import asyncio
import json
import logging
import os
import secrets
import sys
import tempfile
import time
from pathlib import Path

from local_guards import QQ_NUMBER, local_only, no_external_programs
from astrbot_plugin_velora.probe import FAILURE, PRIVATE, SUCCESS, ProbeGate, export_client


def check_ids(official, group, bot, sender, *, confirmed_probe=None):
    if not all(isinstance(n, str) and QQ_NUMBER.fullmatch(n) for n in (official, group, bot, sender)):
        raise ValueError("群号和 QQ 号只能是 5–12 位数字。")
    if bot == sender:
        raise ValueError("机器人和测试人必须是不同的账号。")
    if confirmed_probe is not None and (official != group or confirmed_probe != (group, bot, sender)):
        raise ValueError("本次收发确认与配置的群或账号不一致。")
    if official == group and confirmed_probe is None:
        raise ValueError("不能在受保护的配置群中测试，请使用独立测试群。")


async def send_fixed(ws, gate, *, private, text):
    seq = secrets.randbits(48)
    params = {"user_id": gate.sender} if private else {"group_id": gate.group}
    params["message"] = [{"type": "text", "data": {"text": text}}]
    action = "send_private_msg" if private else "send_group_msg"
    call = gate.outgoing({"action": action, "params": params, "echo": {"seq": seq}})
    if call is None:
        return False
    try:
        async with asyncio.timeout(8):
            await ws.send(json.dumps(call))
            while True:
                reply = gate.decode(await ws.recv())
                if reply and reply.get("echo") == call["echo"]:
                    return reply["status"] == "ok"
    except TimeoutError:
        gate.pending.pop(seq, None)
        return False


def listener(gate, handle, transport=None):
    from websockets.asyncio.server import serve

    def handshake(conn, request):
        # A copied temporary token must not bypass the Docker admission checks via localhost.
        if transport is not None and (not transport.peer or conn.remote_address != transport.peer):
            return conn.respond(403, "Forbidden")
        headers = {}
        for name in ("authorization", "x-self-id", "x-client-role"):
            values = request.headers.get_all(name)
            if len(values) != 1 or not values[0].isascii():
                return conn.respond(403, "Forbidden")
            headers[name.encode()] = values[0].encode()
        if request.path != "/ws" or not gate.accepts(headers):
            return conn.respond(403, "Forbidden")

    return serve(handle, "127.0.0.1", 0, process_request=handshake, origins=[None],
                 compression=None, max_size=16384, max_queue=4, close_timeout=1)


async def run_once(official, group, bot, sender, *, simulate=None, transport=None, confirmed_probe=None):
    from websockets.exceptions import ConnectionClosed

    # No same-group exception for the portable listener or simulated clients.
    if confirmed_probe is not None and (transport is None or transport.offline or simulate is not None):
        raise ValueError("只有隔离收发通道可使用本次配置群确认。")
    check_ids(official, group, bot, sender, confirmed_probe=confirmed_probe)
    token = secrets.token_urlsafe(32)
    gate = ProbeGate(None, {"ws_reverse_token": token}, group, bot, sender)
    result = [False, False]

    async def handle(ws):
        if gate.connected or gate.used:
            return
        gate.connected = True
        try:
            if simulate is None and (transport is None or not transport.offline):
                print("测试端已连接。请指定测试人在测试群中 @机器人 联调。", flush=True)
            async for raw in ws:
                if gate.decode(raw) is None:
                    continue
                result[0] = await send_fixed(ws, gate, private=True, text=PRIVATE)
                result[1] = await send_fixed(ws, gate, private=False, text=SUCCESS if result[0] else FAILURE)
                return
        except ConnectionClosed:
            pass
        finally:
            gate.connected = False
            if gate.used:
                gate.finished.set()

    # Bind first. The client must never receive a token for a port owned by another application.
    with tempfile.TemporaryDirectory(prefix="velora-qq-check-") as temp:
        async with listener(gate, handle, transport) as server:
            port = server.sockets[0].getsockname()[1]
            path = export_client(Path(temp), gate.bot, port, token)
            async with asyncio.timeout(gate.deadline - time.monotonic()):
                if transport is not None:
                    # The Windows Docker bridge owns one connection, never a second attempt.
                    await transport.connect(path, port)
                    if not gate.used:
                        raise ConnectionError("测试通道已关闭，未收到指定的联调指令。")
                elif simulate is None:
                    print(f"本次配置目录（仅限测试机，勿分享）：{path.parent}\n"
                          "请使用经过核实的独立客户端。等待连接，10 分钟内限一次；Ctrl+C 取消。", flush=True)
                else:
                    await simulate(path)
                await gate.finished.wait()
    return tuple(result)


async def self_test():
    from websockets.asyncio.client import connect

    official, group, bot, sender = "2200002", "2200001", "1200001", "3200001"

    async def fake_client(path):
        cfg = json.loads(path.read_text(encoding="utf-8"))
        client, = cfg["network"]["websocketClients"]
        headers = {"Authorization": "Bearer " + client["token"], "X-Self-ID": bot, "X-Client-Role": "Universal"}
        event = {"post_type": "message", "message_type": "group", "sub_type": "normal", "time": int(time.time()),
                 "self_id": int(bot), "user_id": int(sender), "sender": {"user_id": int(sender)},
                 "group_id": int(group), "message_id": 7, "message": [{"type": "at", "data": {"qq": bot}},
                 {"type": "text", "data": {"text": " 联调"}}]}
        async with connect(client["url"], additional_headers=headers, proxy=None) as ws:
            await ws.send(json.dumps(event | {"group_id": int(official)}))
            try:
                await asyncio.wait_for(ws.recv(), 0.2)
            except TimeoutError:
                pass
            else:
                raise RuntimeError("官方群保护未生效")
            await ws.send(json.dumps(event))
            for action, target, text in (("send_private_msg", {"user_id": int(sender)}, PRIVATE),
                                         ("send_group_msg", {"group_id": int(group)}, SUCCESS if delivered else FAILURE)):
                call = json.loads(await ws.recv())
                target["message"] = [{"type": "text", "data": {"text": text}}]
                if call["action"] != action or call["params"] != target:
                    raise RuntimeError("回执内容或接收人不正确")
                ok = delivered or action == "send_group_msg"
                await ws.send(json.dumps({"status": "ok" if ok else "failed", "retcode": 0 if ok else 1,
                                          "data": {"message_id": 8} if ok else None, "echo": call["echo"]}))
            await ws.wait_closed()

    print("离线自检：仅在本机模拟收发，不会登录 QQ 或联系真实用户。")
    for delivered in (True, False):
        async with asyncio.timeout(10):
            if await run_once(official, group, bot, sender, simulate=fake_client) != (delivered, True):
                raise RuntimeError("回执自检失败")
    print("自检通过：官方群保护、模拟私聊成功/失败、固定群回复。没有连接真实 QQ。")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--probe", action="store_true", help="wait for one explicitly authorized test message")
    args = parser.parse_args()
    sys.addaudithook(local_only)
    sys.addaudithook(no_external_programs)
    logging.getLogger("websockets").setLevel(logging.CRITICAL + 1)
    if not args.probe:
        asyncio.run(self_test())
        return
    if any(os.getenv(k) for k in ("QQ_CLUB_BOT_SECRET", "QQ_CLUB_BACKEND_PORT", "QQ_CLUB_GROUP_ID", "QQ_CLUB_BOT_ID")) or (
        Path.home() / ".velora-astrbot"
    ).exists():
        raise SystemExit("发现常规实例或业务配置。请使用干净的独立 Windows 测试环境。")
    print("仅在隔离测试机使用。此工具不会启动或验证 NapCat。请勿输入密码、验证码或密钥。")
    ids = [input(label + "：").strip() for label in ("受保护的官方群号", "独立测试群号", "专用机器人 QQ 号", "测试人 QQ 号")]
    try:
        private, public = asyncio.run(run_once(*ids))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    except TimeoutError:
        raise SystemExit("联调超时，已停止监听。") from None
    if not (private and public):
        print("私聊回执：" + ("成功" if private else "未确认") + "；群回复回执：" + ("成功" if public else "未确认"))
        raise SystemExit("未收到全部成功回执，请核对 QQ 实收，勿重复发送。已停止监听。")
    print("客户端已确认私聊和群回复，已停止监听。请在 QQ 中核对两条消息是否实际到达。")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("已取消。") from None
