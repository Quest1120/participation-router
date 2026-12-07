"""Rule 6 is the ASKER's follow-up: who counts, and the time bounds of the window."""
import asyncio
from datetime import datetime, timedelta

from participation_router.judge import decide_resolved
from participation_router.router import AIMember, Message, Room, decide

ROOM = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", "general help", True),
                              AIMember("Analyst", "analyst", "data")))
T0 = datetime(2026, 11, 26, 12, 0)
ASKED = [Message("q1", T0, "Maya", False, "@assistant what's the Q3 total?"),
         Message("a1", T0 + timedelta(seconds=5), "Assistant", True, "Q3 total is $1.2M.")]


def _at(s, sender, text, hist=ASKED):
    return decide(Message("m", T0 + timedelta(seconds=s), sender, False, text), ROOM, hist)


def test_the_asker_following_up_is_still_rule_6():
    d = _at(15, "Maya", "and Q4?")
    assert d.signals["follow_up_member"] == "Assistant" and d.reason.endswith("(rule 6)")


def test_a_different_person_writing_next_is_not_the_askers_follow_up():
    # Maya asked, Assistant answered, 10 s later Tom (who had not spoken) writes.
    d = _at(15, "Tom", "中午吃啥")
    assert d.signals["follow_up_member"] is None and "rule 6" not in d.reason
    assert d.decided_by == "needs judge" and "rule 8" in d.reason


def test_the_different_sender_judge_sees_the_askers_question():
    # Falling to rule 8, the judge gets the recent lines unfiltered: Maya's question is not dropped.
    sink = {}

    async def sc(prompt, *, max_tokens, purpose, module, tier, timeout):
        sink["prompt"] = prompt
        return ('{"who": "nobody", "confidence": 0.8, "reason": "x"}', None)
    msg = Message("m", T0 + timedelta(seconds=15), "Tom", False, "did it include the refunds?")
    asyncio.run(decide_resolved(msg, ROOM, ASKED, side_call=sc))
    assert "what's the Q3 total?" in sink["prompt"] and "This looks like a follow-up" not in sink["prompt"]


def test_back_to_back_ai_replies_keep_the_asker():
    hist = ASKED + [Message("a2", T0 + timedelta(seconds=8), "Analyst", True, "Breakdown attached.")]
    assert _at(20, "Maya", "thanks, and Q4?", hist).signals["follow_up_member"] == "Analyst"
    assert _at(20, "Tom", "lunch?", hist).signals["follow_up_member"] is None


def test_an_ai_that_spoke_first_has_no_asker_so_anyone_may_follow_it_up():
    hist = [Message("a0", T0, "Assistant", True, "Daily report: 3 tickets open.")]
    assert _at(30, "Tom", "which one is oldest?", hist).signals["follow_up_member"] == "Assistant"


def test_a_message_older_than_the_ai_reply_is_not_a_follow_up():
    # Clock skew / out-of-order delivery, msg.ts before the AI reply's ts.
    assert _at(-600, "Maya", "and Q4?").signals["follow_up_member"] is None


def test_window_bounds_are_inclusive():
    assert _at(5, "Maya", "and Q4?").signals["follow_up_member"] == "Assistant"      # gap 0
    assert _at(125, "Maya", "and Q4?").signals["follow_up_member"] == "Assistant"    # gap 120
    assert _at(126, "Maya", "and Q4?").signals["follow_up_member"] is None           # gap 121


def test_an_ai_posting_on_its_own_long_after_anyone_wrote_has_no_asker():
    # A scheduled report an hour after Maya last wrote: Tom replying to it is a follow-up to it.
    hist = [Message("q0", T0 - timedelta(hours=1), "Maya", False, "see you after lunch"),
            Message("a0", T0, "Assistant", True, "Daily report: 3 tickets open.")]
    assert _at(30, "Tom", "which one is oldest?", hist).signals["follow_up_member"] == "Assistant"
    assert _at(30, "Maya", "which one is oldest?", hist).signals["follow_up_member"] == "Assistant"
