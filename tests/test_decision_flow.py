"""The three judge tiers in `decide_resolved`: the rules, the decision model, then the LLM judge as its fallback
or escalation. Fake calls only; a fake clock stands in for a slow call where the time budget matters.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import pytest

from participation_router import judge, router
from participation_router.decision import DECISION_TIMEOUT_S, build_decision_request, member_questions
from participation_router.judge import candidates, decide_resolved, judge_inputs
from participation_router.records import build_record
from participation_router.router import AIMember, Message, Room, decide, history_before

ROOM = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "coordinates the team", True),
     AIMember("Analyst", "analyst", "analyses data")),
)
THREE = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "coordinates the team", True, ref="mr_assistant"),
     AIMember("Analyst", "analyst", "analyses data", ref="mr_analyst"),
     AIMember("Writer", "writer", "drafts text", ref="mr_writer")),
)
SOLO = Room(("Maya",), (AIMember("Assistant", "assistant", "general help", True),
                        AIMember("Analyst", "analyst", "analyses data")))
T0 = datetime(2026, 11, 12, 9, 0)


def _unclear_message():
    """History with an old AI reply + a plain later message = rule 8 (unclear → needs judge)."""
    history = [Message("a1", T0, "Assistant", True, "Here is the summary you asked for.")]
    msg = Message("m1", T0 + timedelta(minutes=10), "Maya", False, "what did the last run show?")
    return msg, history


def _solo(text, history=(), minutes=0, sender="Maya", **kw):
    return Message("m9", T0 + timedelta(minutes=minutes), sender, False, text, **kw), list(history)


def _spread(room, given: dict) -> dict:
    """`given` plus the other offered options, sharing 1 − sum(given) evenly (judge order kept)."""
    rest = [c for c in candidates(room) if c not in given]
    share = (1.0 - sum(given.values())) / len(rest) if rest else 0.0
    return {c: given.get(c, share) for c in candidates(room)}


def _decision(room, who: dict | None = None, yes: dict | None = None, error: str | None = None,
              raises: bool = False, sink: dict | None = None):
    """A fake DecisionCall: `who` = probabilities by option label, `yes` = yes probability by member name."""
    keys = {name: key for key, name in member_questions(room).items()}

    async def call(request, *, timeout):
        if sink is not None:
            sink.setdefault("calls", 0)
            sink.update(request=request, timeout=timeout, calls=sink["calls"] + 1)
        if raises:
            raise RuntimeError("boom")
        if error is not None:
            return None, error
        answers = {"who": {"type": "choice", "probabilities": who}}
        for name, p in (yes or {}).items():
            answers[keys[name]] = {"type": "noul", "noul": p}
        return answers, None
    return call


def _side_call(reply: str | None, error: str | None = None, sink: list | None = None):
    # arg names match the SideCall protocol, as a host's real function would have them.
    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        if sink is not None:
            sink.append(timeout)
        return reply, error
    return side_call


ANALYST = '{"who": "Analyst", "confidence": 0.9, "reason": "asks about the data run"}'
ASSISTANT = '{"who": "Assistant", "confidence": 0.9, "reason": "needs coordination"}'


def _run(msg, room, history, **kw):
    return asyncio.run(decide_resolved(msg, room, history, **kw))


def _fake_clock(monkeypatch, times):
    ticks = iter(times)
    monkeypatch.setattr(judge, "_clock", lambda: next(ticks))


# ---------------------------------------------------------------- the decision model decides

def test_a_rule_decision_makes_no_call():
    msg = Message("m1", T0, "Maya", False, "@analyst what is the trend?")
    sink: dict = {}
    d, v = _run(msg, ROOM, [], decision_call=_decision(ROOM, error="unused", sink=sink))
    assert d.decided_by != "needs judge" and d.responders == ["Analyst"]
    assert sink == {} and v is None and "decision" not in d.signals


def test_decision_picks_and_lands_on_signals():
    msg, history = _unclear_message()
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, _spread(ROOM, {"Analyst": 0.9})))
    assert d.responders == ["Analyst"] and d.decided_by == "judge" and d.model_tier == "cheap"
    assert d.signals["decision"] == {"engine": "decision", "p_top": 0.9,
                                     "p_margin": pytest.approx(0.9 - 0.1 / 3), "options": 4, "also": [],
                                     "fallback": None}
    assert v.who == "Analyst" and v.probabilities == _spread(ROOM, {"Analyst": 0.9})


def test_also_follows_the_pick_in_responders():
    msg, history = _unclear_message()
    call = _decision(THREE, _spread(THREE, {"Analyst": 0.8}), yes={"Analyst": 0.99, "Writer": 0.99})
    d, _v = _run(msg, THREE, history, decision_call=call)
    assert d.responders == ["Analyst", "Writer"]
    assert d.signals["decision"]["also"] == ["Writer"] and "also Writer" in d.reason


def test_one_person_room_a_person_goes_to_the_default_member():
    msg, history = _solo("what time do the kids finish swimming on thursday")
    call = _decision(SOLO, _spread(SOLO, {"a person": 0.9}), yes={"Assistant": 0.99, "Analyst": 0.99})
    d, v = _run(msg, SOLO, history, decision_call=call)
    assert v.who == "a person"
    assert d.responders == ["Assistant"] and d.signals["decision"]["also"] == []
    assert d.signals["fallback_used"] is True


def test_the_decision_call_gets_the_built_request_and_its_timeout():
    msg, history = _unclear_message()
    sink: dict = {}
    _run(msg, ROOM, history, decision_call=_decision(ROOM, _spread(ROOM, {"Analyst": 0.9}), sink=sink))
    h = history_before(msg, history)
    assert sink["request"] == build_decision_request(msg, ROOM, **judge_inputs(msg, ROOM, h, decide(msg, ROOM, h)))
    assert sink["timeout"] == DECISION_TIMEOUT_S == 2.0


# ---------------------------------------------------------------- failures and the LLM fallback

def test_a_failed_decision_falls_back_to_the_llm():
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="http_503"),
                 side_call=_side_call(ANALYST, sink=timeouts))
    assert d.responders == ["Analyst"]
    info = d.signals["decision"]
    assert info["engine"] == "decision+llm" and info["fallback"] == "http_503" and info["p_top"] is None
    assert len(timeouts) == 1 and 1.0 <= timeouts[0] <= 3.0


def test_a_raising_decision_call_is_a_failure():
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, raises=True),
                 side_call=_side_call(ANALYST, sink=timeouts))
    assert d.signals["decision"]["fallback"] == "decision_error:RuntimeError"
    assert len(timeouts) == 1 and d.responders == ["Analyst"]


def test_an_unknown_option_falls_back_to_the_llm():
    msg, history = _unclear_message()
    who = {**_spread(ROOM, {"Analyst": 0.8}), "Bob": 0.0}
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, who), side_call=_side_call(ANALYST, sink=timeouts))
    assert d.signals["decision"]["fallback"] == "option_mismatch" and len(timeouts) == 1


@pytest.mark.parametrize("who", [{"Assistant": 0.0, "Analyst": 0.0, "a person": 0.0, "nobody": 0.0},
                                 {"nobody": 0.0}, {"Analyst": 0.2}])
def test_a_degenerate_answer_is_a_failure_not_nobody(who):
    msg, history = _unclear_message()
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, who), side_call=_side_call(ANALYST))
    info = d.signals["decision"]
    assert d.responders == ["Analyst"] and info["engine"] == "decision+llm"
    assert info["fallback"] in ("malformed_answer", "option_mismatch") and info["p_top"] is None

    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, who))
    assert v.fallback_reason in ("malformed_answer", "option_mismatch")
    assert d.responders == [] and d.signals["decision"]["p_top"] is None


def test_both_failing_routes_to_nobody():
    msg, history = _unclear_message()
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="http_503"),
                side_call=_side_call(None, error="rate_limited"))
    assert d.responders == [] and d.mode == "silent"
    assert v.fallback_reason == "rate_limited" and d.signals["decision"]["fallback"] == "http_503"


def test_a_failed_decision_without_a_side_call_is_nobody():
    msg, history = _unclear_message()
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="timeout"))
    info = d.signals["decision"]
    assert info["engine"] == "decision" and info["fallback"] == "timeout"
    assert d.responders == [] and v.fallback_reason == "timeout"


def test_no_llm_when_less_than_a_second_is_left(monkeypatch):
    _fake_clock(monkeypatch, [0.0, 2.5])
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="http_503"),
                 side_call=_side_call(ANALYST, sink=timeouts))
    assert timeouts == [] and d.signals["decision"]["engine"] == "decision" and d.responders == []


@pytest.mark.parametrize("elapsed", [2.05, 2.3])
def test_a_timed_out_decision_gets_no_llm_fallback(monkeypatch, elapsed):
    _fake_clock(monkeypatch, [0.0, elapsed])
    msg, history = _unclear_message()
    timeouts: list = []
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="timeout"),
                side_call=_side_call(ANALYST, sink=timeouts))
    info = d.signals["decision"]
    assert timeouts == [] and info["engine"] == "decision" and info["fallback"] == "timeout"
    assert d.responders == [] and v.fallback_reason == "timeout"


def test_a_slow_failure_under_two_seconds_still_falls_back(monkeypatch):
    _fake_clock(monkeypatch, [0.0, 1.5])
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="http_502"),
                 side_call=_side_call(ANALYST, sink=timeouts))
    assert len(timeouts) == 1 and timeouts[0] == pytest.approx(1.5)
    info = d.signals["decision"]
    assert info["engine"] == "decision+llm" and info["fallback"] == "http_502" and d.responders == ["Analyst"]


# ---------------------------------------------------------------- escalation

def test_escalation_is_off_by_default():
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, _spread(ROOM, {"Analyst": 0.3})),
                 side_call=_side_call(ASSISTANT, sink=timeouts))
    assert timeouts == [] and d.responders == ["Analyst"] and d.signals["decision"]["engine"] == "decision"


def test_escalation_below_the_setting_asks_the_llm_and_its_answer_wins():
    msg, history = _unclear_message()
    call = _decision(THREE, _spread(THREE, {"Analyst": 0.3}), yes={"Writer": 0.99})
    d, v = _run(msg, THREE, history, decision_call=call, side_call=_side_call(ASSISTANT), escalate_below=0.5)
    info = d.signals["decision"]
    assert d.responders == ["Assistant"] and v.who == "Assistant"
    assert info["engine"] == "decision+llm" and info["fallback"] is None and info["also"] == []


def test_a_failed_escalation_keeps_the_decision():
    msg, history = _unclear_message()
    call = _decision(THREE, _spread(THREE, {"Analyst": 0.3}), yes={"Writer": 0.99})
    d, v = _run(msg, THREE, history, decision_call=call, side_call=_side_call(None, error="http_500"),
                escalate_below=0.5)
    info = d.signals["decision"]
    assert d.responders == ["Analyst", "Writer"] and v.who == "Analyst"
    assert info["fallback"] == "escalation_failed:http_500" and info["engine"] == "decision+llm"


def test_escalate_below_one_escalates_every_answer():
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, _spread(ROOM, {"Analyst": 0.99})),
                 side_call=_side_call(ANALYST, sink=timeouts), escalate_below=1.0)
    assert len(timeouts) == 1 and d.signals["decision"]["engine"] == "decision+llm"


# ---------------------------------------------------------------- the old path and the records

def test_the_llm_only_path_is_unchanged():
    msg, history = _unclear_message()
    timeouts: list = []
    d, v = _run(msg, ROOM, history, side_call=_side_call(ANALYST, sink=timeouts))
    assert "decision" not in d.signals and timeouts == [3.0]
    assert d.signals == decide(msg, ROOM, history_before(msg, history)).signals
    assert v.probabilities is None and v.member_yes is None and d.responders == ["Analyst"]


def test_the_rules_decision_is_not_mutated(monkeypatch):
    bases = []

    def spy(*args, **kw):
        bases.append(decide(*args, **kw))
        return bases[-1]

    monkeypatch.setattr(router, "decide", spy)
    msg, history = _unclear_message()
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, _spread(ROOM, {"Analyst": 0.9})))
    assert len(bases) == 1 and "decision" in d.signals and "decision" not in bases[0].signals


def test_record_stores_also_by_member_ref():
    msg, history = _unclear_message()
    call = _decision(THREE, _spread(THREE, {"Analyst": 0.8}), yes={"Writer": 0.99})
    d, v = _run(msg, THREE, history, decision_call=call)
    record = build_record(msg, THREE, history, d, judge=v)
    assert record.signals["decision"]["also"] == ["mr_writer"]
    assert record.responders == ["mr_analyst", "mr_writer"]
    assert d.signals["decision"]["also"] == ["Writer"]           # the decision itself keeps names


# ---------------------------------------------------------------- edges of the failure handling

def test_a_member_named_like_an_option_is_a_failure_not_an_exception():
    room = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", "coordinates the team", True),
                                  AIMember(" Nobody ", "nobody", "says nothing")))
    msg, history = _unclear_message()
    sink: dict = {}
    d, v = _run(msg, room, history, decision_call=_decision(room, error="unused", sink=sink))
    assert sink == {} and d.responders == [] and v.fallback_reason == "reserved_member_name"
    assert d.signals["decision"]["fallback"] == "reserved_member_name"


def test_a_request_that_cannot_be_built_falls_back_to_the_llm(monkeypatch):
    from participation_router import decision as decision_model

    def broken(*args, **kw):
        raise TypeError("bad host object")

    monkeypatch.setattr(decision_model, "build_decision_request", broken)
    msg, history = _unclear_message()
    sink: dict = {}
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="unused", sink=sink),
                 side_call=_side_call(ANALYST, sink=timeouts))
    assert sink == {} and len(timeouts) == 1 and d.responders == ["Analyst"]
    assert d.signals["decision"]["fallback"] == "build_error:TypeError"


def test_an_empty_failure_reason_is_still_a_failure():
    msg, history = _unclear_message()
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error=""))
    assert d.responders == [] and v.fallback_reason == "decision_error:empty_reason"
    assert d.signals["decision"]["fallback"] == "decision_error:empty_reason"


def test_an_answer_that_raises_when_read_is_a_failure():
    class Exploding(dict):
        def get(self, key, default=None):
            raise RuntimeError("unreadable")

    async def call(request, *, timeout):
        return Exploding(who={}), None

    msg, history = _unclear_message()
    d, v = _run(msg, ROOM, history, decision_call=call)
    assert d.responders == [] and v.fallback_reason == "decision_error:RuntimeError"


def test_a_huge_integer_probability_is_a_failure_not_an_exception():
    msg, history = _unclear_message()
    who = {"Assistant": 0.1, "Analyst": 0.7, "a person": 0.1, "nobody": 10**400}
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, who, yes={"Assistant": 10**400}))
    assert d.responders == [] and v.fallback_reason == "malformed_answer"


def test_the_llm_still_runs_with_exactly_one_second_left(monkeypatch):
    _fake_clock(monkeypatch, [0.0, 2.0])
    msg, history = _unclear_message()
    timeouts: list = []
    d, _v = _run(msg, ROOM, history, decision_call=_decision(ROOM, error="http_503"),
                 side_call=_side_call(ANALYST, sink=timeouts))
    assert timeouts == [pytest.approx(1.0)] and d.responders == ["Analyst"]


def test_an_unsure_llm_answer_replaces_the_escalated_decision():
    msg, history = _unclear_message()
    unsure = '{"who": "Assistant", "confidence": 0.3, "reason": "could be anyone"}'
    call = _decision(THREE, _spread(THREE, {"Analyst": 0.3}), yes={"Writer": 0.99})
    d, v = _run(msg, THREE, history, decision_call=call, side_call=_side_call(unsure), escalate_below=0.5)
    info = d.signals["decision"]
    assert d.responders == [] and v.fallback_reason == "unsure"
    assert info["engine"] == "decision+llm" and info["fallback"] is None and info["also"] == []


def test_escalate_below_one_escalates_a_certain_answer_too():
    msg, history = _unclear_message()
    who = {"Assistant": 0.0, "Analyst": 1.0, "a person": 0.0, "nobody": 0.0}
    timeouts: list = []
    d, v = _run(msg, ROOM, history, decision_call=_decision(ROOM, who),
                side_call=_side_call(ASSISTANT, sink=timeouts), escalate_below=1.0)
    assert len(timeouts) == 1 and d.responders == ["Assistant"] and v.who == "Assistant"
    assert d.signals["decision"]["engine"] == "decision+llm" and d.signals["decision"]["p_top"] == 1.0
