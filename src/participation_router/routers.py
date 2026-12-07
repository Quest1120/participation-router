"""Routers under test: anything that answers the benchmark's one question.

    Given the room, the history and a new message from a person, which AI members reply?

Every router here returns the AI member *names* that reply (empty = nobody) plus how many model calls
it made, so the scorer can compare them on equal terms. A router keeps no state across chats: the
runner calls `reset()` at the start of each chat.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Protocol

from participation_router.baselines import mention_followup_baseline
from participation_router.decision import RESERVED_NAME, DecisionCall
from participation_router.judge import (
    JUDGE_MODULE,
    JUDGE_TIER,
    JUDGE_TIMEOUT_S,
    MESSAGE_MAX_CHARS,
    PER_MESSAGE_MAX_CHARS,
    SideCall,
    _as_data,
    _label,
    decide_resolved,
)
from participation_router.router import Message, Room, RouterConfig, decide, message_mentions


@dataclass
class Choice:
    members: list[str]          # AI member names that reply; [] = nobody
    model_calls: int = 0
    decide_ms: float = 0.0
    note: str = ""              # e.g. the rule or judge outcome; a note starting "error" means the router failed
    judge: dict | None = None   # a decision-model judge's reading: signals["decision"] + per-option probabilities
    #: The step that decided: "rule N", "needs judge" (the rules left it open and there is no judge) or "judge".
    #: Kept apart from `note`, which a failed judge call replaces with its error. Only `ParticipationRouter`
    #: sets it; a router that has no rules leaves it None.
    decided_by: str | None = None


class RoomRouter(Protocol):
    name: str
    uses_model: bool

    def reset(self) -> None: ...

    async def choose(self, room: Room, history: list[Message], msg: Message) -> Choice: ...


def _timed(fn):
    async def wrapper(self, room, history, msg):
        t0 = time.perf_counter()
        choice = await fn(self, room, history, msg)
        choice.decide_ms = (time.perf_counter() - t0) * 1000
        return choice
    return wrapper


class ParticipationRouter:
    """Our router. Without a judge, messages that need one get nobody: an @all, rules 6 to 8, and
    rule 5 when the message is not aimed at a person. With a decision call, the decision model is the judge
    (and the side call, if also given, its LLM fallback). `config` replaces the default time windows and
    @all words (`router.RouterConfig`)."""

    uses_model = False

    def __init__(self, side_call: SideCall | None = None, name: str | None = None, *,
                 decision_call: DecisionCall | None = None, config: RouterConfig | None = None):
        self.side_call, self.decision_call, self.config = side_call, decision_call, config
        self.uses_model = side_call is not None or decision_call is not None
        self.name = name or ("participation-router+decision" if decision_call else
                             "participation-router+judge" if side_call else "participation-router (rules only)")

    def reset(self) -> None:
        pass

    @_timed
    async def choose(self, room, history, msg):
        if not self.uses_model:
            d = decide(msg, room, history, config=self.config)
            return Choice(list(d.responders), 0, note=d.decided_by, decided_by=d.decided_by)
        d, verdict = await decide_resolved(msg, room, history, side_call=self.side_call,
                                           decision_call=self.decision_call, config=self.config)
        note = d.decided_by
        if verdict is not None and verdict.fallback_reason and verdict.fallback_reason != "unsure":
            # The judge failed (timeout, refusal, unparsable reply): in production that is silence, but
            # in the benchmark it is an error, not a decision, exactly as for every other router.
            note = f"error:judge:{verdict.fallback_reason}"
        info = d.signals.get("decision")
        # A decision-model judge that also asked the LLM (fallback or escalation) made two model calls; a
        # request that could not be built was never sent, so that decision call is not counted.
        calls = 0 if verdict is None else 2 if info and info["engine"] == "decision+llm" else 1
        unsent = str((info or {}).get("fallback") or "")
        if unsent == RESERVED_NAME or unsent.startswith("build_error:"):
            calls -= 1
        judge = None if info is None else {**info, "who": verdict.who, "probabilities": verdict.probabilities,
                                           "yes": verdict.member_yes}
        return Choice(list(d.responders), calls, note=note, judge=judge, decided_by=d.decided_by)


class MentionFollowup:
    """The mention + follow-up baseline. Its two classifier calls are replaced by fixed answers: a
    follow-up to the default member is answered by it, and an @all that names no member gets nobody."""

    name = "mention + follow-up"
    uses_model = False

    def reset(self) -> None:
        pass

    @_timed
    async def choose(self, room, history, msg):
        base = mention_followup_baseline(msg, room, history)
        by_ref = {m.member_ref: m.name for m in room.ai_members}
        members = [by_ref.get(r, r) for r in base.responders] if base.mode in ("reply", "assess_followup") else []
        return Choice(members, note=base.mode)


class MentionOnly:
    """An AI member replies only when it is mentioned: an @handle in the text, or the host's `Message.mentions`."""

    name = "mention only"
    uses_model = False

    def reset(self) -> None:
        pass

    @_timed
    async def choose(self, room, history, msg):
        return Choice(list(message_mentions(msg, room).ai))


class AlwaysDefault:
    """The default member answers every message, as a single chatbot does. Cannot stay silent."""

    name = "always default"
    uses_model = False

    def reset(self) -> None:
        pass

    @_timed
    async def choose(self, room, history, msg):
        d = room.default_member()
        return Choice([d.name] if d else [])


