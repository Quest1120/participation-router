"""Entry guards of decide() and the judge_context contract."""
import asyncio
from datetime import datetime, timedelta

from participation_router.judge import decide_resolved
from participation_router.router import AIMember, Message, Room, decide

T = datetime(2026, 1, 1, 9)
ROOM = Room(("Tom", "Maya"), (AIMember("Assistant", "assistant", default=True), AIMember("Coder", "coder")))


def m(id, s, sender, text, ai=False, **kw):
    return Message(id, T + timedelta(seconds=s), sender, ai, text, **kw)


HIST = [m("a1", 0, "Assistant", "hi all", ai=True), m("1", 5, "Tom", "Maya, can you take the deploy?")]


def test_history_that_already_holds_the_message_is_ignored():
    msg = m("2", 20, "Maya", "sure, on it")
    clean = decide(msg, ROOM, HIST)
    dup = decide(msg, ROOM, HIST + [msg])
    assert clean.decided_by == "rule 5" and "answers Tom" in clean.reason
    assert (dup.decided_by, dup.reason, dup.signals) == (clean.decided_by, clean.reason, clean.signals)


def test_every_needs_judge_case_names_its_judge_context():
    cases = {
        "at_all": (m("2", 400, "Tom", "@all standup moved to 10"), HIST),
        "follow_up": (m("2", 30, "Tom", "and the staging one too"),
                      [m("1", 0, "Tom", "@assistant restart prod"), m("a2", 10, "Assistant", "done", ai=True)]),
        "unclear": (m("2", 900, "Tom", "anyone free later"), HIST),
    }
    for want, (msg, hist) in cases.items():
        d = decide(msg, ROOM, hist)
        assert d.decided_by == "needs judge" and d.signals["judge_context"] == [want], (want, d.reason)


def test_exchange_at_the_lookback_edge_is_not_cut_short_by_a_copy_of_msg():
    # Tom addressed Maya 6 lines back (EXCHANGE_LOOKBACK): a copy of msg must not push that line out
    h = [m("1", 0, "Tom", "Maya, can you take the deploy")] + [
        m(str(i), i * 5, ("Maya", "Tom")[i % 2], "ok") for i in range(2, 7)]
    msg = m("7", 40, "Maya", "fine")
    assert decide(msg, ROOM, h + [msg]).decided_by == decide(msg, ROOM, h).decided_by == "rule 5"


def test_judge_prompt_does_not_repeat_msg_when_history_holds_it():
    prompts = []

    async def sc(prompt, **kw):
        prompts.append(prompt)
        return None, "offline"

    msg = m("2", 900, "Tom", "anyone free later")
    for hist in (HIST, HIST + [msg]):
        asyncio.run(decide_resolved(msg, ROOM, hist, side_call=sc))
    assert len(prompts) == 2 and prompts[0] == prompts[1]
