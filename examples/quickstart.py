"""Quickstart: route three messages in a room with two people and two AI members.

Run:  python examples/quickstart.py
The judge's model call is a stand-in here; pass your own async function with the same keyword arguments.
"""

import asyncio
from datetime import datetime, timedelta

from participation_router.judge import decide_resolved
from participation_router.records import build_record
from participation_router.router import AIMember, Message, Room, decide

room = Room(
    people=("Maya", "Tom"),
    ai_members=(
        AIMember("Assistant", "assistant", "the team's default assistant", default=True),
        AIMember("Analyst", "analyst", "works with spreadsheets, numbers and charts"),
    ),
)
t0 = datetime(2026, 11, 12, 10, 0)
history = [
    Message("m1", t0, "Maya", False, "@analyst chart unit sales by region"),
    Message("m2", t0 + timedelta(minutes=3), "Analyst", True, "Here is the chart. North sold the most."),
]


async def my_model_call(prompt, *, max_tokens, purpose, module, tier, timeout):
    """Stand-in for a real cheap-model call. Return (text, None) on success, (None, reason) on failure."""
    return '{"who": "Analyst", "confidence": 0.86, "reason": "asks about the chart Analyst just made"}', None


async def main() -> None:
    # 1. Settled by structure alone: two people talking to each other → nobody acts (rule 5).
    to_tom = Message("m3", t0 + timedelta(minutes=5), "Maya", False, "Tom, the chart is ready for the board deck")
    aside = Message("m4", t0 + timedelta(minutes=6), "Tom", False, "nice, thanks")
    dec = decide(aside, room, history + [to_tom])
    print(f"{aside.text!r:<32} → {dec.responders or 'nobody'} ({dec.decided_by}: {dec.reason})")

    # 2. A follow-up without an @ → the rules defer to the judge (rule 6), which picks Analyst.
    follow = Message("m5", t0 + timedelta(minutes=4), "Maya", False, "and as a share of the total?")
    dec, verdict = await decide_resolved(follow, room, history, side_call=my_model_call)
    print(f"{follow.text!r:<32} → {dec.responders} ({dec.decided_by}, tier={dec.model_tier})")

    # 3. Every decision becomes a record, with what the mention + follow-up baseline would have done.
    rec = build_record(follow, room, history, dec, judge=verdict)
    print(f"record: responders={rec.responders} baseline={rec.baseline_mode} match={rec.baseline_match}")


if __name__ == "__main__":
    asyncio.run(main())
