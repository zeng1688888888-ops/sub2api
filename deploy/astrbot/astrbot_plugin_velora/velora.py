"""The archive's Sub2 wire format, limited to a single local Velora backend."""

import hmac
import json
import os
import re
import secrets
import time
from decimal import Decimal
from urllib.parse import quote

import aiohttp

BACKEND_SOCKET = '/run/velora-qq/backend.sock'


def site_url(path: str) -> str:
    # A local test binding must not send the user to the production website.
    port = os.getenv("QQ_CLUB_LOCAL_WEB_PORT", "")
    if not port:
        return "https://velora-api.com" + path
    if not re.fullmatch(r"[0-9]{1,5}", port) or not 1024 <= int(port) <= 65535:
        raise ValueError("Invalid QQ_CLUB_LOCAL_WEB_PORT")
    return f"http://127.0.0.1:{int(port)}{path}\n（仅限启动项目的电脑）"


class ClubClient:
    def __init__(self, settings=None):
        settings = os.environ if settings is None else settings
        self.secret = settings.get("QQ_CLUB_BOT_SECRET", "").encode("ascii")
        port = settings.get("QQ_CLUB_BACKEND_PORT", "")
        self.socket = settings.get('QQ_CLUB_BACKEND_SOCKET', '')
        self.enabled = bool(port or self.secret or self.socket)
        self.in_flight = 0
        self.pause_until = 0.0
        if self.enabled:
            if not re.fullmatch(rb"[A-Za-z0-9_-]{32,128}", self.secret):
                raise ValueError("QQ_CLUB_BOT_SECRET must be a dedicated base64url secret")
            if self.socket:
                if self.socket != BACKEND_SOCKET or port:
                    raise ValueError('Expected only the private Velora bot socket')
                self.base = 'http://127.0.0.1'  # HTTP authority only; no TCP fallback.
            elif not port.isdecimal() or not 1 <= int(port) <= 65535:
                raise ValueError("Set QQ_CLUB_BACKEND_PORT to the local Velora HTTP port")
            else:
                self.base = f"http://127.0.0.1:{int(port)}"

    async def ready(self, bot: str, group: str) -> bool:
        data = await self.query("status", bot, group, bot=bot)
        return isinstance(data, dict) and data.get("ready") is True

    async def pair(self, sender: str, group: str, bot: str, code: str) -> str:
        try:
            data = await self.query("pair", sender, group, bot=bot, code=code)
            return "linked" if data.get("bound") is True else "unknown"
        except ClubError as err:
            return {"QQ_CODE_INVALID": "invalid", "QQ_ALREADY_BOUND": "conflict", "QQ_WAIT": "wait"}.get(err.reason, "unknown")

    async def query(self, action: str, sender: str, group: str, *, bot=None, code=None) -> dict:
        if not self.enabled or action not in {"challenge", "pair", "status", "balance", "affiliate", "checkin"}:
            raise ValueError("Unexpected Velora action")
        # Group and private commands share this event-loop client. Shed excess
        # work instead of queueing it, and never replay a possibly committed POST.
        if self.in_flight >= 2 or time.monotonic() < self.pause_until:
            raise ClubError("QQ_BUSY")
        self.in_flight += 1
        try:
            return await self._post(action, sender, group, bot, code)
        except (aiohttp.ClientError, OSError, ValueError, KeyError):
            self.pause_until = time.monotonic() + 10
            raise
        finally:
            self.in_flight -= 1

    async def _post(self, action, sender, group, bot, code):
        path = "/api/v1/bot/" + action
        fields = {"group_id": group, "provider_subject": sender}
        if action == "pair":
            fields.update(bot_id=bot, code=code)
        elif action == "status" and bot:
            fields.update(bot_id=bot)
        body = json.dumps(fields, separators=(",", ":")).encode()
        ts = str(int(time.time()))
        nonce = secrets.token_urlsafe(32)
        signed = f"{ts}\n{nonce}\nPOST\n{path}\n".encode() + body
        headers = {
            "Content-Type": "application/json",
            "X-Sub2-Bot-Timestamp": ts,
            "X-Sub2-Bot-Nonce": nonce,
            "X-Sub2-Provider-Subject": sender,
            "X-Sub2-Group-Id": group,
            "X-Sub2-Bot-Signature": hmac.digest(self.secret, signed, "sha256").hex(),
        }
        connector = aiohttp.UnixConnector(path=self.socket) if self.socket else None
        async with aiohttp.ClientSession(connector=connector, trust_env=False, timeout=aiohttp.ClientTimeout(total=5)) as client:
            async with client.post(self.base + path, data=body, headers=headers, allow_redirects=False) as r:
                if r.status >= 500 or r.status == 401:
                    self.pause_until = time.monotonic() + 10
                    raise ClubError(None)
                payload = await r.json()
                if not isinstance(payload, dict):
                    raise ValueError("Invalid Velora response")
                if r.status == 429 and payload.get("reason") == "QQ_BUSY":
                    self.pause_until = time.monotonic() + 1
                if r.status != 200 or payload.get("code") != 0:
                    raise ClubError(payload.get("reason"))
                return payload["data"]


