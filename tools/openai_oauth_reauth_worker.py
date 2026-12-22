#!/usr/bin/env python3
"""Consume password/TOTP re-login jobs using an explicitly configured HTTPS service.

This worker implements the queue transport only. It advertises session_studio,
does not implement upstream browser/login protocols, and never downloads code.
"""

from __future__ import annotations

import argparse
import codecs
import json
import logging
import math
import multiprocessing
import os
import re
import signal
import socket
import time
import uuid
from dataclasses import dataclass, replace
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


LOGGER = logging.getLogger("openai_reauth_worker")
MAX_RESPONSE_BYTES = 1_048_576
MAX_SERVICE_BYTES = 8 * MAX_RESPONSE_BYTES
SERVICE_TIMEOUT_SECONDS = 25 * 60
PHASE_REASONS = {
    "http_request": {"http_rejected", "transport_error"},
    "event_stream": {"duplicate_field", "invalid_json", "unsupported_event", "timeout",
                     "missing_result", "response_too_large", "transport_error"},
    "terminal_result": {"invalid_result", "provider_failed", "security_check", "mfa_required",
                        "password_rejected", "phone_verification_required", "account_deactivated",
                        "account_deleted", "authorization_denied", "rate_limited", "timeout"},
    "credentials_validation": {"credentials_incomplete"},
    "credentials_submit": {"submission_failed", "credentials_not_accepted"},
}
PROVIDER_CODES = {
    "security_check": "security_check", "security_check_required": "security_check",
    "challenge_required": "security_check", "interaction_required": "mfa_required",
    "mfa_required": "mfa_required", "totp_rejected": "mfa_required",
    "password_rejected": "password_rejected", "invalid_password": "password_rejected",
    "phone_verification_required": "phone_verification_required",
    "account_deactivated": "account_deactivated", "account_deleted": "account_deleted",
    "authorization_denied": "authorization_denied", "access_denied": "authorization_denied",
    "rate_limited": "rate_limited", "rate_limit_exceeded": "rate_limited", "timeout": "timeout",
}
CREDENTIAL_FIELDS = frozenset({"access_token", "refresh_token", "id_token", "expires_at", "expires_in",
                               "token_type", "scope", "client_id", "email", "account_id", "user_id",
                               "chatgpt_account_id", "chatgpt_user_id", "plan_type"})


class WorkerError(Exception):
    """Only fixed local messages are allowed; upstream bodies never enter logs."""


class ServiceError(WorkerError):
    def __init__(self, phase: str, reason: str, elapsed_ms: int = 0, http_status: int = 0):
        if reason not in PHASE_REASONS.get(phase, set()):
            phase, reason = "terminal_result", "provider_failed"
        self.phase, self.reason = phase, reason
        self.elapsed_ms = max(0, min(3_600_000, elapsed_ms))
        self.http_status = http_status if 100 <= http_status <= 599 else 0
        super().__init__(reason)

    def diagnostic(self) -> str:
        return (f"session_studio_failed stage={self.phase} reason={self.reason} "
                f"elapsed_ms={self.elapsed_ms} http_status={self.http_status}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Neither internal worker credentials nor login credentials follow redirects.
# Account proxies belong to the API account; the configured login service owns
# its own egress. Ambient HTTP_PROXY settings do not change this contract.
NO_REDIRECT_OPENER = build_opener(ProxyHandler({}), NoRedirect())


def _url(raw: str, *, api: bool = False) -> str:
    try:
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower()
        valid_scheme = parsed.scheme == "https" or (
            api and parsed.scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}
        )
        valid = valid_scheme and host and not (
            parsed.username or parsed.password or parsed.query or parsed.fragment
        )
        parsed.port
    except ValueError:
        valid = False
    if not valid:
        raise WorkerError("invalid API URL" if api else "configured HTTPS login service is required")
    return raw.rstrip("/") if api else raw


def _positive_seconds(raw: str, default: float) -> float:
    try:
        value = float(raw) if raw else default
    except ValueError:
        raise WorkerError("invalid worker timeout") from None
    if not math.isfinite(value) or not 0 < value <= 300:
        raise WorkerError("invalid worker timeout")
    return value


