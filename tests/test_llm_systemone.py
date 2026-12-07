"""The System One decision-call adapter against a local fake server: request shape, answers, fail-safe errors."""

from __future__ import annotations

import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import socket
import threading
import time
import urllib.error

import pytest

from participation_router import llm
from participation_router.llm import decision_call_from_spec, systemone_decision_call

REQUEST = {"state": "s", "questions": {"who": {"type": "choice", "instructions": "i", "criteria": {"a": "b"}}}}
ANSWERS = {"who": {"type": "choice", "probabilities": {"a": 1.0}}}


@pytest.fixture
def server():
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.update(path=self.path, body=body, headers=dict(self.headers))
            if body["model"] == "boom":
                self.send_response(500)
                self.end_headers()
                return
            if body["model"] == "slow":
                time.sleep(0.5)
            if body["model"] == "empty":
                out = {}
            elif body["model"] == "list":
                out = [1, 2]
            elif body["model"] == "text":
                out = None
            else:
                out = {"answers": ANSWERS, "usage": {"input_tokens": 10, "cost": 0.00002}}
            data = b"not json" if out is None else json.dumps(out).encode()
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if body["model"] == "drip":            # one byte at a time, each well inside a socket timeout
                    for i in range(16):                # 0.8 s in all
                        self.wfile.write(data[i:i + 1])
                        self.wfile.flush()
                        time.sleep(0.05)
                    self.wfile.write(data[16:])
                    return
                self.wfile.write(data)
            except OSError:      # the client gave up (the timeout test)
                pass

        def log_message(self, *a):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}/v1", seen
    httpd.shutdown()


def _call(decision_call, timeout=2.0):
    return asyncio.run(decision_call(dict(REQUEST), timeout=timeout))


def test_systemone_sends_model_request_and_provider(server, monkeypatch):
    url, seen = server
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    answers, error = _call(systemone_decision_call("ok", base_url=url, api_key_env="OPENROUTER_API_KEY",
                                                   provider={"zdr": True}))
    assert (answers, error) == (ANSWERS, None)
    assert seen["path"] == "/v1/systemone"
    assert seen["body"] == {"model": "ok", **REQUEST, "provider": {"zdr": True}}
    assert seen["headers"]["Authorization"] == "Bearer test-key"


@pytest.mark.parametrize("provider", [None, {}])
def test_systemone_sends_no_provider_when_none_is_given(server, monkeypatch, provider):
    url, seen = server
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    assert _call(systemone_decision_call("ok", base_url=url, provider=provider)) == (ANSWERS, None)
    assert "provider" not in seen["body"]


def test_systemone_failures_never_raise(server, monkeypatch):
    url, _seen = server
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert _call(systemone_decision_call("ok", base_url=url, api_key_env="OPENROUTER_API_KEY")) == (
        None, "missing_env:OPENROUTER_API_KEY")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    assert _call(systemone_decision_call("boom", base_url=url)) == (None, "http_500")
    assert _call(systemone_decision_call("empty", base_url=url)) == (None, "no_answers")
    assert _call(systemone_decision_call("list", base_url=url)) == (None, "no_answers")
    answers, error = _call(systemone_decision_call("text", base_url=url))        # a body that is not JSON
    assert answers is None and error.startswith("decision_error:")
    with socket.socket() as free:                    # a port nothing listens on
        free.bind(("127.0.0.1", 0))
        closed = free.getsockname()[1]
    answers, error = _call(systemone_decision_call("ok", base_url=f"http://127.0.0.1:{closed}/v1"))
    assert answers is None and error.startswith("decision_error:")
    assert _call(systemone_decision_call("slow", base_url=url), timeout=0.1) == (None, "timeout")
    # A request that is not a mapping (a host bug) is a failure too, not an exception.
    answers, error = asyncio.run(systemone_decision_call("ok", base_url=url)(None, timeout=2.0))
    assert answers is None and error.startswith("decision_error:")


def test_the_openrouter_key_goes_only_to_openrouter(server, monkeypatch):
    """Left out, api_key_env is OPENROUTER_API_KEY for OpenRouter's address and no key anywhere else."""
    url, seen = server
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    assert _call(systemone_decision_call("ok", base_url=url)) == (ANSWERS, None)
    assert "Authorization" not in seen["headers"]
    assert systemone_decision_call("ok", base_url=url).requires_env is None
    assert systemone_decision_call("ok").requires_env == "OPENROUTER_API_KEY"
    assert systemone_decision_call("ok", base_url=llm.SYSTEMONE_BASE_URL + "/").requires_env == "OPENROUTER_API_KEY"


