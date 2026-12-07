"""elizaOS shouldRespond adapter: maps elizaOS's decisions to member names, stays silent safely, never raises.

No network: the fake bridge answers in place of Node, and the real-bridge tests replace the model call with
canned replies (`mock_replies`). The real-bridge tests skip when node or the pinned npm packages are missing."""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
import shutil

import pytest

from participation_router.adapters import elizaos
from participation_router.router import AIMember, Message, Room

ROOM = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", "the team's general assistant", True),
                              AIMember("Analyst", "analyst", "works with spreadsheets, numbers and charts")))
HIST = [Message("m1", datetime(2026, 11, 12, 9, 0), "Maya", False, "@Assistant roadmap?"),
        Message("m2", datetime(2026, 11, 12, 9, 1), "Assistant", True, "SSO and the audit log.")]


def _msg(text, quote_of=None):
    return Message("m3", datetime(2026, 11, 12, 9, 2), "Maya", False, text, quote_of=quote_of)


class FakeBridge:
    def __init__(self, out=None, exc=None):
        self.out, self.exc, self.reqs = out, exc, []

    async def ask(self, req):
        self.reqs.append(req)
        if self.exc:
            raise self.exc
        return self.out


def _choose(router, msg):
    return asyncio.run(router.choose(ROOM, HIST, msg))


def test_maps_respond_to_member_names_and_counts_calls():
    out = {"results": [{"name": "Assistant", "respond": True, "decision": "RESPOND", "called_model": True},
                       {"name": "Analyst", "respond": False, "decision": "IGNORE", "called_model": True}]}
    bridge = FakeBridge(out)
    c = _choose(elizaos.ElizaShouldRespond(bridge), _msg("and January?"))
    assert c.members == ["Assistant"] and c.model_calls == 2
    assert "Analyst:IGNORE" in c.note
    req = bridge.reqs[0]
    assert req["model"] == {"name": "deepseek-ai/DeepSeek-V4.1-Flash", "base_url": "https://api.siliconflow.com/v1",
                            "extra_body": {"enable_thinking": False}}
    assert [m["sender"] for m in req["messages"]] == ["Maya", "Assistant", "Maya"]


def test_nobody_when_all_ignore_or_stop():
    out = {"results": [{"name": "Assistant", "respond": False, "decision": "STOP", "called_model": True},
                       {"name": "Analyst", "respond": False, "decision": "IGNORE", "called_model": True}]}
    assert _choose(elizaos.ElizaShouldRespond(FakeBridge(out)), _msg("别回了")).members == []


@pytest.mark.parametrize("bridge", [FakeBridge(exc=RuntimeError("boom")), FakeBridge({"error": "bad json"})])
def test_bridge_failure_is_an_error_not_a_choice(bridge):
    c = _choose(elizaos.ElizaShouldRespond(bridge), _msg("hi"))
    assert c.members == [] and c.note.startswith("error:bridge")


def test_platform_mention_and_reply_flags():
    bridge = FakeBridge({"results": []})
    text = "@analyst chart it, not `@assistant` or a@assistant.example.com"
    _choose(elizaos.ElizaShouldRespond(bridge), _msg(text, "m2"))
    agents = {a["name"]: a for a in bridge.reqs[0]["agents"]}
    assert agents["Analyst"] == {"name": "Analyst", "mention": True, "reply": False}
    assert agents["Assistant"] == {"name": "Assistant", "mention": False, "reply": True}


def test_routers_offers_one_router_that_can_stay_silent():
    (r,) = elizaos.routers(bridge=FakeBridge())
    assert r.uses_model and r.name == "elizaOS shouldRespond"


# ---- the real Node bridge, with the model call replaced by canned replies

needs_node = pytest.mark.skipif(
    shutil.which("node") is None or not (elizaos.BRIDGE_DIR / "node_modules" / "@elizaos" / "core").exists(),
    reason="node or the pinned @elizaos packages are not installed (npm ci --ignore-scripts --prefix adapters/elizaos)")


class MockedModel(elizaos.NodeBridge):
    def __init__(self, replies):
        super().__init__()
        self.replies = replies

    def _ask(self, req):
        return super()._ask({**req, "mock_replies": self.replies, "debug": True})


def _xml(name, action):
    return f"<response><name>{name}</name><reasoning>r</reasoning><action>{action}</action></response>"


