import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import openai_oauth_reauth_worker as worker


TOKENS = {"access_token": "synthetic-access", "refresh_token": "synthetic-refresh", "id_token": "synthetic-id"}


def claim():
    return {"task_id": 7, "account_id": 9, "engine": "session_studio", "credential_mode": "password_totp",
            "oauth_profile": "codex", "login_email": "fixture@example.invalid", "password": "synthetic-password",
            "totp_secret": "synthetic-totp", "relogin_endpoint": "https://login.example.invalid/reauth",
            "relogin_headers": {"X-Request-Id": "{{uuid}}"}, "expected_workspace": "fixture-workspace"}


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


class ResultTests(unittest.TestCase):
    def test_progress_and_heartbeat_are_not_terminal(self):
        stream = io.BytesIO(b'{"type":"progress","status":"success"}\n{"type":"heartbeat"}\n' +
                            json.dumps({"type": "result", "payload": {"credential": TOKENS}}).encode())
        self.assertEqual(worker._service_result(stream)["credential"], TOKENS)

    def test_legacy_result_does_not_wait_for_eof(self):
        stream = Mock()
        stream.read1.side_effect = [json.dumps({"credential": TOKENS}).encode(), AssertionError("must not read EOF")]
        self.assertEqual(worker._service_result(stream)["credential"], TOKENS)

    def test_duplicate_fields_are_rejected(self):
        for raw in [b'{"error":"failed","error":null}', b'{"type":"result","payload":{},"payload":{"credential":{}}}',
                    b'{"status":"failed","sta\\u0074us":"success"}']:
            with self.subTest(raw=raw), self.assertRaises(worker.ServiceError) as caught:
                worker._service_result(io.BytesIO(raw))
            self.assertEqual(caught.exception.reason, "duplicate_field")

    def test_invalid_results_are_rejected(self):
        for raw in [b'[]', b'{"type":"result","payload":null}', b'{"status":NaN}',
                    b'{"type":"unknown","credential":{}}', b'{"type":"heartbeat"}']:
            with self.subTest(raw=raw), self.assertRaises(worker.ServiceError):
                worker._service_result(io.BytesIO(raw))

    def test_response_limit_and_deadline(self):
        with patch.object(worker, "MAX_SERVICE_BYTES", 5), self.assertRaises(worker.ServiceError) as caught:
            worker._service_result(io.BytesIO(b'          '))
        self.assertEqual(caught.exception.reason, "response_too_large")
        with patch.object(worker, "SERVICE_TIMEOUT_SECONDS", -1), self.assertRaises(worker.ServiceError) as caught:
            worker._service_result(io.BytesIO(b'{}'))
        self.assertEqual(caught.exception.reason, "timeout")

    def test_split_unicode(self):
        encoded = json.dumps({"type": "progress", "message": "验证"}, ensure_ascii=False).encode() + b'\n{"status":"failed"}'
        stream = Mock()
        stream.read1.side_effect = [bytes([byte]) for byte in encoded]
        self.assertEqual(worker._service_result(stream), {"status": "failed"})


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.credentials.return_value = {"status": "succeeded"}

    def test_success_filters_credentials_and_keeps_worker_token_private(self):
        supplied = dict(TOKENS, password="secret-echo", mfa_secret="secret-echo", nested={"private": "secret"})
        with patch.object(worker.NO_REDIRECT_OPENER, "open", return_value=response({"credential": supplied})) as send:
            worker.process_claim(self.api, claim())
        request = send.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(payload["mfa_secret"], "synthetic-totp")
        self.assertEqual(payload["expected_workspace"], "fixture-workspace")
        self.assertNotIn("x-openai-reauth-worker-token", {key.lower() for key in request.headers})
        self.assertNotEqual(request.get_header("X-request-id"), "{{uuid}}")
        self.api.credentials.assert_called_once_with(7, TOKENS)

    def test_missing_credentials_never_apply(self):
        with patch.object(worker.NO_REDIRECT_OPENER, "open", return_value=response({"credential": {"access_token": "a"}})):
            with self.assertRaises(worker.ServiceError) as caught:
                worker.process_claim(self.api, claim())
        self.assertEqual(caught.exception.reason, "credentials_incomplete")
        self.api.credentials.assert_not_called()

    def test_challenge_is_reported_without_retries_or_provider_text(self):
        payload = {"error": {"code": "security_check", "message": "synthetic-password should never be logged"}}
        with patch.object(worker.NO_REDIRECT_OPENER, "open", return_value=response(payload)) as send:
            with self.assertRaises(worker.ServiceError) as caught:
                worker.process_claim(self.api, claim())
        self.assertEqual(send.call_count, 1)
        self.assertEqual(caught.exception.reason, "security_check")
        self.assertNotIn("synthetic-password", caught.exception.diagnostic())
        self.api.credentials.assert_not_called()

    def test_local_engine_and_unsafe_destinations_never_send(self):
        variants = [{"engine": "local_worker"}, {"credential_mode": "email_otp_url"}, {"proxy_url": "http://proxy"},
                    {"relogin_endpoint": "http://login.example.invalid"}, {"relogin_endpoint": "https://a:b@example.invalid"},
                    {"relogin_endpoint": "https://example.invalid/?token=secret"}, {"oauth_profile": "excel"},
                    {"relogin_headers": {"X-OpenAI-Reauth-Worker-Token": "secret"}},
                    {"relogin_headers": {"Authorization": "value\r\nInjected: true"}}]
        for changes in variants:
            with self.subTest(changes=changes), patch.object(worker.NO_REDIRECT_OPENER, "open") as send:
                with self.assertRaises(worker.WorkerError):
                    worker.process_claim(self.api, dict(claim(), **changes))
                send.assert_not_called()

    def test_redirect_failure_never_applies(self):
        with patch.object(worker.NO_REDIRECT_OPENER, "open", side_effect=HTTPError("https://example.invalid", 302, "redirect", {}, None)):
            with self.assertRaises(worker.ServiceError) as caught:
                worker.process_claim(self.api, claim())
        self.assertEqual(caught.exception.http_status, 302)
        self.assertIsNone(worker.NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.invalid"))
        self.api.credentials.assert_not_called()

    def test_server_rejection_is_not_success(self):
        self.api.credentials.return_value = {"status": "failed"}
        with patch.object(worker.NO_REDIRECT_OPENER, "open", return_value=response({"credential": TOKENS})):
            with self.assertRaises(worker.ServiceError) as caught:
                worker.process_claim(self.api, claim())
        self.assertEqual(caught.exception.reason, "credentials_not_accepted")

    def test_failure_boundary_omits_unknown_exception_text(self):
        self.api.claim.return_value = claim()
        with patch.object(worker, "process_claim", side_effect=RuntimeError("synthetic-password")):
            with self.assertLogs(worker.LOGGER) as logs:
                self.assertTrue(worker.run_once(self.api))
        self.api.fail.assert_called_once_with(7, "worker_failed")
        self.assertNotIn("synthetic-password", " ".join(logs.output))

    def test_claim_advertises_only_supported_engine(self):
        api = worker.WorkerAPI(worker.WorkerConfig("http://127.0.0.1:8080", "x"*32, "fixture"))
        with patch.object(api, "post", return_value=None) as post:
            self.assertIsNone(api.claim())
        self.assertEqual(post.call_args.args[1], {"worker_id": "fixture", "engines": ["session_studio"]})


class ConfigurationTests(unittest.TestCase):
    def test_no_local_protocol_dependencies(self):
        with patch.dict(os.environ, {"OPENAI_REAUTH_WORKER_TOKEN": "x"*32}, clear=True):
            config = worker.WorkerConfig.from_env()
        self.assertEqual(config.base_url, "http://127.0.0.1:8080")
        self.assertEqual(config.concurrency, 3)

    def test_invalid_config(self):
        for changes in [{"OPENAI_REAUTH_WORKER_TOKEN": "short"}, {"SUB2API_BASE_URL": "http://192.0.2.1"},
                        {"OPENAI_REAUTH_CONCURRENCY": "17"}, {"OPENAI_REAUTH_POLL_SECONDS": "nan"},
                        {"SUB2API_BASE_URL": "https://example.invalid:bad"}]:
            with self.subTest(changes=changes), patch.dict(os.environ, dict({"OPENAI_REAUTH_WORKER_TOKEN": "x"*32}, **changes), clear=True):
                with self.assertRaises(worker.WorkerError):
                    worker.WorkerConfig.from_env()

    def test_check_makes_no_network_calls(self):
        with patch.dict(os.environ, {"OPENAI_REAUTH_WORKER_TOKEN": "x"*32}, clear=True), \
                patch.object(sys, "argv", ["worker", "--check"]), \
                patch.object(worker.NO_REDIRECT_OPENER, "open") as send:
            self.assertEqual(worker.main(), 0)
        send.assert_not_called()

    def test_diagnostics_match_backend_protocol(self):
        self.assertEqual(worker.ServiceError("event_stream", "timeout", 123).diagnostic(),
                         "session_studio_failed stage=event_stream reason=timeout elapsed_ms=123 http_status=0")


if __name__ == "__main__":
    unittest.main()
