"""Velora group commands and a dedicated private website-pairing handler."""

import asyncio
import hmac
import os
import secrets
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from astrbot.api import AstrBotConfig
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.message_components import At, Plain
from astrbot.api.star import Context, Star

from .velora import ClubClient, ClubError, checkin_text, private_text, site_url

UNCONFIRMED = "暂未确认操作结果，请到 Velora「QQ 绑定」页面查看或稍后重试。"


class VeloraClub(Star):
    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config

    async def initialize(self):
        self.gate = None
        self.probe_bot = os.environ.get("VELORA_PROBE_BOT")
        if self.probe_bot:
            self.probe_sender = os.environ["VELORA_PROBE_SENDER"]
            return  # No backend client, offline attendance or business commands during a transport check.
        self.client = ClubClient()
        if self.client.enabled or self.config["checkin"] is not True:
            return
        self.checkin_lock = asyncio.Lock()
        self.salt = await self.get_kv_data("attendance_salt", None)
        if not self.salt:
            self.salt = secrets.token_hex(32)
            await self.put_kv_data("attendance_salt", self.salt)

    @filter.on_platform_loaded()
    async def install_transport_gate(self):
        if self.gate is not None:
            return
        groups = self.context.get_config()["platform_settings"]["id_whitelist"]
        platform = self.context.get_platform_inst("velora_qq")
        if self.probe_bot:
            from .probe import install

            group, = groups
            self.gate = install(platform, group, self.probe_bot, self.probe_sender,
                                receive_only=os.getenv("VELORA_PROBE_RECEIVE_ONLY") == "1")
        else:
            from .club_gate import ClubGate

            config = platform.config
            if config["ws_reverse_host"] != "127.0.0.1" or not config["ws_reverse_token"]:
                raise RuntimeError("Expected a protected loopback OneBot endpoint")
            client = platform.get_client()
            app = client.server_app
            self.gate = ClubGate(app.asgi_app, config, groups, os.getenv("QQ_CLUB_BOT_ID"),
                                 switches=self.config, connected=self.client.enabled, tester=os.getenv("QQ_CLUB_TESTER_ID"),
                                 pair=self.client.pair, send_action=client.call_action)
            # This one dedicated client only. The transport probe still uses the
            # unmodified adapter, and all real sends still pass the ASGI gate.
            client.call_action = self.gate.call_action
            app.asgi_app = self.gate
            if os.getenv('VELORA_DOCKER') == '1':
                Path('/tmp/velora-gate.ready').touch(mode=0o600)
            print(ClubGate.READY, flush=True)

    async def checkin(self, group: str, sender: str) -> str:
        # One record per participant per group, not a balance or rewards ledger.
        subject = f"{group}:{sender}".encode()
        key = hmac.digest(bytes.fromhex(self.salt), subject, "sha256").hex()
        async with self.checkin_lock:
            today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
            last = await self.get_kv_data(key, {})
            if last.get("date") == today.isoformat():
                return f"今天已经签过到啦，连续 {last['days']} 天。明天见！"
            yesterday = (today - timedelta(days=1)).isoformat()
            days = last["days"] + 1 if last.get("date") == yesterday else 1
            await self.put_kv_data(key, {"date": today.isoformat(), "days": days})
            return f"群签到成功，连续 {days} 天！本次仅记录活跃，不发放余额。"

    async def connected_reply(self, event: AstrMessageEvent, action: str) -> str:
        sender = event.get_sender_id()
        try:
            with self.gate.watch_delay('site'):
                data = await self.client.query(action, sender, event.get_group_id())
            if action == "checkin":
                return checkin_text(data)
            private = private_text(action, data)
        except ClubError as err:
            if err.reason == "QQ_BUSY":
                return "机器人暂时繁忙，请到 Velora 网站操作或稍后再试。"
            if action == "checkin":
                # A public how-to needs no private delivery. Never echo account state or a backend error.
                if err.reason == "CHECKIN_DISABLED":
                    return "签到功能暂未开启。"
                if err.reason == "CHECKIN_RECHARGE_REQUIRED":
                    return "签到需满足累计充值条件，请到网站「每日签到」查看具体要求。"
                if err.reason == "QQ_NOT_BOUND":
                    return "请先到 Velora「QQ 绑定」页完成绑定，再回来签到。也可在群里 @我 发送「绑定」获取备用码。"
                return UNCONFIRMED
            private = err.friendly()
        except Exception:
            # A timeout can follow a committed check-in. Never fall back to local KV.
            return UNCONFIRMED
        delivery = await self.gate.private_reply(int(sender), private)
        if delivery == 'busy':
            return '私聊通道繁忙，请到 Velora 网站操作或稍后再试。'
        if delivery == 'pending':
            if action == 'challenge':
                return '私聊还在确认中，请稍后查看 QQ，或到网站「QQ 绑定」页生成绑定指令。不要把码发到群里。'
            return '私聊还在确认中，请稍后查看 QQ，也可以登录 Velora 网站查看。'
        if delivery != 'confirmed':
            if action == "challenge":
                return "私聊发送未确认。请打开 Velora「QQ 绑定」页，如有「生成绑定指令」，可主动私聊我。备用码间隔 30 秒可重试。不要把码发到群里。"
            return "私聊发送未确认。请先查看 QQ 消息，也可以登录 Velora 查看。个人信息不会发到群里。"
        return "已私聊发送，请查看 QQ 消息。"

    async def send_probe_private(self, event: AstrMessageEvent, text: str) -> bool:
        try:
            async with asyncio.timeout(8):
                result = await event.bot.call_action(
                    action="send_private_msg", self_id=int(event.get_self_id()), user_id=int(event.get_sender_id()),
                    message=[{"type": "text", "data": {"text": text}}],
                )
            return isinstance(result, dict) and bool(result.get("message_id"))
        except Exception:
            return False

    @filter.platform_adapter_type(filter.PlatformAdapterType.AIOCQHTTP)
    @filter.event_message_type(filter.EventMessageType.GROUP_MESSAGE)
    @filter.regex(r"^(联调|帮助|绑定|解绑|签到|邀请|我的邀请|余额|我的余额)$")
    async def club(self, event: AstrMessageEvent):
        if self.gate is None or str(self.gate.bot) != event.get_self_id():
            return
        group, sender = event.get_group_id(), event.get_sender_id()
        allowed = self.context.get_config()["platform_settings"]["id_whitelist"]
        if not group or group not in allowed or not sender.isdecimal() or sender == event.get_self_id():
            return
        # Require an explicit @bot, not @all, a quote or forwarded content.
        parts = event.get_messages()
        mentions = [str(p.qq) for p in parts if isinstance(p, At)]
        if mentions != [event.get_self_id()] or not all(isinstance(p, (At, Plain)) for p in parts):
            return

        command = event.get_message_str().strip()
        if self.probe_bot:
            if (not self.gate.used or command != "联调"
                    or self.probe_bot != event.get_self_id() or sender != self.probe_sender):
                return
            from .probe import FAILURE, PRIVATE, SUCCESS

            text = SUCCESS if await self.send_probe_private(event, PRIVATE) else FAILURE
        elif command == "联调":
            return
        elif command == "帮助":
            lines = ["Velora 群助手 · 请 @我 并发送"]
            if self.client.enabled:
                lines.append("绑定 · 推荐先打开网站「QQ 绑定」页，也可在群里 @我 获取备用码")
            if self.client.enabled or self.config["checkin"] is True:
                lines.append("签到 · 绑定后与网站每日签到共用一次，奖励以网站设置为准" if self.client.enabled else "签到 · 记录连续活跃天数")
            if self.config["invites"] is True:
                lines.append("邀请 · 获取邀请链接和记录")
            if self.config["balance"] is True:
                lines.append("我的余额 · 私聊查询" if self.client.enabled else "我的余额 · 前往个人仪表盘")
            text = "\n".join(lines) if len(lines) > 1 else "群助手当前没有开放的功能。"
        elif self.client.enabled:
            if command == "解绑":
                text = "请登录自己的 Velora 账户，在 QQ 绑定页确认解绑：\n" + site_url("/qq-binding")
            elif command == "绑定":
                text = await self.connected_reply(event, "challenge")
            elif command == "签到":
                text = await self.connected_reply(event, "checkin")
            elif command in {"邀请", "我的邀请"} and self.config["invites"] is True:
                text = await self.connected_reply(event, "affiliate")
            elif command in {"余额", "我的余额"} and self.config["balance"] is True:
                text = await self.connected_reply(event, "balance")
            else:
                return
        elif command == "签到" and self.config["checkin"] is True:
            text = await self.checkin(group, sender)
        elif command in {"邀请", "我的邀请"} and self.config["invites"] is True:
            text = "登录后查看邀请记录、获取你的专属邀请链接：\n" + site_url("/affiliate")
        elif command in {"余额", "我的余额"} and self.config["balance"] is True:
            text = "余额仅本人可见，请登录 Velora 查看：\n" + site_url("/dashboard")
        else:
            return
        yield event.plain_result(text)
