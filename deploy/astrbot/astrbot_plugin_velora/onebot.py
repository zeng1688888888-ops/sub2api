"""Validate the small subset of OneBot used by Velora before AstrBot parses a frame."""

import asyncio
import hmac
import json
import re
import time


class OneBotGate:
    CONNECTED = "本机 OneBot 客户端已连接。"

    def __init__(self, app, config, groups, bot):
        self.app = app
        self.groups = {int(group) for group in groups}
        self.bot = int(bot) if bot else None
        self.auth = b"Bearer " + config["ws_reverse_token"].encode("ascii")
        self.connected = False
        self.pending = {}
        self.deadline = None

    def expired(self):
        return self.deadline is not None and time.monotonic() >= self.deadline

    def accepts(self, headers):
        bot = headers.get(b"x-self-id", b"")
        return (not self.connected and not self.expired()
                and re.fullmatch(rb"[1-9][0-9]{4,11}", bot) is not None
                and (self.bot is None or self.bot == int(bot))
                and headers.get(b"x-client-role", b"").lower() == b"universal"
                and hmac.compare_digest(headers.get(b"authorization", b""), self.auth))

    def decode(self, text):
        if not isinstance(text, str) or not text or len(text) > 16384:
            return None
        try:
            return self.incoming(json.loads(text))
        except (ValueError, RecursionError):
            return None

    def incoming(self, payload):
        if not isinstance(payload, dict) or self.expired():
            return None
        if "post_type" not in payload:
            return self.receipt(payload)
        match payload:
            case {"post_type": "message", "message_type": "group", "sub_type": "normal",
                  "group_id": int(group), "self_id": int(bot), "user_id": int(user), "sender": {"user_id": int(sender)},
                  "time": int(stamp), "message_id": int(mid),
                  "message": [{"type": "at", "data": {"qq": mention}},
                              {"type": "text", "data": {"text": str(text)}}]}:
                if (group not in self.groups or bot != self.bot or str(mention) != str(bot) or user == bot
                        or user != sender or not 10000 <= user < 10**12 or isinstance(mid, bool)
                        or abs(int(time.time()) - stamp) > 60):
                    return None
            case _:
                return None
        command = text.strip()
        if not self.permit_command(group, user, mid, command):
            return None
        # Do not pass through original text, extra message fields, links, nicknames or card data.
        return {
            "post_type": "message", "message_type": "group", "sub_type": "normal",
            "group_id": group, "self_id": bot, "user_id": user, "sender": {"user_id": user, "nickname": "member"},
            "time": stamp, "message_id": mid, "raw_message": command,
            "message": [{"type": "at", "data": {"qq": str(bot)}}, {"type": "text", "data": {"text": command}}],
        }

    def permit_command(self, group, user, mid, command):
        raise NotImplementedError

    def permit_action(self, action, target, text):
        raise NotImplementedError

    def outgoing(self, call):
        if self.expired() or len(self.pending) >= 256:
            return None
        match call:
            case {"action": str(action), "params": dict(params), "echo": {"seq": int(seq)}}:
                if isinstance(seq, bool) or seq in self.pending:
                    return None
            case _:
                return None
        # AstrBot resolves the bot's own @mention. No other lookups are needed.
        if action == "get_group_member_info":
            target = params.get("group_id")
            if type(target) is not int or target not in self.groups or params.get("user_id") != self.bot:
                return None
            text = None
            clean = {"user_id": self.bot, "group_id": target}
        elif action in ("send_private_msg", "send_group_msg"):
            key = "user_id" if action == "send_private_msg" else "group_id"
            target = params.get(key)
            if type(target) is not int or (key == "group_id" and target not in self.groups):
                return None
            match params.get("message"):
                case [{"type": "text", "data": {"text": str(text)}}] if 0 < len(text) <= 2048:
                    clean = {key: target, "message": [{"type": "text", "data": {"text": text}}]}
                case _:
                    return None
        else:
            return None
        if not self.permit_action(action, target, text):
            return None
        self.pending[seq] = action
        return {"action": action, "params": clean, "echo": {"seq": seq}}

    def receipt(self, payload):
        match payload:
            case {"echo": {"seq": int(seq)}} if not isinstance(seq, bool) and seq in self.pending:
                action = self.pending.pop(seq)
            case _:
                return None
        data = None
        if payload.get("status") == "ok" and type(payload.get("retcode")) is int and payload["retcode"] == 0:
            if action == "get_group_member_info":
                data = {"user_id": self.bot, "card": "bot"}
            else:
                match payload.get("data"):
                    case {"message_id": int(mid)} if mid and not isinstance(mid, bool):
                        data = {"message_id": mid}
        if action == "send_private_msg" and data is None:
            self.private_failed(payload)
        else:
            self.acknowledged(action, data is not None)
        return {"status": "ok" if data else "failed", "retcode": 0 if data else 1,
                "data": data, "echo": {"seq": seq}}

    def private_failed(self, payload):
        self.acknowledged("send_private_msg", False)

    def acknowledged(self, action, ok):
        pass

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            await send({"type": "http.response.start", "status": 404, "headers": []})
            return await send({"type": "http.response.body", "body": b""})
        if scope["type"] != "websocket":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        if (scope["path"] != "/ws" or scope["query_string"] or b"origin" in headers
                or len(headers) != len(scope["headers"]) or not self.accepts(headers)):
            return await send({"type": "websocket.close", "code": 1008})

        async def read():
            while True:
                frame = await receive()
                if frame["type"] != "websocket.receive":
                    return frame
                event = self.decode(frame.get("text"))
                if event is not None:
                    return {"type": "websocket.receive", "text": json.dumps(event)}

        async def write(frame):
            if frame["type"] == "websocket.send":
                call = self.outgoing(json.loads(frame["text"]))
                if call is None:
                    raise PermissionError("Action not allowed by the Velora OneBot policy")
                frame = {"type": "websocket.send", "text": json.dumps(call)}
            await send(frame)
            if frame["type"] == "websocket.accept":
                self.accepted()
                print(self.CONNECTED, flush=True)

        self.bot = int(headers[b"x-self-id"])
        self.connected = True
        try:
            remaining = None if self.deadline is None else self.deadline - time.monotonic()
            async with asyncio.timeout(remaining):
                await self.app(scope, read, write)
        except TimeoutError:
            await send({"type": "websocket.close", "code": 1000})
        finally:
            self.connected = False
            self.pending.clear()
            self.disconnected()

    def accepted(self):
        pass

    def disconnected(self):
        pass