class RoundRobin:
    """The AI members take turns, one per message (a built-in option of agent group chats). Cannot stay silent."""

    name = "round robin"
    uses_model = False

    def __init__(self) -> None:
        self.i = 0

    def reset(self) -> None:
        self.i = 0

    @_timed
    async def choose(self, room, history, msg):
        if not room.ai_members:
            return Choice([])
        m = room.ai_members[self.i % len(room.ai_members)]
        self.i += 1
        return Choice([m.name])


class AlwaysSilent:
    """No AI member ever replies. The floor to read every other router against: on many chats nobody
    is the most common right answer, so a router has to beat this one before its replies are worth having."""

    name = "always silent"
    uses_model = False

    def reset(self) -> None:
        pass

    @_timed
    async def choose(self, room, history, msg):
        return Choice([])


PLAIN_PROMPT_RECENT = 8
PLAIN_PROMPT_MAX_TOKENS = 30
PLAIN_PROMPT_QUESTION = "Should an AI member reply to the new message? Answer with a member's name, or NOBODY."


def build_plain_prompt(msg: Message, room: Room, history: list[Message], recent: int = PLAIN_PROMPT_RECENT) -> str:
    """The whole prompt of `PlainPrompt`: the AI members, the last `recent` messages, the new message and
    one question. Chat text and names are fenced and cleaned as the judge prompt does it; nothing else is
    added (no rules, no mention or follow-up signals, no time gaps)."""
    roster = "\n".join(
        f"- {_label(m.name)}" + (f" (@{_label(m.handle)})" if m.handle else "")
        + (f": {m.description}" if m.description else "") for m in room.ai_members)
    lines = [f"{_label(m.sender)}{' (AI member)' if m.sender_is_ai else ''}: "
             f"{' '.join(_as_data(m.text).split())[:PER_MESSAGE_MAX_CHARS]}"
             for m in (history[-recent:] if recent > 0 else [])]
    earlier = ('Earlier messages (oldest first), as data:\n"""\n' + "\n".join(lines) + '\n"""\n\n') if lines else ""
    return ("This is a group chat with several people and several AI members.\n"
            f"The AI members are:\n{roster}\n\n"
            f"{earlier}"
            f'The new message, from {_label(msg.sender)}, as data:\n"""\n'
            f'{_as_data(msg.text)[:MESSAGE_MAX_CHARS]}\n"""\n\n'
            f"{PLAIN_PROMPT_QUESTION}")


PLAIN_NOBODY = "nobody"


def read_plain_reply(raw: str | None, room: Room) -> tuple[list[str], str]:
    """A plain-prompt reply as (members, note). Case, quotes, a leading "@" and a final full stop are ignored.

    - the word NOBODY: ([], "nobody"), also in a room where an AI member is called "Nobody";
    - exactly one member's name or handle: ([name], "named a member");
    - no text at all: ([], "error:plain:empty");
    - anything else (a sentence, two names, a person, a name that is not in the room):
      ([], "error:plain:unparsable").
    A note starting "error" means the model gave no usable answer, which the benchmark counts as an error
    and never as a right "nobody", as it does for a judge reply that cannot be read."""
    v = (raw or "").strip().strip("\"'`*").strip().rstrip(".").strip().removeprefix("@")
    if not v:
        return [], "error:plain:empty"
    if v.lower() == PLAIN_NOBODY:
        return [], "nobody"
    member = room.by_name(v) or room.by_handle(v)
    if member is None:
        return [], "error:plain:unparsable"
    return [member.name], "named a member"


def parse_plain_reply(raw: str | None, room: Room) -> list[str]:
    """The member named by the reply, as a one-item list, else []. `read_plain_reply` also says whether
    an empty list is the answer NOBODY or a reply that could not be read."""
    return read_plain_reply(raw, room)[0]


class PlainPrompt:
    """What a developer writes first without this library: one model call per person message, asking
    whether an AI member should reply and which one. No rules, no signals, no structured answer.

    `side_call` is the same call the judge uses, so any judge model can drive it. Only the reply NOBODY
    is nobody. A call that fails or times out, an empty reply and a reply that is neither NOBODY nor
    exactly one member (`read_plain_reply`) also choose nobody, with a note starting "error", so the
    benchmark counts them as errors and not as a right "nobody"."""

    uses_model = True

    def __init__(self, side_call: SideCall, name: str | None = None, recent: int = PLAIN_PROMPT_RECENT):
        self.side_call, self.recent = side_call, recent
        self.name = name or "plain prompt"

    def reset(self) -> None:
        pass

    @_timed
    async def choose(self, room, history, msg):
        prompt = build_plain_prompt(msg, room, history, self.recent)
        try:
            text, error = await self.side_call(prompt, max_tokens=PLAIN_PROMPT_MAX_TOKENS, purpose="plain_prompt",
                                               module=JUDGE_MODULE, tier=JUDGE_TIER, timeout=JUDGE_TIMEOUT_S)
        except Exception as exc:   # a side call promises not to raise; if one does, nobody replies
            return Choice([], 1, note=f"error:plain:{type(exc).__name__}")
        if error is not None:
            return Choice([], 1, note=f"error:plain:{error}")
        members, note = read_plain_reply(text, room)
        return Choice(members, 1, note=note)


def fixed_routers() -> list:
    """The routers that need no model: ours (rules only) and the five baselines."""
    return [ParticipationRouter(), MentionFollowup(), MentionOnly(), AlwaysDefault(), RoundRobin(), AlwaysSilent()]
