"""Allow listed group commands and narrowly scoped private website pairings."""

import asyncio
import os
import re
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from .onebot import OneBotGate


class ClubGate(OneBotGate):
    GROUP_WAIT = 1.0
    RECEIPT_TIMEOUT = 20.0
    MAX_PRIVATE_SENDS = 16
    READY = "Velora OneBot policy installed"
    DISCONNECTED = "本机 OneBot 客户端已断开。"
    COMMAND = "已收到指定测试人的群指令。"
    PRIVATE_PENDING = "私聊仍在等回执，已继续处理群回复。"
    SLOW_STEPS = {
        'site': '网站请求已等待 1 秒。',
        'send_group_msg': '群回复已等待客户端确认 1 秒。',
    }
    PAIR_RECEIVED = "已收到指定测试人的私聊绑定指令。"
    PAIR_LINKED = "网站已确认绑定。"
    PAIR_FAILED = "绑定未确认，请在网页查看结果。"
    PAIR_REPLIES = {
        "linked": "QQ 绑定成功！请回 Velora「QQ 绑定」页查看，也可以在群里 @我 签到。",
        "invalid": "指令无效、已使用或已过期，请回 Velora「QQ 绑定」页查看结果。",
        "conflict": "这个 QQ 已有绑定。请到 Velora「QQ 绑定」页查看，或使用尚未绑定的 QQ。",
        "wait": "操作过于频繁，请稍后再试。",
        "unknown": "暂未确认结果，请回 Velora「QQ 绑定」页查看。",
    }
    RECEIPTS = {
        ("send_group_msg", True): "客户端已确认群回复。",
        ("send_group_msg", False): "客户端未确认群回复。",
        ("send_private_msg", True): "客户端已确认私聊。",
        ("send_private_msg", False): "客户端未确认私聊。",
    }
    PRIVATE_FAILURES = {
        "lookup": "私聊失败：客户端无法获取收件人信息。",
        "timeout": "私聊确认超时，请先核对 QQ 是否收到。",
        "invalid_id": "私聊回执缺少有效消息编号。",
        "send": "私聊失败：QQ 客户端未接受发送请求。",
        "1200": "私聊动作执行失败（1200）。",
        "1400": "私聊请求参数未通过检查（1400）。",
    }

    def __init__(self, app, config, groups, bot, *, switches, connected, tester=None, pair=None, send_action=None):
        super().__init__(app, config, groups, bot)
        if tester is not None and (not isinstance(tester, str) or not re.fullmatch(r"[1-9][0-9]{4,11}", tester)
                                   or not self.bot or int(tester) == self.bot):
            raise ValueError("Invalid dedicated tester account")
        self.tester = int(tester) if tester is not None else None
        self.recent = {}
        self.commands = {"帮助"}
        if connected:
            self.commands.update(("绑定", "解绑"))
        if connected or switches["checkin"] is True:  # Online: the website alone decides eligibility.
            self.commands.add("签到")
        if switches["balance"] is True:
            self.commands.update(("余额", "我的余额"))
        if switches["invites"] is True:
            self.commands.update(("邀请", "我的邀请"))
        self.private_enabled = connected
        self.pair = pair if connected and bot and len(self.groups) == 1 and send_action else None
        self.send_action = send_action
        self.private_sends = set()
        self.delay_notices = set()
        self._sending = ContextVar('velora_onebot_sending', default=None)
        self.pair_tasks = {}
        self.pair_replies = {}

    @contextmanager
    def watch_delay(self, step):
        # Only fixed, stage-specific notices for the local tester. Never log a
        # request, user ID or message, and don't carry a notice across reconnects.
        if self.tester is None or step not in self.SLOW_STEPS:
            yield
            return
        timer = asyncio.get_running_loop().call_later(
            self.GROUP_WAIT, lambda: print(self.SLOW_STEPS[step], flush=True))
        self.delay_notices.add(timer)
        try:
            yield
        finally:
            timer.cancel()
            self.delay_notices.discard(timer)

    async def call_action(self, action, **params):
        if not self.connected or self.expired():
            raise ConnectionError('OneBot is not connected')
        if action == 'get_group_member_info':
            # The adapter resolves every @ before it dispatches the command. The
            # only allowed @ is our own authenticated bot. We already replace its
            # display name with this constant; no QQ profile request is needed.
            group = params.get('group_id')
            if (type(group) is not int or group not in self.groups or type(params.get('user_id')) is not int
                    or params['user_id'] != self.bot
                    or str(params.get('self_id')) != str(self.bot) or not self.permit_action(action, group, None)):
                raise PermissionError('Only an authorised self mention may be resolved')
            return {'user_id': self.bot, 'card': 'bot'}
        if action not in ('send_private_msg', 'send_group_msg'):
            raise PermissionError('Unexpected OneBot action')
        # aiocqhttp sends the frame and then awaits its echo. Associate the seq
        # with this call, not with a user (multiple sends may overlap).
        sent = []
        token = self._sending.set(sent)
        try:
            async with asyncio.timeout(self.RECEIPT_TIMEOUT):
                with self.watch_delay(action):
                    return await self.send_action(action=action, **params)
        except TimeoutError:
            # receipt() can have consumed the echo just before the adapter's
            # await times out. Never report both that result and a timeout.
            if not sent or any(seq in self.pending for seq in sent):
                if action == 'send_private_msg':
                    self.private_failed(None)
                else:
                    self.acknowledged(action, False)
            raise
        finally:
            self._sending.reset(token)
            for seq in sent:
                self.pending.pop(seq, None)  # no orphaned slot or duplicate late timeout

    def outgoing(self, call):
        sent = self._sending.get()
        # On the installed adapter only a tracked call may emit a frame. An
        # unexpected adapter path must not leave unbounded or untracked echoes.
        if self.send_action is not None and (sent is None or sent):
            return None
        clean = super().outgoing(call)
        if clean and sent is not None:
            sent.append(clean['echo']['seq'])
        return clean

    async def private_reply(self, user, text):
        """Submit once. Slow QQ receipts must not keep the group waiting."""
        if not self.connected or not self.send_action:
            return 'unconfirmed'
        if len(self.private_sends) >= self.MAX_PRIVATE_SENDS:
            return 'busy'

        async def deliver():
            try:
                result = await self.call_action(action='send_private_msg', self_id=self.bot, user_id=user,
                                                message=[{'type': 'text', 'data': {'text': text}}])
                if isinstance(result, dict) and type(result.get('message_id')) is int and result['message_id']:
                    return 'confirmed'
            except Exception:
                pass  # Never forward a transport error or retry an uncertain delivery.
            return 'unconfirmed'

        task = asyncio.create_task(deliver())
        self.private_sends.add(task)
        task.add_done_callback(self.private_sends.discard)
        done, _ = await asyncio.wait({task}, timeout=self.GROUP_WAIT)
        if done:
            return task.result() if not task.cancelled() else 'unconfirmed'
        if self.tester is not None:
            print(self.PRIVATE_PENDING, flush=True)
        return 'pending'

    def incoming(self, payload):
        if isinstance(payload, dict) and payload.get("post_type") == "message" and payload.get("message_type") == "private":
            # Never pass private message text (including codes) into AstrBot's general event pipeline.
            if self.pair and self.connected and not self.expired():
                self.accept_pair(payload)
            return None
        return super().incoming(payload)

    def accept_pair(self, payload):
        match payload:
            case {"self_id": int(bot), "user_id": int(user), "sender": {"user_id": int(sender)},
                  "sub_type": "friend" | "group", "time": int(stamp), "message_id": int(mid),
                  "message": [{"type": "text", "data": {"text": str(text)}}]}:
                if (bot != self.bot or user == bot or user != sender or not 10000 <= user < 10**12
                        or isinstance(mid, bool) or abs(int(time.time()) - stamp) > 60
                        or (self.tester is not None and user != self.tester)):
                    return
            case _:
                return
        group, = self.groups
        # Friend events can include a zero/null placeholder instead of omitting group_id.
        # Temporary group chats must identify the configured group.
        source = payload.get("group_id")
        if source is not None and type(source) is not int:
            return
        if source != group and (payload["sub_type"] == "group" or source not in (None, 0)):
            return
        match = re.fullmatch(r"绑定码 ([A-Z2-7]{4}(?:-[A-Z2-7]{4}){3})", text.strip())
        if not match or user in self.pair_tasks or len(self.pair_tasks) >= 16:
            return
        if not self.remember((None, user, mid), user, set()):
            return
        if self.tester is not None:
            print(self.PAIR_RECEIVED, flush=True)
        # Keep receiving OneBot receipts while the local API call is in flight.
        task = asyncio.create_task(self.complete_pair(user, group, match[1]))
        self.pair_tasks[user] = task

    async def complete_pair(self, user, group, code):
        try:
            try:
                with self.watch_delay('site'):
                    outcome = await self.pair(str(user), str(group), str(self.bot), code)
            except Exception:
                outcome = "unknown"
            if not self.connected or self.pair_tasks.get(user) is not asyncio.current_task():
                return
            if self.tester is not None:
                print(self.PAIR_LINKED if outcome == "linked" else self.PAIR_FAILED, flush=True)
            text = self.PAIR_REPLIES.get(outcome, self.PAIR_REPLIES["unknown"])
            self.pair_replies[user] = text
            # This acknowledgement is optional. Delivery must not decide the website binding.
            try:
                await self.call_action(action="send_private_msg", self_id=self.bot, user_id=user,
                                       message=[{"type": "text", "data": {"text": text}}])
            except Exception:
                pass  # The gate reports a sanitized failure when a receipt exists. No group fallback.
        finally:
            if self.pair_tasks.get(user) is asyncio.current_task():
                self.pair_tasks.pop(user, None)
                self.pair_replies.pop(user, None)

    def remember(self, event_id, user, actions):
        now = time.monotonic()
        # The full +/-60 s message window; keep IDs through a transient reconnect.
        while self.recent:
            key = next(iter(self.recent))
            if self.recent[key][0] > now:
                break
            del self.recent[key]
        if event_id in self.recent or len(self.recent) >= 512:
            return False
        self.recent[event_id] = (now + 121, user, actions)
        return True

    def permit_command(self, group, user, mid, command):
        if command not in self.commands or (self.tester is not None and self.tester != user):
            return False
        actions = {"get_group_member_info", "send_group_msg"}
        if self.private_enabled and command in {"绑定", "余额", "我的余额", "邀请", "我的邀请"}:
            actions.add("send_private_msg")
        if not self.remember((group, mid), user, actions):
            return False
        if self.tester is not None:
            print(self.COMMAND, flush=True)
        return True

    def permit_action(self, action, target, text):
        if action == "send_private_msg" and target in self.pair_replies and self.pair_replies[target] == text:
            del self.pair_replies[target]
            return True
        now = time.monotonic()
        for event_id, (expires, user, actions) in self.recent.items():
            if (now < expires and action in actions
                    and target == (user if action == "send_private_msg" else event_id[0])):
                actions.remove(action)
                return True
        return False

    def acknowledged(self, action, ok):
        if self.tester is not None and (marker := self.RECEIPTS.get((action, ok))):
            print(marker, flush=True)

    def private_failed(self, payload):
        # A NapCat error may include message text, IDs or a stack trace. Only emit fixed labels.
        if self.tester is None:
            return
        if payload is None:
            issue = "timeout"
        elif type(payload.get("retcode")) is not int:
            issue = None
        elif payload.get("status") == "ok" and payload["retcode"] == 0:
            issue = "invalid_id"
        elif payload.get("status") == "failed" and payload["retcode"] == 1400:
            issue = "1400"
        elif payload.get("status") == "failed" and payload["retcode"] == 1200:
            detail = payload.get("message") or payload.get("wording")
            if detail == "无法获取用户信息":
                issue = "lookup"
            elif isinstance(detail, str) and detail.startswith("Timeout: NTEvent serviceAndMethod:NodeIKernelMsgService/sendMsg "):
                issue = "timeout"
            elif isinstance(detail, str) and detail.startswith("EventChecker Failed: NTEvent serviceAndMethod:NodeIKernelMsgService/sendMsg "):
                issue = "send"
            else:
                issue = "1200"
        else:
            issue = None
        if issue:
            print(self.PRIVATE_FAILURES[issue], flush=True)
        else:
            super().private_failed(payload)

    def accepted(self):
        if os.getenv('VELORA_DOCKER') == '1':
            Path('/tmp/velora-onebot.online').touch(mode=0o600)

    def disconnected(self):
        if os.getenv('VELORA_DOCKER') == '1':
            Path('/tmp/velora-onebot.online').unlink(missing_ok=True)
        print(self.DISCONNECTED, flush=True)
        for timer in self.delay_notices:
            timer.cancel()
        self.delay_notices.clear()
        for task in self.private_sends:
            task.cancel()
        self.private_sends.clear()
        for task in self.pair_tasks.values():
            task.cancel()
        self.pair_tasks.clear()
        self.pair_replies.clear()
        for _, _, actions in self.recent.values():
            actions.clear()
