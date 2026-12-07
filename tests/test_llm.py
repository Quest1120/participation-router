"""Model adapters against a local fake server: request shape, reply parsing, and fail-safe errors."""

from __future__ import annotations

import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import threading

import pytest

from participation_router.llm import anthropic_side_call, openai_side_call, side_call_from_spec

KW = {"max_tokens": 50, "purpose": "t", "module": "m", "tier": "easy", "timeout": 3.0}


@pytest.fixture
def server():
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.update(path=self.path, body=body, headers=self.headers)
            if body["model"] == "boom":
                self.send_response(500)
                self.end_headers()
                return
            if self.path.endswith("/chat/completions"):
                out = {"choices": [{"message": {"content": "hello-openai"}}]}
            else:
                out = {"content": [{"type": "text", "text": "hello-anthropic"}]}
            data = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}/v1", seen
    httpd.shutdown()


def test_openai_compatible(server, monkeypatch):
    url, seen = server
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    text, err = asyncio.run(openai_side_call("m1", base_url=url)("hi", **KW))
    assert (text, err) == ("hello-openai", None)
    assert seen["path"] == "/v1/chat/completions" and seen["body"]["messages"][0]["content"] == "hi"
    assert seen["headers"].get("authorization") == "Bearer test-key" and seen["body"]["temperature"] == 0


class _FakeAnthropic:
    """Stands in for anthropic.AsyncAnthropic: records the create() kwargs and returns a canned reply."""

    def __init__(self, reply):
        self.reply, self.kwargs, self.timeout = reply, None, None

    def with_options(self, timeout):
        self.timeout = timeout
        return self

    @property
    def messages(self):
        return self

    async def create(self, **kwargs):
        self.kwargs = kwargs
        return self.reply


def _reply(text="", stop_reason="end_turn", category=None):
    from types import SimpleNamespace as NS
    content = [NS(type="thinking", thinking="")] + ([NS(type="text", text=text)] if text else [])
    return NS(stop_reason=stop_reason, content=content, stop_details=NS(category=category) if category else None)


def test_anthropic_opus_request_shape():
    pytest.importorskip("anthropic")
    fake = _FakeAnthropic(_reply('{"who": "nobody", "confidence": 0.9}'))
    text, err = asyncio.run(anthropic_side_call(client=fake, min_timeout=60.0)("hi", **KW))
    assert (text, err) == ('{"who": "nobody", "confidence": 0.9}', None)
    k = fake.kwargs
    assert k["model"] == "claude-opus-5-5" and k["output_config"] == {"effort": "low"}
    assert k["max_tokens"] >= 4000 and "temperature" not in k and "thinking" not in k
    assert fake.timeout == 60.0


def test_anthropic_refusal_and_starved_reply():
    pytest.importorskip("anthropic")
    refused = _FakeAnthropic(_reply(stop_reason="refusal", category="cyber"))
    assert asyncio.run(anthropic_side_call(client=refused)("hi", **KW)) == (None, "refusal:cyber")
    starved = _FakeAnthropic(_reply(stop_reason="max_tokens"))
    assert asyncio.run(anthropic_side_call(client=starved)("hi", **KW)) == (None, "max_tokens")


def test_anthropic_missing_key(monkeypatch):
    pytest.importorskip("anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert asyncio.run(side_call_from_spec("anthropic")("hi", **KW)) == (None, "missing_env:ANTHROPIC_API_KEY")


def test_failures_never_raise(server, monkeypatch):
    url, _ = server
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert asyncio.run(openai_side_call("m1", base_url=url)("hi", **KW)) == (None, "missing_env:OPENAI_API_KEY")
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    assert asyncio.run(openai_side_call("boom", base_url=url)("hi", **KW)) == (None, "http_500")
    text, err = asyncio.run(openai_side_call("m1", base_url="http://127.0.0.1:9/v1")("hi", **KW))
    assert text is None and err.startswith("llm_error:")


def test_spec_parsing():
    assert callable(side_call_from_spec("openai:gpt-x@http://localhost:1/v1"))
    with pytest.raises(ValueError):
        side_call_from_spec("other:x")


def test_unknown_provider_message_names_every_provider():
    with pytest.raises(ValueError) as exc:
        side_call_from_spec("other:x")
    for provider in ("siliconflow", "openai:<model>", "anthropic", "decision:<model>[@<base_url>]"):
        assert provider in str(exc.value)


@pytest.mark.parametrize("spec", ["openai", "openai:", "openai:@http://localhost:1/v1"])
def test_openai_spec_without_a_model_is_rejected(spec):
    with pytest.raises(ValueError, match="no model named"):
        side_call_from_spec(spec)


def test_siliconflow_turns_thinking_off(server, monkeypatch):
    url, seen = server
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sf-test")
    text, err = asyncio.run(side_call_from_spec(f"siliconflow:deepseek-ai/DeepSeek-V4.1-Flash@{url}")("hi", **KW))
    assert (text, err) == ("hello-openai", None)
    assert seen["body"]["enable_thinking"] is False and seen["body"]["model"] == "deepseek-ai/DeepSeek-V4.1-Flash"
    assert seen["headers"].get("authorization") == "Bearer sf-test"


def test_siliconflow_defaults_and_missing_key(monkeypatch):
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    call = side_call_from_spec("siliconflow")
    assert asyncio.run(call("hi", **KW)) == (None, "missing_env:SILICONFLOW_API_KEY")