class ClubError(Exception):
    def __init__(self, reason):
        self.reason = reason if isinstance(reason, str) else None
        super().__init__(self.reason)

    def friendly(self):
        # Never pass through raw backend errors to QQ.
        return {
            "QQ_NOT_BOUND": "请先登录 Velora，打开「QQ 绑定」按网页指引操作。",
            "QQ_ALREADY_BOUND": "这个 QQ 已有绑定。请登录原账户，在「QQ 绑定」页面管理或更换。",
            "QQ_WAIT": "申请绑定码需间隔 30 秒。若没收到，请稍后在群里 @我 发送「绑定」。",
            "QQ_INVITES_DISABLED": "站点暂未开启邀请返利。",
        }.get(self.reason, "暂时无法查询，请稍后再试。")


def checkin_text(data: dict) -> str:
    """Allow only the earned amount and streak in group chat, never account totals."""
    streak = int(data["streak"])
    if data["already_checked_in"]:
        return f"今天已经签过到啦，连续 {streak} 天！"
    total, bonus = int(data["total_reward_cents"]), int(data.get("bonus_cents", 0))
    if not 0 <= bonus <= total <= 2_000_000:
        raise ValueError("Invalid check-in reward")
    text = f"签到成功，连续 {streak} 天！"
    if total:
        text += f"今日获得 ${total // 100}.{total % 100:02d}"
        if bonus:
            text += f"（含连签奖励 ${bonus // 100}.{bonus % 100:02d}）"
        text += "，已存入网站账户。"
    if data.get("limited"):
        text += "奖励已达上限，签到照常记录。"
    return text


def private_text(action: str, data: dict) -> str:
    if action == "challenge":
        code = data["code"]
        if not re.fullmatch(r"[A-Z2-7]{12}", code):
            raise ValueError("Invalid challenge")
        return (f"Velora QQ 绑定码：{code}\n5 分钟内有效。登录本人的 Velora 账户，在「QQ 绑定」页填写 QQ 号和此备用码。如未看到表单，请展开「其他方式」。"
                f"\n不要把验证码发给他人或发到群里。\n{site_url('/qq-binding')}")
    if action == "balance":
        amount = Decimal(str(data["balance"]))
        if not amount.is_finite():
            raise ValueError("Invalid amount")
        return f"Velora · 当前账户余额 ${amount:.4f}"
    if action == "affiliate":
        code = data["aff_code"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{4,32}", code):
            raise ValueError("Invalid invitation code")
        return (f"Velora · 已邀请 {int(data['invited_count'])} 人\n"
                f"可用返利 ${Decimal(str(data['available_quota'])):.2f} · 累计返利 ${Decimal(str(data['history_quota'])):.2f}\n"
                f"专属邀请链接：{site_url('/register?aff=' + quote(code))}")
    raise ValueError("Private action not supported")
