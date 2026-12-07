"""Decision records: the mention + follow-up baseline, the tri-state comparison, and member refs.

Pure, no DB. The record keeps what the baseline would have done on the same message. Where the two
take a plain action we pin agree/disagree; where the baseline would itself call a classifier (an
@all, a follow-up to the default member) the comparison is `undetermined`, not a claimed agreement.
Members are logged by member_ref, not display name.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

from participation_router.baselines import mention_followup_baseline
from participation_router.judge import decide_resolved
from participation_router.records import build_record, record_to_dict
from participation_router.router import AIMember, Message, Room, decide

ROOM = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "default assistant", True, ref="mr_assistant"),
     AIMember("Research Agent", "research", "finds sources", ref="mr_research"),
     AIMember("Analyst", "analyst", "analyses data", ref="mr_analyst")),
)
T0 = datetime(2026, 11, 13, 9, 0)


def _record(text, history=(), **msg_kw):
    msg = Message("m1", msg_kw.pop("ts", T0), msg_kw.pop("sender", "Maya"), False, text, **msg_kw)
    dec = decide(msg, ROOM, list(history))
    return msg, dec, build_record(msg, ROOM, list(history), dec)


def test_mention_agrees_and_stores_refs():
    _, dec, rec = _record("@research pull the numbers")
    assert rec.responders == ["mr_research"]            # member_ref, not "Research Agent"
    assert rec.baseline_responders == ["mr_research"] and rec.baseline_match == "agree"


def test_quote_diverges_from_baseline():
    ai_msg = Message("a1", T0, "Research Agent", True, "Q3 revenue was $2.1M.")
    _, dec, rec = _record("break this down by region?", history=[ai_msg], quote_of="a1",
                          ts=T0 + timedelta(minutes=5))
    assert rec.responders == ["mr_research"] and rec.decided_by == "rule 3"
    assert rec.baseline_mode == "silent" and rec.baseline_match == "disagree"


def test_new_team_goes_to_the_judge_in_the_record():
    _, dec, rec = _record("can someone list the open bugs?")
    # rule 7 now asks the judge; with no judge wired in, nobody acts, as the baseline would
    assert rec.decided_by == "needs judge" and "rule 7" in rec.reason and rec.responders == []
    assert rec.baseline_responders == [] and rec.baseline_match == "agree"


def test_assistant_followup_is_undetermined_and_strict():
    # The person who @-mentioned Assistant follows up within the window → the baseline would assess it.
    hist = [Message("q1", T0, "Maya", False, "@Assistant what's the plan?"),
            Message("a1", T0 + timedelta(minutes=1), "Assistant", True, "A staged rollout.")]
    base = mention_followup_baseline(Message("m2", T0 + timedelta(seconds=90), "Maya", False, "and the risks?"),
                             ROOM, hist)
    assert base.mode == "assess_followup" and base.responders == ["mr_assistant"]
    # A DIFFERENT person writing after Assistant is NOT a follow-up → silent.
    base_tom = mention_followup_baseline(Message("m3", T0 + timedelta(seconds=90), "Tom", False, "unrelated note"),
                                 ROOM, hist)
    assert base_tom.mode == "silent"


def _mode(msg, hist):
    return mention_followup_baseline(msg, ROOM, hist).mode


def test_followup_baseline_window_edge_cases():
    # Case 1: the SECOND follow-up, window from the turn's end, is still assessed (≤2 cap).
    s = [Message("q1", T0, "Maya", False, "@Assistant plan?"),
         Message("c1", T0 + timedelta(seconds=30), "Assistant", True, "December items."),
         Message("f1", T0 + timedelta(seconds=50), "Maya", False, "and January?"),
         Message("c2", T0 + timedelta(seconds=70), "Assistant", True, "January items.")]
    assert _mode(Message("f2", T0 + timedelta(seconds=100), "Maya", False, "and February?"), s) == "assess_followup"

    # Case 2: an AI (Analyst) posting in between does NOT close the window.
    s2 = [Message("q1", T0, "Maya", False, "@Assistant plan?"),
          Message("c1", T0 + timedelta(seconds=30), "Assistant", True, "Plan."),
          Message("x1", T0 + timedelta(seconds=40), "Analyst", True, "[chart]")]
    assert _mode(Message("f1", T0 + timedelta(seconds=50), "Maya", False, "and the budget?"), s2) == "assess_followup"

    # Case 3: ANY @ in the follow-up closes the window (fresh address), even an out-of-room name.
    s3 = [Message("q1", T0, "Maya", False, "@Assistant plan?"),
          Message("c1", T0 + timedelta(seconds=30), "Assistant", True, "Plan.")]
    fresh = Message("f1", T0 + timedelta(seconds=50), "Maya", False, "@bob can you check January?")
    assert _mode(fresh, s3) == "silent"


def test_at_all_announcement_routes_to_judge_not_assistant():
    # @all with no named member → judge (not an auto-Assistant reply); the baseline would classify it.
    _, dec, rec = _record("@all standup moves to 10:30 tomorrow")
    assert dec.decided_by == "needs judge" and dec.responders == []
    assert rec.baseline_mode == "classify_all" and rec.baseline_match == "undetermined"


def test_judge_fields_recorded_on_the_real_path():
    # Drive the actual rule→judge path, not a hand-made verdict on a rule-7 decision.
    msg = Message("m1", T0 + timedelta(minutes=10), "Maya", False, "and december?")
    hist = [Message("a1", T0, "Assistant", True, "Here is the summary.")]
    assert decide(msg, ROOM, hist).decided_by == "needs judge"

    async def sc(prompt, *, max_tokens, purpose, module, tier, timeout):
        return ('{"who": "Analyst", "confidence": 0.82, "reason": "asks about the data"}', None)

    dec, verdict = asyncio.run(decide_resolved(msg, ROOM, hist, side_call=sc))
    rec = build_record(msg, ROOM, hist, dec, judge=verdict, decide_ms=4.2, judge_ms=1400.0)
    assert rec.decided_by == "judge" and rec.responders == ["mr_analyst"]
    assert rec.judge_confidence == 0.82 and rec.judge_reason == "asks about the data"
    assert rec.decide_ms == 4.2 and rec.judge_ms == 1400.0


def test_record_dict_is_json_serialisable_with_host_columns():
    import json
    _, _, rec = _record("@research pull the numbers")
    row = record_to_dict(rec, workspace_id="ws-1", project_id="proj-1")
    assert row["workspace_id"] == "ws-1" and row["baseline_match"] == "agree"
    json.dumps(row)   # list/dict fields (responders, signals, baseline_responders) must serialise
