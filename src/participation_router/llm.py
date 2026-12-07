"""Model adapters for the judge: plug a real model in as a `SideCall`, or a decision model as a `DecisionCall`.

    from participation_router.llm import openai_side_call, anthropic_side_call, siliconflow_side_call
    side_call = siliconflow_side_call()                           # SILICONFLOW_API_KEY; DeepSeek flash, thinking off
    side_call = openai_side_call("gpt-4.1-mini")                  # OPENAI_API_KEY; any OpenAI-compatible server
    side_call = openai_side_call("qwen3:8b", base_url="http://localhost:11434/v1", api_key_env=None)  # e.g. Ollama
    side_call = anthropic_side_call(min_timeout=60)               # ANTHROPIC_API_KEY; Claude Opus 5.5, effort low;
                                                                  # without min_timeout it mostly times out at 3 s
    decision_call = systemone_decision_call("perplexity/pplx-decider-v1.2-20261016",
                                            provider={"zdr": True})   # OPENROUTER_API_KEY; a decision model

The OpenAI-compatible and System One adapters use only the standard library; the Anthropic one needs the official
SDK (the package is not on PyPI yet:
`pip install "participation-router[anthropic] @ git+https://github.com/Quest1120/participation-router"`).
All of them never raise: on any failure they return
``(None, reason)``, and the judge then routes to nobody (after a failed decision call it first asks the side
call, when one is given and there is time left).
A host with its own metered model call passes that instead; these are for the benchmark and for trying it out.
"""

from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.request


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects: urllib would resend the Authorization header to wherever one points, so a key
    could reach a host it was never meant for. A redirect comes back as an HTTPError (http_30x)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with _OPENER.open(req, timeout=timeout) as resp:  # noqa: S310 (URL comes from the caller's config)
        return json.loads(resp.read().decode())


def _key(env: str | None) -> str | None:
    return os.environ.get(env) if env else None


def openai_side_call(model: str, *, base_url: str = "https://api.openai.com/v1",
                     api_key_env: str | None = "OPENAI_API_KEY", extra_body: dict | None = None):
    """A SideCall backed by an OpenAI-compatible /chat/completions endpoint.

    `extra_body` is merged into the request, for provider switches such as SiliconFlow's
    ``enable_thinking``."""

    async def call(prompt, *, max_tokens, purpose, module, tier, timeout):
        key = _key(api_key_env)
        if api_key_env and not key:
            return None, f"missing_env:{api_key_env}"
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body = {"model": model, "max_tokens": max_tokens, "temperature": 0,
                "messages": [{"role": "user", "content": prompt}], **(extra_body or {})}
        try:
            data = await asyncio.to_thread(_post, f"{base_url.rstrip('/')}/chat/completions", headers, body, timeout)
            return data["choices"][0]["message"]["content"], None
        except urllib.error.HTTPError as exc:
            return None, f"http_{exc.code}"
        except Exception as exc:  # timeout, network, unexpected shape: the judge falls back to nobody
            return None, f"llm_error:{type(exc).__name__}"

    call.requires_env = api_key_env      # read by `room-benchmark run`, which refuses to start without the key
    return call


#: Claude Opus 5.5 always thinks (thinking cannot be disabled) and takes no sampling parameters; effort is
#: the only depth control (default medium). A routing judge is a one-line classification, so it asks for low.
ANTHROPIC_DEFAULT_MODEL = "claude-opus-5-5"
#: Thinking tokens count against max_tokens, so the judge's 200-token budget would starve the reply.
ANTHROPIC_MIN_MAX_TOKENS = 4000


