"""Invoked by TestQQClubAstrBot against its ephemeral authenticated Go fixture."""

import asyncio
import json
import os
import re
import tempfile
from pathlib import Path

import aiohttp
from websockets.asyncio.client import connect

from astrbot_plugin_velora.velora import ClubClient, ClubError
from smoke import BOT, GROUP, USER, send, server


async def exchange(ws, command, *, fail_private=False, sender=USER, bot=BOT, group=GROUP):
    await send(ws, command, sender=sender, group=group, mention=bot, self_id=bot)
    private = None
    async with asyncio.timeout(10):
        while True:
            call = json.loads(await ws.recv())
            action, params = call["action"], call["params"]
            status, result = "ok", {"message_id": 50}
            if action == "get_group_member_info":
                assert params == {"user_id": bot, "group_id": group}
                result = {"user_id": bot, "card": "bot"}
            elif action == "send_private_msg":
                assert params["user_id"] == sender and "group_id" not in params and private is None
                private = params["message"][0]["data"]["text"]
                if fail_private:
                    status, result = "failed", None
            else:
                assert action == "send_group_msg" and params["group_id"] == group
                assert len(params["message"]) == 1
                public = params["message"][0]["data"]["text"]
                assert not any(v in public for v in ["12.3456", "VELORA_TEST", "绑定码：", "3.25", "register?", "账户余额"])
                if "$" in public:
                    assert command == "签到" and re.fullmatch(
                        r"签到成功，连续 [0-9]+ 天！今日获得 \$[0-9]+\.[0-9]{2}"
                        r"(?:（含连签奖励 \$[0-9]+\.[0-9]{2}）)?，已存入网站账户。", public)
            await ws.send(json.dumps(dict(status=status, retcode=0 if status == "ok" else 1, data=result, echo=call["echo"])))
            if action == "send_group_msg":
                return private, public


async def slow_private_receipt(ws, sender=USER, bot=BOT, group=GROUP):
    """Hold a private echo while the real adapter handles two group replies."""
    await send(ws, '余额', sender=sender, group=group, mention=bot, self_id=bot)
    async with asyncio.timeout(10):
        private = json.loads(await ws.recv())
    # Resolving our own @ must not involve any client-side profile lookup.
    assert private['action'] == 'send_private_msg' and private['params']['user_id'] == sender
    assert '账户余额 $' in private['params']['message'][0]['data']['text']
    start = asyncio.get_running_loop().time()
    async with asyncio.timeout(3):
        public = json.loads(await ws.recv())
    elapsed = asyncio.get_running_loop().time() - start
    assert public['action'] == 'send_group_msg' and public['params']['group_id'] == group
    segment, = public['params']['message']
    text = segment['data']['text']
    assert '确认中' in text and not any(v in text for v in ('余额', '$', str(sender), '已私聊', '失败'))
    assert private['echo'] != public['echo']
    await ws.send(json.dumps(dict(status='ok', retcode=0, data={'message_id': 51}, echo=public['echo'])))
    async with asyncio.timeout(3):
        other_private, help_text = await exchange(ws, '帮助', sender=sender, group=group, bot=bot)
    assert other_private is None and '签到' in help_text
    await ws.send(json.dumps(dict(status='ok', retcode=0, data={'message_id': 52}, echo=private['echo'])))
    # Neither a second private send nor another public announcement is needed.
    try:
        await asyncio.wait_for(ws.recv(), 0.25)
    except TimeoutError:
        return elapsed
    raise AssertionError('Unexpected replay after a delayed private receipt')


