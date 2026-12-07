"""Microsoft Agent Framework adapter: no network. The model is a fake HTTP transport behind the real client."""

import asyncio
from datetime import datetime
import json

import pytest

pytest.importorskip("agent_framework_orchestrations")
pytest.importorskip("agent_framework_openai")

from openai.types.chat import ChatCompletion  # noqa: E402

from participation_router.adapters import maf  # noqa: E402
from participation_router.router import AIMember, Message, Room  # noqa: E402

ROOM = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", "general assistant", True),
                              AIMember("Analyst", "analyst", "numbers and charts")))
HIST = [Message("m1", datetime(2026, 11, 18, 9, 0), "Maya", False, "morning all")]
MSG = Message("m2", datetime(2026, 11, 18, 9, 1), "Tom", False, "@analyst chart Q3", attachments=("q3.xlsx",))


class _Fake:
    """Stands in for AsyncOpenAI: records each request body and answers `reply` (an int = HTTP error)."""

    def __init__(self, reply, seen):
        self.reply, self.seen = reply, seen
        self.chat = self.completions = self
        self.base_url = "https://example.invalid/v1"

    async def create(self, **body):
        self.seen.append({**{k: v for k, v in body.items() if k != "extra_body"}, **body.get("extra_body", {})})
        if isinstance(self.reply, int):
            raise RuntimeError(f"http {self.reply}")
        content = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        return ChatCompletion.model_validate({
            "id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}]})


def _factory(reply, seen):
    return lambda: maf.OpenAIChatCompletionClient(model=maf.SILICONFLOW_DEFAULT_MODEL, async_client=_Fake(reply, seen))


def _pick(name):
    return {"terminate": False, "reason": "r", "next_speaker": name, "final_message": None}


def _run(router):
    return asyncio.run(router.choose(ROOM, HIST, MSG))


def test_maps_first_pick_to_member_name_and_sends_room_and_history():
    seen = []
    as_shipped, seat = maf.routers(client_factory=_factory(_pick("Analyst"), seen))
    c = _run(as_shipped)
    assert c.members == ["Analyst"] and c.model_calls == 1
    assert len(seen) == 1                                  # stops after the first pick
    body = seen[0]
    assert body["model"] == "deepseek-ai/DeepSeek-V4.1-Flash" and body["enable_thinking"] is False
    text = json.dumps(body["messages"], ensure_ascii=False)
    assert "Maya: morning all" in text and "Tom: @analyst chart Q3" in text and "q3.xlsx" in text
    assert "Analyst: numbers and charts (@analyst)" in text and "nobody: leave it" not in text
    assert _run(seat).members == ["Analyst"]


def test_nobody_seat_and_terminate_give_nobody():
    seen = []
    _, seat = maf.routers(client_factory=_factory(_pick("nobody"), seen))
    c = _run(seat)
    assert c.members == [] and c.note == "picked:nobody"
    assert "nobody: leave it to the people" in json.dumps(seen[0]["messages"])
    term = {"terminate": True, "reason": "people chatting", "next_speaker": None, "final_message": None}
    as_shipped, _ = maf.routers(client_factory=_factory(term, []))
    c = _run(as_shipped)
    assert c.members == [] and c.note == "terminate"


@pytest.mark.parametrize("reply", [500, _pick("Ghost"), "not json"])
def test_model_error_gives_nobody_with_note(reply):
    for router in maf.routers(client_factory=_factory(reply, [])):
        c = _run(router)
        assert c.members == [] and c.note.startswith("error:")


def test_anthropic_profile_uses_the_opus_judge_settings():
    shipped, seat = maf.routers(profile="anthropic")
    assert shipped.name.endswith("· Claude Opus 5.5") and seat.name.endswith("· Claude Opus 5.5")
    assert shipped.options == {"max_tokens": 4000, "output_config": {"effort": "low"}}


def test_anthropic_profile_without_a_key_is_an_error(monkeypatch):
    pytest.importorskip("agent_framework_anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = _run(maf.MafGroupChat(profile="anthropic"))
    assert c.members == [] and c.note == "error:RuntimeError"