def anthropic_side_call(model: str = ANTHROPIC_DEFAULT_MODEL, *, effort: str = "low",
                        api_key_env: str = "ANTHROPIC_API_KEY", min_timeout: float = 0.0, client=None):
    """A SideCall backed by the Anthropic Messages API, via the official SDK (`pip install anthropic`).

    No server-side fallback is requested: in a benchmark a silent switch to another model would mix two
    models' results, so a refusal is returned as ``(None, "refusal:<category>")`` and the judge routes to
    nobody. `min_timeout` raises the judge's time budget (3 s) for a slower model; the decision time is
    still measured and reported."""

    async def call(prompt, *, max_tokens, purpose, module, tier, timeout):
        try:
            import anthropic
        except ImportError:
            return None, "missing_dependency:anthropic"
        c = client
        if c is None:
            key = _key(api_key_env)
            if not key:
                return None, f"missing_env:{api_key_env}"
            c = anthropic.AsyncAnthropic(api_key=key, max_retries=2)
        try:
            resp = await c.with_options(timeout=max(timeout, min_timeout)).messages.create(
                model=model,
                max_tokens=max(max_tokens, ANTHROPIC_MIN_MAX_TOKENS),
                output_config={"effort": effort},
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APITimeoutError:
            return None, "timeout"
        except anthropic.RateLimitError:
            return None, "http_429"
        except anthropic.APIStatusError as exc:
            return None, f"http_{exc.status_code}"
        except anthropic.APIConnectionError:
            return None, "llm_error:APIConnectionError"
        if resp.stop_reason == "refusal":
            category = getattr(getattr(resp, "stop_details", None), "category", None)
            return None, f"refusal:{category}"
        text = "".join(b.text for b in resp.content if b.type == "text")
        if not text and resp.stop_reason == "max_tokens":
            return None, "max_tokens"
        return text, None

    call.requires_env = None if client is not None else api_key_env
    return call


#: SiliconFlow's cheap default: the open-weight DeepSeek flash model. Intl endpoint; a key from the
#: China site needs @https://api.siliconflow.cn/v1.
SILICONFLOW_DEFAULT_MODEL = "deepseek-ai/DeepSeek-V4.1-Flash"
SILICONFLOW_BASE_URL = "https://api.siliconflow.com/v1"
#: Models that reason whatever enable_thinking says; for them the switch is left out.
_SILICONFLOW_ALWAYS_THINKS = ("moonshotai/Kimi-K2.7-Code",)


def siliconflow_side_call(model: str = SILICONFLOW_DEFAULT_MODEL, *, base_url: str = SILICONFLOW_BASE_URL,
                          api_key_env: str = "SILICONFLOW_API_KEY"):
    """A SideCall backed by SiliconFlow (OpenAI-compatible), with hybrid "thinking" turned off.

    A routing judge wants one short JSON answer; with thinking on, reasoning tokens eat the small
    max_tokens budget and the reply can come back empty."""
    extra = None if model.startswith(_SILICONFLOW_ALWAYS_THINKS) else {"enable_thinking": False}
    return openai_side_call(model, base_url=base_url, api_key_env=api_key_env, extra_body=extra)


#: The System One endpoint the decision-model runs used (OpenRouter). Any server with the same API works: pass
#: its `base_url`, and the `api_key_env` that holds its key.
SYSTEMONE_BASE_URL = "https://openrouter.ai/api/v1"

_OPENROUTER_KEY = object()   # default api_key_env: OPENROUTER_API_KEY, but only for the OpenRouter address


def systemone_decision_call(model: str, *, base_url: str = SYSTEMONE_BASE_URL,
                            api_key_env=_OPENROUTER_KEY, provider: dict | None = None):
    """A DecisionCall backed by a System One endpoint: POST <base_url>/systemone with
    {"model", "state", "questions"} and, when given, `provider` (routing preferences such as
    {"zdr": True}), passed through unchanged. Returns ``(answers, None)`` with the response's `answers` object,
    or ``(None, reason)``: missing_env:<VAR>, http_<code> (a redirect too: it is not followed, so the key is
    not resent elsewhere), timeout, no_answers, decision_error:<type>.

    The key: `api_key_env` names the environment variable that holds it, or None for no key. Left out, it is
    OPENROUTER_API_KEY when `base_url` is OpenRouter's, and no key for any other address: an OpenRouter key is
    never sent to another server unless you name it there.
    Standard library only; never raises. One request, no retry: the judge has a time budget, and `timeout` bounds
    the whole call, so an answer that trickles in after it is a timeout too."""
    if api_key_env is _OPENROUTER_KEY:
        api_key_env = "OPENROUTER_API_KEY" if base_url.rstrip("/") == SYSTEMONE_BASE_URL else None

    async def call(request, *, timeout):
        key = _key(api_key_env)
        if api_key_env and not key:
            return None, f"missing_env:{api_key_env}"
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        try:
            body = {"model": model, **request}
            if provider:                               # None or {} sends no provider object
                body["provider"] = dict(provider)
            # urlopen's timeout is per socket operation; wait_for makes it a limit on the whole call.
            data = await asyncio.wait_for(
                asyncio.to_thread(_post, f"{base_url.rstrip('/')}/systemone", headers, body, timeout), timeout)
        except urllib.error.HTTPError as exc:          # before URLError: it is a subclass
            return None, f"http_{exc.code}"
        except (TimeoutError, asyncio.TimeoutError):   # socket.timeout; wait_for's is a separate class on 3.10
            return None, "timeout"
        except urllib.error.URLError as exc:
            return None, "timeout" if isinstance(exc.reason, TimeoutError) else f"decision_error:{type(exc).__name__}"
        except Exception as exc:                       # unreadable body, unexpected shape: no answer
            return None, f"decision_error:{type(exc).__name__}"
        answers = data.get("answers") if isinstance(data, dict) else None
        if not isinstance(answers, dict) or not answers:
            return None, "no_answers"
        return answers, None

    call.requires_env = api_key_env
    return call


#: Routing preferences the CLI sends to OpenRouter when none are given: zero data retention.
DEFAULT_DECISION_PROVIDER = {"zdr": True}


def decision_call_from_spec(spec: str, *, provider: dict | None = None, key_env: str | None = None):
    """→ a DecisionCall for the CLI. Form: 'decision:<model>[@<base_url>]'. Without a base URL it calls
    OpenRouter, reads OPENROUTER_API_KEY and, unless `provider` is given, asks for zero data retention
    ({"zdr": True}; pass {} to send no routing preferences); `key_env` is not used there. With a base URL it
    sends only the `provider` given, and a key only when `key_env` names the variable that holds it: a key is
    never sent to an address it was not meant for, and a local or self-hosted server needs none."""
    kind, _, rest = spec.partition(":")
    model, _, base = rest.partition("@")
    if kind != "decision" or not model:
        raise ValueError(f"no model named in {spec!r} (use decision:<model>[@<base_url>])")
    if "@" in rest and not base:
        raise ValueError(f"no base URL after @ in {spec!r} (use decision:<model>[@<base_url>])")
    if base:
        return systemone_decision_call(model, base_url=base, api_key_env=key_env, provider=provider)
    return systemone_decision_call(model, provider=DEFAULT_DECISION_PROVIDER if provider is None else provider)


def side_call_from_spec(spec: str):
    """→ a SideCall for the CLI. Forms: 'siliconflow' (default model), 'siliconflow:<model>[@<base_url>]',
    'openai:<model>[@<base_url>]', 'anthropic[:<model>]' (default Claude Opus 5.5)."""
    provider, _, rest = spec.partition(":")
    model, _, base = rest.partition("@")
    forms = ("siliconflow[:<model>[@<base_url>]], openai:<model>[@<base_url>] or anthropic[:<model>]; "
             "with --judge also decision:<model>[@<base_url>], a decision model")
    if provider == "siliconflow":
        return siliconflow_side_call(model or SILICONFLOW_DEFAULT_MODEL, base_url=base or SILICONFLOW_BASE_URL)
    if provider == "openai":
        if not model:
            raise ValueError(f"no model named in {spec!r}: openai has no default model "
                             f"(use openai:<model>[@<base_url>])")
        return openai_side_call(model, **({"base_url": base} if base else {}))
    if provider == "anthropic":
        # A ceiling run: allow the slower model 60 s rather than the judge's 3 s; time is still reported.
        return anthropic_side_call(model or ANTHROPIC_DEFAULT_MODEL, min_timeout=60.0)
    raise ValueError(f"unknown provider in {spec!r} (use {forms})")