@dataclass(frozen=True)
class WorkerConfig:
    base_url: str
    worker_token: str
    worker_id: str
    concurrency: int = 3
    poll_seconds: float = 5.0
    request_timeout: float = 30.0

    @classmethod
    def from_env(cls) -> "WorkerConfig":
        base_url = _url(os.getenv("SUB2API_BASE_URL", "http://127.0.0.1:8080").strip(), api=True)
        token = os.getenv("OPENAI_REAUTH_WORKER_TOKEN", "").strip()
        if len(token) < 32 or "\r" in token or "\n" in token:
            raise WorkerError("OPENAI_REAUTH_WORKER_TOKEN must contain at least 32 characters")
        worker_id = os.getenv("OPENAI_REAUTH_WORKER_ID", "").strip() or f"{socket.gethostname()}-{os.getpid()}"
        if len(worker_id) > 128 or not re.fullmatch(r"[A-Za-z0-9_.:-]+", worker_id):
            raise WorkerError("invalid worker ID")
        try:
            concurrency = int(os.getenv("OPENAI_REAUTH_CONCURRENCY", "3"))
        except ValueError:
            raise WorkerError("worker concurrency must be 1 to 16") from None
        if not 1 <= concurrency <= 16:
            raise WorkerError("worker concurrency must be 1 to 16")
        return cls(base_url, token, worker_id, concurrency,
                   _positive_seconds(os.getenv("OPENAI_REAUTH_POLL_SECONDS", ""), 5),
                   _positive_seconds(os.getenv("OPENAI_REAUTH_REQUEST_TIMEOUT", ""), 30))


class WorkerAPI:
    def __init__(self, config: WorkerConfig):
        self.config = config

    def post(self, path: str, payload: dict[str, Any]) -> Any:
        request = Request(self.config.base_url + path, method="POST",
                          data=json.dumps(payload).encode("utf-8"), headers={
                              "Content-Type": "application/json", "Accept": "application/json",
                              "X-OpenAI-Reauth-Worker-Token": self.config.worker_token})
        try:
            with NO_REDIRECT_OPENER.open(request, timeout=self.config.request_timeout) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise WorkerError("API response too large")
            envelope = json.loads(body)
        except (HTTPError, URLError, OSError, ValueError, UnicodeDecodeError):
            raise WorkerError("API request failed") from None
        if not isinstance(envelope, dict) or envelope.get("code") != 0:
            raise WorkerError("API request rejected")
        return envelope.get("data")

    def claim(self) -> dict[str, Any] | None:
        result = self.post("/api/v1/internal/openai-reauth/claim", {
            "worker_id": self.config.worker_id, "engines": ["session_studio"]})
        if result is not None and not isinstance(result, dict):
            raise WorkerError("invalid task envelope")
        return result

    def progress(self, task_id: int, stage: str) -> None:
        self.post(f"/api/v1/internal/openai-reauth/{task_id}/progress",
                  {"worker_id": self.config.worker_id, "stage": stage})

    def credentials(self, task_id: int, credentials: dict[str, Any]) -> Any:
        return self.post(f"/api/v1/internal/openai-reauth/{task_id}/credentials",
                         {"worker_id": self.config.worker_id, "credentials": credentials, "extra": {}})

    def fail(self, task_id: int, reason: str) -> None:
        self.post(f"/api/v1/internal/openai-reauth/{task_id}/fail",
                  {"worker_id": self.config.worker_id, "reason": reason})

    def runtime_concurrency(self) -> int:
        data = self.post("/api/v1/internal/openai-reauth/runtime-settings", {})
        value = data.get("worker_concurrency") if isinstance(data, dict) else None
        if value is None:
            return self.config.concurrency
        if type(value) is not int or not 1 <= value <= 16:
            raise WorkerError("invalid runtime concurrency")
        return value


