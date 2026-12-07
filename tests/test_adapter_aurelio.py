"""Aurelio semantic-router adapter: member-name mapping, the nobody seat, and errors, with no network."""

from __future__ import annotations

import asyncio
from datetime import datetime
import re
import zlib

import pytest

pytest.importorskip("semantic_router")

from semantic_router.encoders import DenseEncoder  # noqa: E402

from participation_router.adapters import aurelio  # noqa: E402
from participation_router.router import AIMember, Message, Room  # noqa: E402

ROOM = Room(people=("Maya", "Tom"), ai_members=(
    AIMember("Assistant", "assistant", "the workspace's default assistant", default=True),
    AIMember("Analyst", "analyst", "works with spreadsheets, numbers and charts"),
))


class BagOfWords(DenseEncoder):
    """A stub encoder: hashed word counts, so texts that share words are close. No network."""

    name: str = "stub"
    calls: int = 0
    fail: bool = False

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * 64
        for w in re.findall(r"\w+", text.lower()):
            v[zlib.crc32(w.encode()) % 64] += 1.0
        return v

    def __call__(self, docs):
        self.calls += 1
        if self.fail:
            raise RuntimeError("embedding endpoint down")
        return [self._vec(d) for d in docs]

    async def acall(self, docs):
        return self(docs)


def _msg(text: str) -> Message:
    return Message("m1", datetime(2026, 11, 18, 9, 0), "Maya", False, text)


def _choose(router, text: str):
    return asyncio.run(router.choose(ROOM, [], _msg(text)))


def test_utterances_come_from_name_and_description_only():
    assert aurelio.utterances("Analyst", "works with charts") == ["works with charts", "Analyst",
                                                                  "Analyst: works with charts"]
    assert aurelio.utterances("Bot", "") == ["Bot"]


def test_maps_the_top_route_to_the_member_name():
    shipped, seat = aurelio.routers(encoder_factory=BagOfWords)
    assert shipped.name == "Aurelio Semantic Router (as shipped)" and shipped.uses_model
    c = _choose(shipped, "Analyst can you do the spreadsheets and charts")
    assert c.members == ["Analyst"] and c.model_calls == 2      # build the index + embed the message
    assert _choose(seat, "Analyst can you do the spreadsheets and charts").members == ["Analyst"]


def test_as_shipped_always_picks_someone_and_the_seat_means_nobody():
    shipped, seat = aurelio.routers(encoder_factory=BagOfWords)
    assert _choose(shipped, "leave it to the people").members != []
    c = _choose(seat, "leave it to the people, nobody")
    assert c.members == [] and c.note.startswith("nobody seat")


def test_index_is_built_once_per_chat():
    enc = BagOfWords()
    r = aurelio.AurelioSemanticRouter(encoder_factory=lambda: enc)
    _choose(r, "charts please")
    assert _choose(r, "more charts").model_calls == 1
    r.reset()
    assert _choose(r, "more charts").model_calls == 2


def test_empty_text_gets_nobody():
    shipped, _ = aurelio.routers(encoder_factory=BagOfWords)
    assert _choose(shipped, "").members == []


def test_model_error_gives_nobody_with_a_note():
    enc = BagOfWords()
    r = aurelio.AurelioSemanticRouter(encoder_factory=lambda: enc)
    _choose(r, "charts")
    enc.fail = True
    c = _choose(r, "charts")
    assert c.members == [] and c.note == "error:RuntimeError" and r.errors == 1


def test_missing_key_or_build_error_gives_nobody(monkeypatch):
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    c = _choose(aurelio.AurelioSemanticRouter(), "charts")      # real OpenAIEncoder refuses an empty key
    assert c.members == [] and c.note.startswith("error:")


def test_utterances_add_the_handle_for_every_member():
    assert aurelio.utterances("Analyst", "works with charts", "analyst")[-1] == "@analyst"


def test_never_falls_back_to_openai_api_key(monkeypatch):
    # OpenAIEncoder reads OPENAI_API_KEY when given no key; that key must never be sent to SiliconFlow.
    monkeypatch.delenv("SILICONFLOW_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-must-not-leak")
    seen = {}
    monkeypatch.setattr(aurelio, "OpenAIEncoder", lambda **kw: seen.update(kw))
    c = _choose(aurelio.AurelioSemanticRouter(), "charts")
    assert seen == {} and c.members == [] and c.note == "error:RuntimeError"
