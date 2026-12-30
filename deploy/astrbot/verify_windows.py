"""Windows full-stack self-check with a disposable, authenticated PostgreSQL cluster."""

import asyncio
import json
import re
import secrets
import socket
import subprocess
import tempfile
from contextlib import contextmanager
from functools import partial
from pathlib import Path

import aiohttp
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from smoke import send
from verify_club import exchange, private_pairing, slow_private_receipt


@contextmanager
def fixture(parent, backend, env):
    # Ignore system services, PG* variables, psql startup files and the developer's backend config.
    pg = Path(env["PROGRAMFILES"]) / "PostgreSQL/18/bin"
    if not all((pg / exe).is_file() for exe in ("initdb.exe", "pg_ctl.exe", "psql.exe")):
        raise SystemExit("自检需要 Program Files 下的 PostgreSQL 18 工具，不会使用已有数据库。")
    with tempfile.TemporaryDirectory(dir=parent, prefix="qq-fixture-") as tmp:
        work = Path(tmp)
        data, cluster = work / "backend", work / "pg"
        data.mkdir()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        password = secrets.token_urlsafe(32)
        pwfile = work / "pw"
        pwfile.write_text(password + "\n", encoding="ascii")
        subprocess.run([pg / "initdb.exe", "-D", cluster, "--locale=C", "-E", "UTF8", "-U", "fixture",
                        "--auth=scram-sha-256", "--no-sync", "--pwfile", pwfile],
                       env=env, cwd=work, check=True, stdout=subprocess.DEVNULL)
        config = {
            "database": {"host": "127.0.0.1", "port": port, "user": "fixture", "dbname": "postgres",
                         "password": password, "sslmode": "disable", "max_open_conns": 12, "max_idle_conns": 4},
            "jwt": {"secret": secrets.token_urlsafe(48)},
            "server": {"host": "127.0.0.1", "mode": "release"},
            "pricing": {"fallback_file": str(backend / "resources/model-pricing/model_prices_and_context_window.json")},
        }
        (data / "config.yaml").write_text(json.dumps(config), encoding="utf-8")
        (data / ".installed").touch()

        def query(sql):
            return subprocess.run([pg / "psql.exe", "-X", "-w", "-At", "-h", "127.0.0.1", "-p", str(port),
                                   "-U", "fixture", "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-c", sql],
                                  cwd=work, check=True, stdout=subprocess.PIPE, encoding="utf-8",
                                  env={**env, "PGPASSWORD": password, "PGCLIENTENCODING": "UTF8"}).stdout.strip()

        def seed():
            sql = """INSERT INTO settings(key,value) VALUES ('registration_enabled','true'),
                     ('email_verify_enabled','false'),('affiliate_enabled','true'),('default_balance','12.3456')
                     ON CONFLICT(key) DO UPDATE SET value=excluded.value;
                     UPDATE daily_checkin_settings SET enabled=true, min_cents=4, max_cents=4, daily_budget_cents=100;"""
            query(sql)

            def toggle_checkin(enabled, min_recharge_cents=0):
                query(f"UPDATE daily_checkin_settings SET enabled={'true' if enabled else 'false'}, "
                      f"min_recharge_cents={int(min_recharge_cents)} WHERE id=1;")

            return toggle_checkin

        ctl = [pg / "pg_ctl.exe", "-D", cluster, "-w", "-t", "30"]
        subprocess.run([*ctl, "-l", work / "pg.log", "-o", f"-p {port} -h 127.0.0.1", "start"],
                       env=env, cwd=work, check=True)
        try:
            if Path(query("SHOW data_directory")).resolve() != cluster.resolve():
                raise SystemExit("数据库不是本次新建的临时实例，已停止自检。")
            yield work, data, seed
        finally:
            subprocess.run([*ctl, "-m", "fast", "stop"], env=env, cwd=work, check=True)


async def exercise_without_bot(base):
    """A fresh website user can sign in and earn credit with AstrBot stopped."""
    account = {"email": "website-only@example.com", "password": secrets.token_urlsafe(24)}
    async with aiohttp.ClientSession(trust_env=False, timeout=aiohttp.ClientTimeout(total=10)) as web:
        async with web.get(base + "/api/v1/settings/public") as response:
            assert response.status == 200 and (await response.json())["data"]["qq_club_enabled"] is True
        async with web.post(base + "/api/v1/auth/register", json=account, allow_redirects=False) as response:
            assert response.status == 200
        async with web.post(base + "/api/v1/auth/login", json=account, allow_redirects=False) as response:
            assert response.status == 200
            web.headers["Authorization"] = "Bearer " + (await response.json())["data"]["access_token"]
        async with web.get(base + "/api/v1/user/qq-binding") as response:
            assert response.status == 200 and not (await response.json())["data"]["bound"]
        async with web.post(base + "/api/v1/user/checkin") as response:
            assert response.status == 200 and (await response.json())["data"]["total_reward_cents"] == 4
    print("通过：单独停止临时 AstrBot 后，原网站仍可注册、登录、读取绑定状态和网页签到。", flush=True)