def _service_result(response: Any) -> dict[str, Any]:
    """Read bounded JSON/NDJSON and stop at a terminal result, without waiting for EOF."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ServiceError("event_stream", "duplicate_field")
            result[key] = value
        return result

    def invalid_constant(_value):
        raise ServiceError("event_stream", "invalid_json")

    decoder = json.JSONDecoder(object_pairs_hook=unique_object, parse_constant=invalid_constant)
    utf8 = codecs.getincrementaldecoder("utf-8")()
    pending, total = "", 0
    deadline = time.monotonic() + SERVICE_TIMEOUT_SECONDS
    while True:
        while pending.strip():
            pending = pending.lstrip()
            try:
                event, end = decoder.raw_decode(pending)
            except (RecursionError, UnicodeError):
                raise ServiceError("event_stream", "invalid_json") from None
            except ValueError:
                break
            pending = pending[end:]
            if not isinstance(event, dict):
                raise ServiceError("event_stream", "invalid_json")
            if event.get("type") == "result":
                if not isinstance(event.get("payload"), dict):
                    raise ServiceError("terminal_result", "invalid_result")
                return event["payload"]
            if event.get("type") in {"progress", "heartbeat"}:
                continue
            if "type" in event:
                if any(key in event for key in ("payload", "credential", "error", "status")):
                    raise ServiceError("event_stream", "unsupported_event")
                continue
            if "credential" in event or event.get("error") or event.get("status") in {
                "ok", "success", "succeeded", "failed", "error", "auth_failed"
            }:
                return event
        if time.monotonic() >= deadline:
            raise ServiceError("event_stream", "timeout")
        try:
            chunk = response.read1(4096)
        except (TimeoutError, socket.timeout):
            raise ServiceError("event_stream", "timeout") from None
        except (OSError, ValueError):
            raise ServiceError("event_stream", "transport_error") from None
        if not chunk:
            raise ServiceError("event_stream", "missing_result")
        total += len(chunk)
        if total > MAX_SERVICE_BYTES:
            raise ServiceError("event_stream", "response_too_large")
        try:
            pending += utf8.decode(chunk)
        except UnicodeDecodeError:
            raise ServiceError("event_stream", "invalid_json") from None


def _progress(api: WorkerAPI, task_id: int, stage: str) -> None:
    try:
        api.progress(task_id, stage)
    except WorkerError:
        pass


def process_claim(api: WorkerAPI, claim: dict[str, Any]) -> None:
    task_id, account_id = claim.get("task_id"), claim.get("account_id")
    email, password = claim.get("login_email"), claim.get("password")
    if (type(task_id) is not int or task_id <= 0 or type(account_id) is not int or account_id <= 0
            or not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password
            or claim.get("engine") != "session_studio"
            or claim.get("credential_mode", "password_totp") != "password_totp"
            or claim.get("oauth_profile", "codex") not in {"", "codex"}):
        raise WorkerError("unsupported or invalid task")
    endpoint = _url(str(claim.get("relogin_endpoint") or "").strip())
    if claim.get("proxy_url"):
        raise WorkerError("remote login service owns login egress")
    secret = claim.get("totp_secret") or ""
    if not isinstance(secret, str):
        raise WorkerError("invalid TOTP credential")
    parsed = urlparse(endpoint)
    origin = f"https://{parsed.netloc}"
    headers = {"Content-Type": "application/json", "Accept": "application/x-ndjson, application/json",
               "Origin": origin, "Referer": origin + "/", "User-Agent": "sub2api-reauth-worker/1.0"}
    extra_headers = claim.get("relogin_headers") or {}
    if not isinstance(extra_headers, dict) or len(extra_headers) > 64:
        raise WorkerError("invalid login service headers")
    reserved = {"host", "content-length", "transfer-encoding", "connection", "x-openai-reauth-worker-token"}
    for name, value in extra_headers.items():
        if (not isinstance(name, str) or not isinstance(value, str)
                or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                or name.lower() in reserved or "\r" in value or "\n" in value or len(value) > 8192):
            raise WorkerError("invalid login service headers")
        headers[name] = value.replace("{{uuid}}", str(uuid.uuid4()))
    payload = {"action": "start", "auth_mode": "password_2fa", "email": email.strip(),
               "password": password, "mfa_secret": secret}
    workspace = claim.get("expected_workspace")
    if workspace:
        if not isinstance(workspace, str) or len(workspace) > 256:
            raise WorkerError("invalid workspace target")
        payload["expected_workspace"] = workspace
    request = Request(endpoint, method="POST", data=json.dumps(payload).encode("utf-8"), headers=headers)
    started = time.monotonic()
    _progress(api, task_id, "starting")
    _progress(api, task_id, "protocol_connecting")
    try:
        try:
            with NO_REDIRECT_OPENER.open(request, timeout=60) as response:
                result = _service_result(response)
        except ServiceError:
            raise
        except HTTPError as exc:
            raise ServiceError("http_request", "http_rejected", http_status=exc.code) from None
        except (URLError, OSError, ValueError):
            raise ServiceError("http_request", "transport_error") from None
        if result.get("error") or result.get("status") in {"failed", "error", "auth_failed"}:
            error = result.get("error")
            code = error.get("code") if isinstance(error, dict) else error
            reason = PROVIDER_CODES.get(code, "provider_failed") if isinstance(code, str) else "provider_failed"
            raise ServiceError("terminal_result", reason)
        credentials = result.get("credential")
        if not isinstance(credentials, dict) or not all(
            isinstance(credentials.get(key), str) and credentials[key].strip()
            for key in ("access_token", "refresh_token", "id_token")
        ):
            raise ServiceError("credentials_validation", "credentials_incomplete")
        # Provider metadata may echo passwords/secrets. Only token fields cross
        # the authenticated API boundary; the API still verifies account identity.
        filtered = {key: value for key, value in credentials.items()
                    if key in CREDENTIAL_FIELDS and isinstance(value, (str, int, float)) and not isinstance(value, bool)}
        _progress(api, task_id, "applying_credentials")
        try:
            applied = api.credentials(task_id, filtered)
        except WorkerError:
            raise ServiceError("credentials_submit", "submission_failed") from None
        if not isinstance(applied, dict) or applied.get("status") != "succeeded":
            raise ServiceError("credentials_submit", "credentials_not_accepted")
    except ServiceError as exc:
        exc.elapsed_ms = max(0, min(3_600_000, int((time.monotonic() - started) * 1000)))
        raise
    LOGGER.info("task=%d account=%d succeeded", task_id, account_id)


def run_once(api: WorkerAPI) -> bool:
    try:
        claim = api.claim()
    except WorkerError:
        LOGGER.warning("task polling failed")
        return False
    if not claim:
        return False
    task_id = claim.get("task_id")
    if type(task_id) is not int or task_id <= 0:
        LOGGER.warning("invalid task envelope")
        return False
    try:
        process_claim(api, claim)
    except Exception as exc:
        reason = exc.diagnostic() if isinstance(exc, ServiceError) else "worker_failed"
        LOGGER.warning("task=%d %s", task_id, reason)
        try:
            api.fail(task_id, reason)
        except Exception:
            # A lost result is recovered by the server's lease timeout, never by
            # re-submitting credentials or repeating a login in this task.
            LOGGER.warning("task=%d failure report unavailable", task_id)
    return True


def _worker_loop(config: WorkerConfig, stop: Any) -> None:
    api = WorkerAPI(config)
    while not stop.is_set():
        if not run_once(api):
            stop.wait(config.poll_seconds)


def run_worker_pool(config: WorkerConfig) -> None:
    context = multiprocessing.get_context("spawn")
    children: dict[int, tuple[Any, Any]] = {}
    api, target, next_poll = WorkerAPI(config), config.concurrency, 0.0
    try:
        while True:
            if time.monotonic() >= next_poll:
                try:
                    target = api.runtime_concurrency()
                except WorkerError:
                    pass
                next_poll = time.monotonic() + 5
            for slot, (child, stop) in list(children.items()):
                if not child.is_alive():
                    child.join()
                    del children[slot]
                    if not stop.is_set():
                        raise WorkerError("worker process exited")
            for slot, (_child, stop) in children.items():
                if slot > target:
                    stop.set()
            for slot in range(1, target + 1):
                if slot not in children:
                    stop = context.Event()
                    suffix = f"-slot-{slot}"
                    slot_config = replace(config, worker_id=config.worker_id[:128-len(suffix)] + suffix)
                    child = context.Process(target=_worker_loop, args=(slot_config, stop))
                    child.start()
                    children[slot] = child, stop
            time.sleep(0.25)
    finally:
        for child, stop in children.values():
            stop.set()
            if child.is_alive():
                child.terminate()
        for child, _stop in children.values():
            child.join(timeout=5)
            if child.is_alive():
                child.kill()
                child.join()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate configuration without network calls")
    parser.add_argument("--once", action="store_true", help="claim at most one task")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        config = WorkerConfig.from_env()
    except WorkerError as exc:
        LOGGER.error("worker configuration invalid: %s", exc)
        return 2
    if args.check:
        LOGGER.info("configuration valid; engine=session_studio; credential_mode=password_totp")
        return 0
    def stop(_signal, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        if args.once:
            run_once(WorkerAPI(config))
        else:
            run_worker_pool(config)
    except KeyboardInterrupt:
        LOGGER.info("worker stopped; unfinished task leases will expire")
    except WorkerError:
        LOGGER.error("worker pool failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