@needs_node
def test_real_bridge_parses_elizaos_xml_and_survives_a_model_error():
    bridge = MockedModel({"Assistant": _xml("Assistant", "RESPOND"), "Analyst": {"error": "http_500"}})
    try:
        out = asyncio.run(bridge.ask(elizaos.ElizaShouldRespond(bridge).request(ROOM, HIST, _msg("and January?"))))
        c = _choose(elizaos.ElizaShouldRespond(bridge), _msg("and January?"))
    finally:
        bridge.close()
    by = {r["name"]: r for r in out["results"]}
    assert "Decide on behalf of Assistant" in by["Assistant"]["prompt"]   # elizaOS's own template
    assert "Maya: and January?" in by["Assistant"]["prompt"]               # recent messages, elizaOS-formatted
    assert c.members == ["Assistant"] and c.model_calls == 2 and "Analyst:ERROR(http_500)" in c.note
    assert c.note.startswith("error:agent")                                 # a failed member call is an error


@needs_node
def test_real_bridge_mention_bypasses_the_model_and_stop_replies_as_shipped():
    bridge = MockedModel({"Assistant": _xml("Assistant", "STOP"), "Analyst": "no xml at all"})
    try:
        c = _choose(elizaos.ElizaShouldRespond(bridge), _msg("@analyst chart Q3"))
        stop = _choose(elizaos.ElizaShouldRespond(bridge), _msg("stop it"))
    finally:
        bridge.close()
    # Analyst is mentioned, so elizaOS's bypass answers without a model call; the mocked Assistant says STOP
    assert "Analyst" in c.members and c.model_calls == 1 and "Analyst:bypass" in c.note
    # @elizaos/core 1.7.2 keeps only IGNORE / NONE silent, so STOP goes on to a reply; an unparsed reply is silent
    assert stop.members == ["Assistant"] and "Assistant:STOP" in stop.note and "Analyst:UNPARSED" in stop.note


def test_anthropic_profile_sends_the_opus_judge_settings_to_the_bridge():
    bridge = FakeBridge({"results": []})
    r = elizaos.ElizaShouldRespond(bridge, profile="anthropic")
    _choose(r, _msg("hi"))
    assert r.name == "elizaOS shouldRespond · Claude Opus 5.5"
    assert bridge.reqs[0]["model"] == {"provider": "anthropic", "name": "claude-opus-5-5", "effort": "low",
                                       "min_max_tokens": 4000}


def test_bridge_dir_defaults_to_the_checkout():
    if not (elizaos.BRIDGE_DIR / "bridge.mjs").is_file():
        pytest.skip("the Node bridge is in the repository, not in the source distribution")
    assert elizaos.resolve_bridge_dir() == elizaos.BRIDGE_DIR
    assert (elizaos.BRIDGE_DIR / "bridge.mjs").is_file()


def test_bridge_dir_from_the_environment_or_the_argument(tmp_path, monkeypatch):
    (tmp_path / "bridge.mjs").write_text("// stand-in\n", encoding="utf-8")
    monkeypatch.setenv(elizaos.BRIDGE_DIR_ENV, str(tmp_path))
    assert elizaos.resolve_bridge_dir() == tmp_path
    assert elizaos.NodeBridge().dir == tmp_path
    monkeypatch.delenv(elizaos.BRIDGE_DIR_ENV)
    assert elizaos.NodeBridge(tmp_path).dir == tmp_path


def test_missing_bridge_fails_with_instructions(tmp_path, monkeypatch):
    """An installed wheel has no adapters/elizaos next to it: say so, and name the variable to set."""
    monkeypatch.setenv(elizaos.BRIDGE_DIR_ENV, str(tmp_path / "nowhere"))
    with pytest.raises(FileNotFoundError) as exc:
        elizaos.routers()
    text = str(exc.value)
    assert elizaos.BRIDGE_DIR_ENV in text and "adapters/elizaos" in text and "not part of the installed package" in text
    monkeypatch.delenv(elizaos.BRIDGE_DIR_ENV)
    monkeypatch.setattr(elizaos, "BRIDGE_DIR", tmp_path / "site-packages" / "adapters" / "elizaos")
    with pytest.raises(FileNotFoundError, match=elizaos.BRIDGE_DIR_ENV):
        elizaos.NodeBridge()


def test_benchmark_run_reports_a_missing_bridge_without_a_traceback(tmp_path, monkeypatch, capsys):
    from participation_router.benchmark import main

    root = Path(__file__).resolve().parents[1]      # the checkout, also when the package is installed elsewhere
    monkeypatch.setenv(elizaos.BRIDGE_DIR_ENV, str(tmp_path / "nowhere"))
    code = main(["run", "--chats", str(root / "chats"), "--labels", str(root / "benchmark/practice/labels.jsonl"),
                 "--no-baselines", "--oss", "elizaos"])
    out = capsys.readouterr().out
    assert code == 2 and "--oss elizaos" in out and elizaos.BRIDGE_DIR_ENV in out
