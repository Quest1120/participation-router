"""`decide` rejects input it cannot route correctly, with a message, and leaves valid input alone."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from participation_router.baselines import mention_followup_baseline
from participation_router.judge import decide_resolved
from participation_router.router import AIMember, Message, Room, decide

T0 = datetime(2026, 11, 12, 10, 0)
ROOM = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", default=True), AIMember("Analyst", "analyst")))


def _msg(text, *, ts=T0, sender="Maya", ai=False, id="m1"):
    return Message(id, ts, sender, ai, text)


def test_handle_matches_whatever_its_case():
    room = Room(("Maya",), (AIMember("Helper", "Helper", default=True),))
    dec = decide(_msg("@Helper do it"), room, [])
    assert (dec.responders, dec.decided_by) == (["Helper"], "rule 1")
    assert decide(_msg("@helper do it"), room, []).responders == ["Helper"]
    assert room.by_handle("HELPER").name == "Helper"


def test_mixed_case_handle_in_the_mention_baseline():
    room = Room(("Maya",), (AIMember("Helper", "Helper", default=True),))
    history = [_msg("@Helper chart it"),
               _msg("Here.", ts=T0 + timedelta(seconds=10), sender="Helper", ai=True, id="m2")]
    follow = _msg("and by region?", ts=T0 + timedelta(seconds=30), id="m3")
    got = mention_followup_baseline(follow, room, history)
    assert (got.responders, got.mode) == (["Helper"], "assess_followup")


def test_mixed_timezone_awareness_is_a_value_error():
    history = [_msg("hello", id="m0")]
    aware = _msg("anyone?", ts=T0.replace(tzinfo=timezone.utc) + timedelta(minutes=1))
    with pytest.raises(ValueError, match="timezone-aware and naive"):
        decide(aware, ROOM, history)
    # all aware, or all naive, is fine
    history = [_msg("hello", ts=T0.replace(tzinfo=timezone.utc), id="m0")]
    assert decide(aware, ROOM, history).decided_by


def test_an_ai_members_message_is_not_routed():
    with pytest.raises(ValueError, match="only people's messages are routed"):
        decide(_msg("Here is the chart.", sender="Analyst", ai=True), ROOM, [])


def test_a_room_without_ai_members_is_rejected():
    with pytest.raises(ValueError, match="no AI members"):
        decide(_msg("hi @assistant"), Room(("Maya", "Tom"), ()), [])


@pytest.mark.parametrize("handle", ["@assistant", ""])
def test_a_handle_that_can_never_match_is_rejected(handle):
    with pytest.raises(ValueError, match="handle"):
        decide(_msg("@assistant hi"), Room(("Maya",), (AIMember("Assistant", handle),)), [])


@pytest.mark.parametrize("msg, room, history, text", [
    ({"text": "hi"}, ROOM, [], "msg must be a Message"),
    (_msg("hi"), {"people": []}, [], "room must be a Room"),
    (_msg("hi"), ROOM, None, "history must be a list"),
    (_msg("hi"), ROOM, "earlier text", "history must be a list"),
    (_msg("hi"), ROOM, [{"text": "x"}], "history must contain Message"),
    (_msg("hi", ts="2026-11-12T10:00:00"), ROOM, [], "ts must be a datetime"),
    (_msg(None), ROOM, [], "text must be a str"),
    (_msg("hi"), Room(("Maya",), ("assistant",)), [], "AIMember objects"),
    (_msg("hi"), Room(("Maya",), "assistant"), [], "must be tuples"),
])
def test_wrong_types_are_a_type_error_with_a_message(msg, room, history, text):
    with pytest.raises(TypeError, match=text):
        decide(msg, room, history)


def test_decide_resolved_validates_before_any_model_call():
    calls = []

    async def side_call(prompt, **kw):
        calls.append(prompt)
        return '{"who": "nobody", "confidence": 0.9, "reason": "x"}', None

    with pytest.raises(ValueError):
        asyncio.run(decide_resolved(_msg("hi"), Room(("Maya",), ()), [], side_call=side_call))
    assert calls == []


def test_valid_input_is_unchanged():
    # lists for people / members and a tuple for history are accepted, as before
    room = Room(["Maya", "Tom"], [AIMember("Assistant", "assistant", default=True)])
    history = (_msg("@assistant roadmap?", id="m0"),)
    dec = decide(_msg("@assistant and the audit log?", ts=T0 + timedelta(minutes=1)), room, history)
    assert (dec.responders, dec.mode, dec.decided_by) == (["Assistant"], "reply", "rule 1")


def test_decide_resolved_rejects_a_bad_history_the_way_decide_does():
    for bad in ("abc", [None], None):
        with pytest.raises(TypeError):
            decide(_msg("hi"), ROOM, bad)
        with pytest.raises(TypeError):
            asyncio.run(decide_resolved(_msg("hi"), ROOM, bad))


def test_two_members_with_the_same_name_are_rejected():
    # Decision.responders lists names and hosts resolve them with Room.by_name, so two members named "Bot"
    # would let the wrong agent answer.
    room = Room(("Maya",), (AIMember("Bot", "a", default=True), AIMember("bot", "b")))
    with pytest.raises(ValueError, match="share the name 'bot'"):
        decide(_msg("@b hi"), room, [])
    spaced = Room(("Maya",), (AIMember("Bot", "a", default=True), AIMember("Bot ", "b")))
    with pytest.raises(ValueError, match="share the name"):
        decide(_msg("@b hi"), spaced, [])


def test_two_handles_that_differ_only_in_case_are_rejected():
    room = Room(("Maya",), (AIMember("Analyst", "DataBot", default=True), AIMember("B", "databot")))
    with pytest.raises(ValueError, match="share the handle 'databot'"):
        decide(_msg("@databot hi"), room, [])
