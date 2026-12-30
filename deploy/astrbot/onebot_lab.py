"""A short-lived OneBot session for one tester and a disposable AstrBot + web stack only."""

import asyncio
import json
import secrets
import tempfile
import time
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, WebSocketException

from astrbot_plugin_velora.club_gate import ClubGate
from astrbot_plugin_velora.probe import WINDOW, export_client
from windows_probe import check_ids, listener


class LabGate(ClubGate):
    def __init__(self, ids, token):
        check_ids(*ids)
        _, group, bot, sender = ids
        super().__init__(None, {"ws_reverse_token": token}, [group], bot, connected=True, tester=sender,
                         switches={"checkin": True, "balance": True, "invites": True})
        self.deadline = time.monotonic() + WINDOW
        self.acks = set()

    def acknowledged(self, action, ok):
        if ok:
            self.acks.add(action)


async def exchange(gate, client, bot):
    async def receive():
        async for raw in client:
            event = gate.decode(raw)
            if event is not None:
                await bot.send(json.dumps(event))

    async def reply():
        async for raw in bot:
            call = gate.outgoing(json.loads(raw))
            if call is None:
                raise PermissionError("拒绝了联调范围外的动作。")
            await client.send(json.dumps(call))

    tasks = [asyncio.create_task(receive()), asyncio.create_task(reply())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def lab_session(ids, transport, port, upstream_token, *, offline):
    token = secrets.token_urlsafe(32)
    gate = LabGate(ids, token)
    # Never take an upstream address or headers from the protocol client or from a URL in a profile.
    upstream = f"ws://127.0.0.1:{port}/ws"
    headers = {"Authorization": "Bearer " + upstream_token, "X-Self-ID": str(gate.bot), "X-Client-Role": "Universal"}
    failed = False

    async def handle(client):
        nonlocal failed
        if gate.connected:
            return
        gate.connected = True  # No reconnect or second session, even after a clean disconnect.
        try:
            # Explicit host & port also prevent following a redirect to a different origin.
            async with connect(upstream, host="127.0.0.1", port=port, additional_headers=headers,
                               proxy=None, open_timeout=4, close_timeout=1,
                               compression=None, max_size=65536) as bot:
                if not offline:
                    print("临时 AstrBot 已连接。仅指定测试人可在测试群 @小号 绑定，请自行核对实收。", flush=True)
                await exchange(gate, client, bot)
        except ConnectionClosed:
            pass
        except (OSError, ValueError, WebSocketException):
            failed = True

    with tempfile.TemporaryDirectory(prefix="velora-qq-session-") as tmp:
        async with listener(gate, handle, transport) as server:
            local_port = server.sockets[0].getsockname()[1]
            path = export_client(Path(tmp), gate.bot, local_port, token)
            async with asyncio.timeout(gate.deadline - time.monotonic()):
                await transport.connect(path, local_port, lab=True)
    if failed or not gate.connected:
        raise ConnectionError("临时 OneBot 认证或网站联调连接未完成。")
    if not {"send_private_msg", "send_group_msg"}.issubset(gate.acks):
        raise ConnectionError("未取得私聊与群回复两项成功回执。")