def test_a_redirect_is_not_followed_so_the_key_stays_put(monkeypatch):
    """urllib resends Authorization on a redirect; the adapter refuses it, so the second host sees nothing."""
    hits = []

    class Target(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            hits.append(dict(self.headers))
            self.send_response(200)
            self.end_headers()

        def do_GET(self):  # noqa: N802
            self.do_POST()

        def log_message(self, *a):
            pass

    target = HTTPServer(("127.0.0.1", 0), Target)
    threading.Thread(target=target.serve_forever, daemon=True).start()

    class Redirect(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{target.server_port}/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass

    front = HTTPServer(("127.0.0.1", 0), Redirect)
    threading.Thread(target=front.serve_forever, daemon=True).start()
    try:
        monkeypatch.setenv("MY_DECISION_KEY", "k-direct")
        call = systemone_decision_call("ok", base_url=f"http://127.0.0.1:{front.server_port}/v1",
                                       api_key_env="MY_DECISION_KEY")
        assert _call(call) == (None, "http_302")
        assert hits == []
    finally:
        front.shutdown()
        target.shutdown()


def test_decision_call_from_spec(server, monkeypatch):
    url, seen = server
    for bad in ("decision:", "decision", "x:y", "decision:@http://h/v1"):
        with pytest.raises(ValueError, match="decision:<model>"):
            decision_call_from_spec(bad)
    # With a base URL no key is read or sent, and no routing preferences unless given.
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert _call(decision_call_from_spec(f"decision:ok@{url}")) == (ANSWERS, None)
    assert "Authorization" not in seen["headers"] and "provider" not in seen["body"]
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-be-sent")
    assert _call(decision_call_from_spec(f"decision:ok@{url}", provider={"only": ["x"]})) == (ANSWERS, None)
    assert "Authorization" not in seen["headers"] and seen["body"]["provider"] == {"only": ["x"]}


def test_a_named_key_is_sent_to_a_base_url(server, monkeypatch):
    url, seen = server
    monkeypatch.setenv("MY_DECISION_KEY", "k-direct")
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-be-sent")
    call = decision_call_from_spec(f"decision:ok@{url}", key_env="MY_DECISION_KEY")
    assert call.requires_env == "MY_DECISION_KEY"
    assert _call(call) == (ANSWERS, None)
    assert seen["headers"]["Authorization"] == "Bearer k-direct"
    monkeypatch.delenv("MY_DECISION_KEY")
    assert _call(call) == (None, "missing_env:MY_DECISION_KEY")


def test_the_cli_spec_asks_for_zero_retention_by_default(monkeypatch):
    got = []

    def spy(model, **kw):
        got.append((model, kw))
        return "call"

    monkeypatch.setattr(llm, "systemone_decision_call", spy)
    assert decision_call_from_spec("decision:m") == "call"
    assert got[-1] == ("m", {"provider": {"zdr": True}})
    decision_call_from_spec("decision:m", provider={})
    assert got[-1][1]["provider"] == {}
    decision_call_from_spec("decision:m", provider={"zdr": True, "only": ["x"]})
    assert got[-1][1]["provider"] == {"zdr": True, "only": ["x"]}
    decision_call_from_spec("decision:m@http://h/v1")
    assert got[-1] == ("m", {"base_url": "http://h/v1", "api_key_env": None, "provider": None})
    decision_call_from_spec("decision:m@http://h/v1", key_env="MY_DECISION_KEY")
    assert got[-1] == ("m", {"base_url": "http://h/v1", "api_key_env": "MY_DECISION_KEY", "provider": None})
    decision_call_from_spec("decision:m", key_env="MY_DECISION_KEY")      # OpenRouter keeps its own key
    assert got[-1] == ("m", {"provider": {"zdr": True}})


def test_the_provider_dict_is_copied_into_each_request(monkeypatch):
    bodies = []
    monkeypatch.setattr(llm, "_post", lambda url, headers, body, timeout: bodies.append(body) or {"answers": ANSWERS})
    call = systemone_decision_call("ok", api_key_env=None, provider=llm.DEFAULT_DECISION_PROVIDER)
    assert _call(call) == (ANSWERS, None)
    assert bodies[0]["provider"] == {"zdr": True} and bodies[0]["provider"] is not llm.DEFAULT_DECISION_PROVIDER


def test_a_connection_that_times_out_is_a_timeout(monkeypatch):
    def refuse(*a, **k):
        raise urllib.error.URLError(TimeoutError("timed out"))

    monkeypatch.setattr(llm, "_post", refuse)
    assert _call(systemone_decision_call("ok", api_key_env=None)) == (None, "timeout")


def test_the_timeout_bounds_the_whole_call(server, monkeypatch):
    """The body arrives a byte at a time: no single read is slow, the whole answer is."""
    url, _seen = server
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    async def timed():      # timed inside the loop: closing the loop waits for the worker thread to finish reading
        started = time.perf_counter()
        result = await systemone_decision_call("drip", base_url=url)(dict(REQUEST), timeout=0.3)
        return result, time.perf_counter() - started

    result, elapsed = asyncio.run(timed())
    assert result == (None, "timeout") and elapsed < 0.6
    assert _call(systemone_decision_call("drip", base_url=url), timeout=2.0) == (ANSWERS, None)   # in time: an answer
