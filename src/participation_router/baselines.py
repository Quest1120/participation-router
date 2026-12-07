"""Reference baselines: simpler policies the router is compared against on the same message.

`mention_followup_baseline` is the policy most chat assistants ship today, and the usual starting
point before a participation router: an @-mentioned member replies (an @handle in the text, or the
host's own `Message.mentions` where a message carries them); an @all that names no member
goes to an act/inform classifier; the person who @-mentioned the default member may follow up
without an @ inside a short window; everything else gets no reply. It has no quote, open-work,
people-talking or new-team handling. That gap is the point: a decision record shows where the
router and the baseline diverge.

Where the baseline would itself call a classifier (an @all, a follow-up), its outcome is not a fixed
decision, so the comparison is `undetermined` rather than a claimed agreement or disagreement.

Scope note: a host product may admit some messages before the participation question is asked at all
(a solo chat, a private thread, an approved plan). Those admissions belong to the host's integration,
ahead of the eight rules; they are not modelled here.
"""

from __future__ import annotations

from dataclasses import dataclass

from participation_router.router import (
    Message,
    Room,
    RouterConfig,
    collect_signals,
    message_mentions,
    resolve_config,
)

#: At most this many follow-ups without an @ after one explicit @-mention of the default member.
MAX_FOLLOWUPS = 2


@dataclass(frozen=True)
class BaselineDecision:
    """What the baseline would have done, by member_ref.

    mode: `reply` (a named member answers), `classify_all` (an @all with no named member — the
    baseline asks an act/inform classifier), `assess_followup` (a follow-up to the default member —
    the baseline asks its follow-up classifier), or `silent`. The two classifier modes make the
    comparison `undetermined`.
    """
    responders: list[str]
    mode: str


def _is_default_followup(msg: Message, room: Room, history: list[Message], default, cfg: RouterConfig) -> bool:
    """The follow-up window, anchored on the last explicit @-mention of the default member: the asker
    may follow up within the follow-up window (`RouterConfig.followup_window_s`) of the default member's
    last reply to it, at most MAX_FOLLOWUPS times. Another PERSON writing, or ANY mention in the new
    message, closes the window; an AI member posting in between does not. Mentions are read through
    `router.message_mentions`, so a message that carries the host's own mentions is judged by those.
    """
    if message_mentions(msg, room, cfg).any:   # any mention in the new message is a fresh address, not a follow-up
        return False
    req_idx = next((i for i in range(len(history) - 1, -1, -1)
                    if not history[i].sender_is_ai and default.name in message_mentions(history[i], room, cfg).ai),
                   None)
    if req_idx is None:
        return False
    asker = history[req_idx].sender
    if msg.sender != asker:
        return False
    after = history[req_idx + 1:]
    replies = [m for m in after if m.sender_is_ai and m.sender == default.name]
    if not replies:                                             # the default member never answered
        return False
    if (msg.ts - replies[-1].ts).total_seconds() > cfg.followup_window_s:   # window from the turn's end
        return False
    if any(not m.sender_is_ai and m.sender != asker for m in after):        # another person closes it
        return False
    prior_followups = sum(1 for m in after if not m.sender_is_ai and m.sender == asker
                          and m.ts > replies[0].ts)
    return prior_followups < MAX_FOLLOWUPS


def mention_followup_baseline(msg: Message, room: Room, history: list[Message], *,
                              config: RouterConfig | None = None) -> BaselineDecision:
    """Mention + follow-up: the baseline every decision record is compared with.

    `config` gives it the same follow-up window and @all words as the router it is compared with.
    """
    cfg = resolve_config(config)
    s = collect_signals(msg, room, history, config=cfg)
    default = room.default_member()

    def refs(names: list[str]) -> list[str]:
        return [room.by_name(n).member_ref for n in names if room.by_name(n)]

    if s["mentioned_ai"]:
        return BaselineDecision(refs(s["mentioned_ai"]), "reply")
    if s["at_all"]:
        # Which members, if any, is a classifier's call → undetermined.
        return BaselineDecision([], "classify_all")
    if s["mentioned_people"]:
        return BaselineDecision([], "silent")
    if default and _is_default_followup(msg, room, history, default, cfg):
        return BaselineDecision([default.member_ref], "assess_followup")
    return BaselineDecision([], "silent")