async def private_pairing(web, ws, url, sender=USER, bot=BOT, group=GROUP):
    async with web.post(url + "/pairing", json={"replace": False}) as response:
        assert response.status == 200 and response.headers["Cache-Control"] == "no-store"
        pairing = (await response.json())["data"]
    code = pairing["code"]
    assert re.fullmatch(r"[A-Z2-7]{4}(?:-[A-Z2-7]{4}){3}", code) and pairing["expires_in"] == 600
    async with web.get(url) as response:
        state = (await response.json())["data"]
        assert state["bot_id"] == str(bot) and not state["bound"] and code not in str(state)
        assert state["pairing"]["id"] == pairing["id"] and state["pairing"]["state"] == "pending"
    # Sending the correct command in the group must never redeem it or cause a group reply.
    await send(ws, "绑定码 " + code, sender=sender, group=group, mention=bot, self_id=bot)
    try:
        await asyncio.wait_for(ws.recv(), 0.25)
    except TimeoutError:
        pass
    else:
        raise AssertionError("A binding command in a group must not cause an action")
    async with web.get(url) as response:
        state = (await response.json())["data"]
        assert not state["bound"] and state["pairing"]["state"] == "pending"
    await send(ws, "绑定码 " + code, sender=sender, group=None, mention=None, self_id=bot)
    async with asyncio.timeout(10):
        call = json.loads(await ws.recv())
    assert call["action"] == "send_private_msg" and call["params"]["user_id"] == sender
    assert "group_id" not in call["params"] and "绑定成功" in str(call) and code not in str(call)
    # The website should already show success even without the optional private receipt.
    async with web.get(url) as response:
        state = (await response.json())["data"]
        assert state["bound"] and state["masked_qq"] == "****" + str(sender)[-4:]
        assert state["pairing"]["state"] == "linked" and state["pairing"]["id"] == pairing["id"]
        assert code not in str(state)
    await ws.send(json.dumps(dict(status="failed", retcode=1200, data=None, echo=call["echo"])))
    assert "已经签过" in (await exchange(ws, "签到", sender=sender, bot=bot, group=group))[1]


async def run(root, port, backend_port):
    token = (root / "onebot.token").read_text(encoding="ascii")
    headers = {"Authorization": "Bearer " + token, "X-Self-ID": str(BOT), "X-Client-Role": "Universal"}
    url = f"http://127.0.0.1:{backend_port}/api/v1/user/qq-binding"
    async with connect(f"ws://127.0.0.1:{port}/ws", additional_headers=headers, proxy=None) as ws, aiohttp.ClientSession() as web:
        private, public = await exchange(ws, "签到")
        assert private is None and "@我 发送「绑定」" in public and "QQ 绑定" in public
        private, public = await exchange(ws, "绑定", fail_private=True, sender=USER + 1)
        undelivered = re.search(r"绑定码：([A-Z2-7]{12})", private)[1]
        assert "私聊发送未确认" in public and "主动私聊" in public and "30 秒" in public and undelivered not in public
        private, public = await exchange(ws, " 绑定 ")
        code = re.search(r"绑定码：([A-Z2-7]{12})", private)[1]
        assert code not in public and "已私聊" in public
        payload = {"qq": str(USER), "code": code}
        async with web.post(url, json=payload) as response:
            assert response.status == 200
        async with web.post(url, json=payload) as response:
            assert response.status == 400
        assert "签到成功" in (await exchange(ws, "签到"))[1]
        assert "已经签过" in (await exchange(ws, "签到"))[1]
        async with web.get(url) as response:
            data = (await response.json())["data"]
            assert data["bound"] and data["checked_today"] and data["streak"] == 1
            assert data["masked_qq"] == "****0001"
        assert "12.3556" in (await exchange(ws, "我的余额"))[0]
        await slow_private_receipt(ws)
        assert "register?aff=VELORA_TEST" in (await exchange(ws, "邀请"))[0]
        assert "已邀请 8 人" in (await exchange(ws, "我的邀请"))[0]
        assert "私聊发送未确认" in (await exchange(ws, "余额", fail_private=True))[1]
        assert "确认解绑" in (await exchange(ws, "解绑"))[1]
        async with web.delete(url) as response:
            assert response.status == 200
        assert "请先" in (await exchange(ws, "余额"))[0]
        await private_pairing(web, ws, url)


if __name__ == "__main__":
    backend = {"QQ_CLUB_BOT_SECRET": os.environ.pop("QQ_CLUB_FIXTURE_SECRET"),
               "QQ_CLUB_BACKEND_PORT": os.environ.pop("QQ_CLUB_FIXTURE_PORT")}
    assert asyncio.run(ClubClient(backend).ready(str(BOT), str(GROUP)))
    try:
        asyncio.run(ClubClient(backend).ready(str(BOT + 1), str(GROUP)))
    except ClubError:
        pass
    else:
        raise AssertionError("The independent worker must reject a different bot ID before login")
    with tempfile.TemporaryDirectory() as tmp:
        profile = Path(tmp) / "profile"
        with server(profile, backend) as port:
            asyncio.run(run(profile, port, backend["QQ_CLUB_BACKEND_PORT"]))
    print("PASS: AstrBot + OneBot -> signed Go API, link, attendance, private account data, unlink")