async def exercise(cfg, client, base, ws_url, *, restart_web=None, toggle_checkin=None):
    bot, group = int(cfg["bot"]), int(cfg["group"])
    sender = int(cfg["test_sender"])
    endpoint, = client["network"]["websocketClients"]
    assert endpoint["url"] == ws_url
    headers = {"Authorization": "Bearer " + endpoint["token"], "X-Client-Role": "Universal", "X-Self-ID": str(bot)}
    try:
        async with connect(ws_url, additional_headers=headers | {"X-Self-ID": str(bot + 1)}, proxy=None):
            raise AssertionError("非指定机器人不应获准连接")
    except InvalidStatus:
        pass
    async with (connect(ws_url, additional_headers=headers, proxy=None) as ws,
                aiohttp.ClientSession(trust_env=False, timeout=aiohttp.ClientTimeout(total=10)) as web):
        command = partial(exchange, ws, sender=sender, group=group, bot=bot)
        async with web.get(base + "/qq-binding") as response:
            assert response.status == 200 and "qq_club_enabled" in await response.text()
        await send(ws, "绑定", sender=sender, group=group + 1, mention=bot, self_id=bot)
        await send(ws, "绑定", sender=sender, group=group, mention=None, self_id=bot)
        await send(ws, "绑定", sender=bot, group=group, mention=bot, self_id=bot)
        outsider = next(n for n in (3200002, 3200003, 3200004) if n not in (bot, sender))
        await send(ws, "绑定", sender=outsider, group=group, mention=bot, self_id=bot)
        await send(ws, "绑定", sender=sender, group=None, mention=None, self_id=bot)
        try:
            await asyncio.wait_for(ws.recv(), 0.3)
        except TimeoutError:
            pass
        else:
            raise AssertionError("不应处理其他群、非测试人、未 @、机器人自身或私聊指令")
        assert "签到" in (await command("帮助"))[1]
        print("通过：模拟 OneBot 连接、群指令过滤与帮助。", flush=True)

        account = {"email": "qq-fixture@example.com", "password": secrets.token_urlsafe(24)}
        async with web.post(base + "/api/v1/auth/register", json=account, allow_redirects=False) as response:
            assert response.status == 200, "临时用户注册失败"
        async with web.post(base + "/api/v1/auth/login", json=account, allow_redirects=False) as response:
            assert response.status == 200, "临时用户登录失败"
            login = (await response.json())["data"]
            assert login["user"]["role"] == "user"
            assert login["user"]["balance"] == 12.3456, "临时账户未获得预设测试余额"
            web.headers["Authorization"] = "Bearer " + login["access_token"]
        url = base + "/api/v1/user/qq-binding"
        async with web.get(url) as response:
            status = (await response.json())["data"]
            assert status["group_id"] == str(group) and not status["bound"]
        checkin = base + "/api/v1/user/checkin"
        if toggle_checkin:
            await asyncio.to_thread(toggle_checkin, False)
            assert await command("签到") == (None, "签到功能暂未开启。")
            async with web.post(checkin) as response:
                assert response.status == 403 and (await response.json())["reason"] == "CHECKIN_DISABLED"
            await asyncio.to_thread(toggle_checkin, True)
            print("通过：不重启网站或机器人，开关同步生效。关闭时统一提示「签到功能暂未开启。」", flush=True)
        private, public = await command("签到", fail_private=True)
        assert private is None and "@我 发送「绑定」" in public and "QQ 绑定" in public
        assert "未绑定" not in public and str(sender) not in public
        print("通过：网站普通用户注册、登录，签到前的绑定指引不依赖私聊。", flush=True)

        private, public = await command("绑定")
        assert base + "/qq-binding" in private and "已私聊" in public
        code = re.search(r"绑定码：([A-Z2-7]{12})", private)[1]
        assert code not in public
        assert "30 秒" in (await command("绑定"))[0], "不应连续发放绑定码"
        if restart_web:
            # Keep the same WebSocket, website credentials and unconsumed Redis challenge.
            await asyncio.to_thread(restart_web)
            assert "签到" in (await command("帮助"))[1]
            print("通过：重启网站前后，同一 OneBot 连接仍可连续收发。", flush=True)
        payload = {"qq": str(sender), "code": code}
        async with web.post(url, json=payload, allow_redirects=False) as response:
            assert response.status == 200
        async with web.post(url, json=payload, allow_redirects=False) as response:
            assert response.status == 400 and (await response.json())["reason"] == "QQ_CODE_INVALID", "一次性绑定码不应可复用"
        print("通过：私聊取码、申请冷却、网站绑定、拒绝重复使用。", flush=True)
        if toggle_checkin:
            # The registration gift is not a recharge. Refusals must leave today available.
            await asyncio.to_thread(toggle_checkin, True, 500)
            async with web.get(checkin) as response:
                calendar = (await response.json())["data"]
                assert calendar["rules"]["min_recharge_cents"] == calendar["recharge_shortfall_cents"] == 500
            async with web.post(checkin) as response:
                assert response.status == 403 and (await response.json())["reason"] == "CHECKIN_RECHARGE_REQUIRED"
            assert await command("签到") == (None, "签到需满足累计充值条件，请到网站「每日签到」查看具体要求。")
            await asyncio.to_thread(toggle_checkin, True)
            print("通过：注册赠金不抵充值门槛，网站与模拟 QQ 同步拒绝且不公开个人金额。", flush=True)
        async with web.get(checkin) as response:
            calendar = (await response.json())["data"]
            assert calendar["rules"]["enabled"] and not calendar["checked_today"]
        assert "今日获得 $0.04" in (await command("签到"))[1]
        assert "已经签过" in (await command("签到"))[1]
        async with web.post(checkin) as response:
            receipt = (await response.json())["data"]
            assert receipt["already_checked_in"] and receipt["total_reward_cents"] == 0
        async with web.get(checkin) as response:
            calendar = (await response.json())["data"]
            assert calendar["total_cents"] == 4 and calendar["entries"][0]["source"] == "qq"
        async with web.get(url) as response:
            status = (await response.json())["data"]
            assert status["bound"] and status["checked_today"] and status["streak"] == 1
            assert status["masked_qq"] == "****" + str(sender)[-4:]
        print("通过：首次签到、同日去重，网站显示连续 1 天及脱敏 QQ。", flush=True)

        private, public = await command("我的余额")
        assert f"余额 ${login['user']['balance'] + 0.04:.4f}" in private and "已私聊" in public
        assert "私聊发送未确认" in (await command("余额", fail_private=True))[1]
        print("通过：签到余额增加 $0.04，网页和机器人同日共领一次，私聊余额与网站一致，私聊失败不在群里公开。", flush=True)

        elapsed = await slow_private_receipt(ws, sender, bot, group)
        print(f"通过：模拟私聊迟迟不回执，{elapsed:.2f} 秒后收到群提示；回执前仍能响应帮助，不重发。", flush=True)

        private, public = await command("我的邀请")
        link = re.search(re.escape(base + "/register?aff=") + r"([A-Za-z0-9_-]{4,32})\n", private)
        assert link and "已邀请 0 人" in private and "已私聊" in public
        # Register through the same public endpoint as the referral page, without the inviter's login.
        invitee = {"email": "qq-guest@example.com", "password": secrets.token_urlsafe(24), "aff_code": link[1]}
        async with aiohttp.ClientSession(trust_env=False, timeout=web.timeout) as guest:
            async with guest.post(base + "/api/v1/auth/register", json=invitee, allow_redirects=False) as response:
                assert response.status == 200, "受邀临时用户注册失败"
            async with guest.post(base + "/api/v1/auth/login", json=invitee, allow_redirects=False) as response:
                assert response.status == 200
                guest.headers["Authorization"] = "Bearer " + (await response.json())["data"]["access_token"]
            # An ordinary web user does not need a QQ link. Parallel clicks never double-credit.
            async def click():
                async with guest.post(checkin) as response:
                    assert response.status == 200
                    return (await response.json())["data"]["total_reward_cents"]
            assert sorted(await asyncio.gather(click(), click())) == [0, 4]
        private, public = await command("邀请")
        assert "可用返利 $0.00" in private and "累计返利 $0.00" in private
        assert "已邀请 1 人" in private and link[0] in private and "已私聊" in public
        print("通过：用私聊邀请链接中的邀请码注册另一临时用户，邀请人数从 0 变为 1。", flush=True)

        assert base + "/qq-binding" in (await command("解绑"))[1]
        async with web.get(url) as response:
            status = (await response.json())["data"]
            assert status["bound"] and status["checked_today"] and status["masked_qq"] == "****" + str(sender)[-4:]
        async with web.delete(url) as response:
            assert response.status == 200
        async with web.get(url) as response:
            assert not (await response.json())["data"]["bound"]
        assert "请先" in (await command("余额"))[0]
        assert "请先" in (await command("我的邀请"))[0]
        private, public = await command("绑定", fail_private=True)
        assert private and private not in public and code not in public
        assert "私聊发送未确认" in public and "主动私聊" in public and "30 秒" in public
        print("通过：群内只提示解绑入口，网站确认后无法再查余额和邀请。", flush=True)
        await private_pairing(web, ws, url, sender, bot, group)
        print("通过：网页生成指令、私聊自动绑定；机器人回信失败仍能在网站看到成功，签到不重复。", flush=True)

    if restart_web:
        # Reconnect to the existing listener. No new bot login or website startup.
        async with connect(ws_url, additional_headers=headers, proxy=None) as again:
            assert "签到" in (await exchange(again, "帮助", sender=sender, group=group, bot=bot))[1]
            print("通过：模拟 OneBot 断开后重新连接，在原监听端继续响应。", flush=True)
