"""Decision records — every routing decision, logged with what a baseline would have done.

There is no shadow mode: the router decides live, and each record keeps the decision a baseline
(by default `baselines.mention_followup_baseline`) would have made on the same message. The live
record IS the comparison — no second, silent run.

A record holds: the signals, the rule or judge that answered, the choice (who / how / tier), the
reason, timing and cost, and the baseline's decision plus whether the two agree. Where the baseline
would itself call a classifier, the comparison is `undetermined`. Corrections (wrong responder,
missed reply, unwanted reply, pile-on) are filled in later from the chat; they are nullable here.

Members are logged by `member_ref` (stable across renames and aliases), not display name.

This module is the record *format* — pure, no database. A host adds its own identity columns
(workspace, project, …) through `record_to_dict(record, **extra)` and writes the row itself.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from participation_router.baselines import BaselineDecision, mention_followup_baseline
from participation_router.judge import JudgeVerdict
from participation_router.router import Decision, Message, Room, RouterConfig

#: A baseline policy: (message, room, history) → what it would have done. `build_record` also passes
#: `config=` to it, as a keyword, when it is itself given a `RouterConfig`.
Baseline = Callable[[Message, Room, list[Message]], BaselineDecision]


@dataclass
class DecisionRecord:
    message_id: str
    # the router's decision (who / how / which tier) and why. responders are member_refs.
    responders: list[str]
    mode: str
    model_tier: str | None
    decided_by: str                    # "rule N" or "judge"
    reason: str
    signals: dict = field(default_factory=dict)
    # the judge, when it ran (any `needs judge` decision)
    judge_confidence: float | None = None
    judge_reason: str | None = None
    # timing and cost (filled by the caller that timed the decision)
    decide_ms: float | None = None
    judge_ms: float | None = None
    judge_cost_usd: float | None = None
    # the comparison: what the baseline would have done on this message (member_refs), and the verdict
    baseline_responders: list[str] = field(default_factory=list)
    baseline_mode: str = "silent"      # reply | classify_all | assess_followup | silent
    baseline_match: str = "agree"      # agree | disagree | undetermined (the baseline would call a classifier)
    # which path actually served this turn (a host's per-workspace switch)
    switch: str = "router"             # "router" | "baseline"
    # a correction, for the host to fill in later when it sees one (the library does not detect them); nullable
    correction: str | None = None      # wrong_responder | missed_reply | unwanted_reply | pile_on


def build_record(
    msg: Message,
    room: Room,
    history: list[Message],
    decision: Decision,
    *,
    decide_ms: float | None = None,
    judge: JudgeVerdict | None = None,
    judge_ms: float | None = None,
    judge_cost_usd: float | None = None,
    switch: str = "router",
    baseline: Baseline = mention_followup_baseline,
    config: RouterConfig | None = None,
) -> DecisionRecord:
    """Assemble a record from a (possibly judge-resolved) Decision plus the baseline's decision.

    `judge` is the verdict from `decide_resolved` (its confidence and reason); pass it so the record
    captures them instead of only the text folded into the decision's reason. `config` is the
    `RouterConfig` the decision was made with, if any: the baseline is then called with it as
    ``baseline(msg, room, history, config=config)``, so both sides use the same windows. Without one
    the baseline is called with the three positional arguments only, as before.
    """
    base = baseline(msg, room, history) if config is None else baseline(msg, room, history, config=config)

    def to_ref(name):
        m = room.by_name(name) if name else None
        return m.member_ref if m else name

    dec_refs = [room.by_name(n).member_ref for n in decision.responders if room.by_name(n)]
    # The signals carry member names (the engine and replay are name-based); store them by ref too,
    # so the whole record identifies members one way.
    signals = dict(decision.signals)
    signals["mentioned_ai"] = [to_ref(n) for n in signals.get("mentioned_ai", [])]
    signals["open_ai"] = [to_ref(n) for n in signals.get("open_ai", [])]
    signals["quoted_ai"] = to_ref(signals.get("quoted_ai"))
    signals["follow_up_member"] = to_ref(signals.get("follow_up_member"))
    if isinstance(signals.get("decision"), dict):   # a decision-model judge ran: its extra responders by ref too
        signals["decision"] = {**signals["decision"],
                               "also": [to_ref(n) for n in signals["decision"].get("also") or []]}
    if base.mode in ("classify_all", "assess_followup"):
        # The baseline would ask a classifier here; its answer is not a fixed decision, so neither
        # "agree" nor "disagree" is true. Reports count these separately.
        match = "undetermined"
    else:
        match = "agree" if set(dec_refs) == set(base.responders) else "disagree"
    return DecisionRecord(
        message_id=msg.id,
        responders=dec_refs,
        mode=decision.mode,
        model_tier=decision.model_tier,
        decided_by=decision.decided_by,
        reason=decision.reason,
        signals=signals,
        judge_confidence=(judge.confidence if judge is not None else None),
        judge_reason=(judge.reason or None) if judge is not None else None,
        decide_ms=decide_ms,
        judge_ms=judge_ms,
        judge_cost_usd=judge_cost_usd,
        baseline_responders=list(base.responders),
        baseline_mode=base.mode,
        baseline_match=match,
        switch=switch,
    )


def record_to_dict(record: DecisionRecord, **extra) -> dict:
    """A JSON-serialisable dict of the record, plus any host columns passed as keyword arguments."""
    return {**asdict(record), **extra}
