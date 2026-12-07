"""Participation Router — who acts on a message in a shared room, from structure alone.

For every person's message in a chat shared by several people and several AI members, decide
WHO acts (AI members / people / nobody), HOW (reply / continue_task / silent) and which model
TIER. No-model signals feed eight ordered rules (first match wins); a judge model is asked for the
cases structure cannot settle: an @all, people talking where the message is not aimed at a person
(rule 5), a follow-up (rule 6), a new team (rule 7) and anything else (rule 8). `decide` returns
`needs judge` for them, and `judge.decide_resolved` asks the judge when a model call is supplied.

This module is pure logic: no database, no model, no network. It is the core the replay tool
and a host product's chat path both call. AI members' own messages are context, not routed.
`history` is the messages before `msg`; a copy of `msg` itself in it (same id) is ignored.

Two things a host can supply instead of the defaults: mentions it has already resolved
(`Message.mentions`, used in place of reading @handles from the text) and its own time windows and
@all words (`RouterConfig`, passed as `config=`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import re
import unicodedata

FOLLOWUP_WINDOW_S = 120   # the asker's follow-up window after an AI reply
ASKER_GAP_S = 600         # a person who wrote longer than this before an AI message is not what it answered
PEOPLE_TALKING_GAP_S = 180  # "people trading messages": consecutive, within 3 min, no AI between
EXCHANGE_LOOKBACK = 6       # how far back an exchange between two people is followed


@dataclass(frozen=True)
class AIMember:
    name: str
    handle: str            # the @handle without the "@"; matched case-insensitively
    description: str = ""
    default: bool = False   # the room's default member (its general assistant)
    ref: str = ""           # stable member_ref (survives renames/aliases); records store this

    @property
    def member_ref(self) -> str:
        """The stable id to log: the host's member_ref, else the handle, else the name."""
        return self.ref or self.handle or self.name


@dataclass(frozen=True)
class Room:
    people: tuple[str, ...]
    ai_members: tuple[AIMember, ...]

    def default_member(self) -> AIMember | None:
        return next((m for m in self.ai_members if m.default), None)

    def by_handle(self, handle: str) -> AIMember | None:
        return next((m for m in self.ai_members if m.handle.lower() == handle.lower()), None)

    def by_name(self, name: str) -> AIMember | None:
        return next((m for m in self.ai_members if m.name.lower() == name.lower()), None)


@dataclass(frozen=True)
class Mentions:
    """Who a message mentions, as the host knows it (user ids, mention chips), not as the text spells it.

    Set on `Message.mentions`, it is used INSTEAD of reading @handles from the message text for rule 1,
    rule 2 and the @all case; an empty `Mentions()` therefore says "this message mentions nobody" to
    those three, whatever its text holds. The text is still read for names used as an address: rule 5
    and the quote hand-over of rule 3 look for a person's or an AI member's name that opens or closes
    the message or carries an "@" ("@Maya did you push?").

    ai: AI members, each by name, handle or ref, matched without regard to case. An entry that matches
        nothing as written is tried once more without a leading "@". An entry that still matches no
        current AI member of the room is ignored.
    people: the people mentioned, by any label the host uses. The entries are not matched against
        `Room.people`: any entry means the message is addressed to people (rule 2).
    everyone: the message addresses the whole room (an @all).
    """
    ai: tuple[str, ...] = ()
    people: tuple[str, ...] = ()
    everyone: bool = False


@dataclass(frozen=True)
class Message:
    id: str
    ts: datetime
    sender: str
    sender_is_ai: bool
    text: str
    quote_of: str | None = None       # id of a quoted message
    attachments: tuple[str, ...] = ()
    open_runs: tuple[str, ...] = ()    # AI member names with a run/tool call in progress
    mentions: Mentions | None = None   # the host's own mentions; None = read @handles from `text`
    # NB: an AI message's `sender` is its display name at the time; a sender that is not a current
    # AI member of the room (it left, or was renamed) is never chosen as a responder.


@dataclass
class Decision:
    responders: list[str]              # current AI members' names (room.by_name resolves each); [] = nobody
    mode: str                          # reply | continue_task | silent
    model_tier: str | None             # rules: balanced | inherit | None; judge pick: cheap
    decided_by: str                    # "rule N" | "needs judge" | "judge"
    reason: str
    signals: dict = field(default_factory=dict)   # collect_signals() + judge_context when needs judge


# ---------------------------------------------------------------- mention parsing

#: A fenced block (``` or ~~~ at a line start) up to its closing fence, or to the end of the
#: message when it is never closed. Removed before inline code so backticks inside it cannot pair
#: with ones outside. As in CommonMark, a ``` line whose rest holds another backtick ("```x```")
#: is inline code, not a fence, and a fence closes only on a run of its own character.
_FENCE = re.compile(r"^[ \t]*(?:(`{3,})[^`\n]*\n[\s\S]*?(?:^[ \t]*\1`*[ \t]*$|\Z)"
                    r"|(~{3,})[^\n]*\n[\s\S]*?(?:^[ \t]*\2~*[ \t]*$|\Z))", re.MULTILINE)
#: Inline code: a run of N backticks up to the next run of exactly N (``a `b` c`` included).
_CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)")
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.IGNORECASE)
#: Double / smart / CJK quotes. A quoted example ("@Assistant") is not a live mention.
#: ASCII single-quote is left alone so apostrophes ("don't") are not treated as a quote. An ASCII
#: double quote right after a digit is an inch mark (5" pipe), not an opening quote, and an ASCII
#: quote does not run past the end of its line.
_QUOTED = re.compile(r'(?<!\d)"[^"\n]*"|“[^”]*”|‘[^’]*’|「[^」]*」|『[^』]*』')
#: Punctuation that is part of a handle, not a terminator.
_IN_HANDLE = frozenset("-_./\\")
#: The at sign, half- or full-width (a Chinese IME types ＠).
_AT = "@＠"
#: Words that address everyone in the room, as chat products spell them.
AT_ALL_HANDLES = frozenset({"all", "everyone", "here", "channel", "所有人", "全体成员", "全员"})
#: Scripts written without spaces between words (CJK, kana, Hangul, Thai).
_NO_SPACES = re.compile(r"[぀-ヿ㐀-䶿一-鿿豈-﫿가-힯฀-๿]")


def _strip_noise(text: str) -> str:
    """Drop what cannot carry a live mention: blockquote lines, code, links, emails, quoted examples."""
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith(">"))
    body = _FENCE.sub(" ", body)
    body = _CODE_SPAN.sub(" ", body)
    body = _URL.sub(" ", body)
    body = _EMAIL.sub(" ", body)
    return _QUOTED.sub(" ", body)


def _glued(ch: str) -> bool:
    """A character before @ that makes it part of a word (an email remnant, a handle): a letter or
    digit of a script that puts spaces between words, or -_./\\. CJK before @ does not
    (``请@assistant 帮我`` is a mention)."""
    return ch in _IN_HANDLE or (ch.isalnum() and not _NO_SPACES.match(ch))


def parse_mentions(text: str) -> list[str]:
    """@handles that are real calls: not in `code`, a blockquote, a quoted example or an email.

    A handle ends at whitespace or any Unicode punctuation (except -_./\\ and @, which stay inside
    it), so ``@Assistant，帮我`` and ``@所有人，明天`` are recognised. The full-width ＠ counts, and
    so does an @ right after Chinese text (``请@assistant``); after a Latin letter or digit it does not.
    The handle is returned lowercased, without the @.

    This parser reads the text only. A host that already knows who a message mentions sets
    `Message.mentions` (a `Mentions`), and the router then uses that and does not call this parser for
    the message; see `message_mentions`.
    """
    s = _strip_noise(text)
    out: list[str] = []
    for m in re.finditer(f"[{_AT}]", s):
        i = m.start()
        if i > 0 and _glued(s[i - 1]):
            continue  # @ glued to a word/handle char is not a fresh mention (e.g. an email remnant)
        j = i + 1
        while j < len(s) and not s[j].isspace() and not (
                unicodedata.category(s[j]).startswith("P") and s[j] not in _IN_HANDLE and s[j] not in _AT):
            j += 1
        handle = s[i + 1:j].rstrip("".join(_IN_HANDLE))
        if handle:
            out.append(handle.lower())
    return out


# ---------------------------------------------------------------- host signals: config and mentions

@dataclass(frozen=True)
class RouterConfig:
    """The time windows and @all words of the rules, for a host whose chat moves at another pace.

    Pass it as ``config=`` to `decide`, `collect_signals` or `judge.decide_resolved`. Without one, the
    module constants of the same names apply.

    followup_window_s: how long after an AI reply its asker's next message counts as a follow-up (rule 6).
    asker_gap_s: a person who wrote longer than this before an AI message is not the one it answered.
    people_talking_gap_s: the longest gap between two people's messages that still counts as people
        talking (rule 5).
    exchange_lookback: how many messages back an exchange between two people is followed (rule 5).
    at_all_handles: the @words that address everyone, each without the "@", matched without regard to
        case. Only read when mentions are parsed from the text; a host with `Message.mentions` sets
        `Mentions.everyone`.
    """
    followup_window_s: float = FOLLOWUP_WINDOW_S
    asker_gap_s: float = ASKER_GAP_S
    people_talking_gap_s: float = PEOPLE_TALKING_GAP_S
    exchange_lookback: int = EXCHANGE_LOOKBACK
    at_all_handles: frozenset[str] = AT_ALL_HANDLES


def resolve_config(config: RouterConfig | None) -> RouterConfig:
    """`config`, or one built from the module constants as they are now."""
    if config is not None:
        return config
    return RouterConfig(FOLLOWUP_WINDOW_S, ASKER_GAP_S, PEOPLE_TALKING_GAP_S, EXCHANGE_LOOKBACK, AT_ALL_HANDLES)


@dataclass(frozen=True)
class MessageMentions:
    """What `message_mentions` returns: a message's mentions, resolved against the room."""
    ai: tuple[str, ...]        # current AI members' names, in order, each once
    people: tuple[str, ...]    # lowercased @handles or host labels of people, in order, each once
    everyone: bool             # an @all
    any: bool                  # the message carries a mention of any kind, matched or not


def _dedupe(items) -> tuple[str, ...]:
    return tuple(dict.fromkeys(items))


def _ai_by_key(room: Room) -> dict[str, AIMember]:
    """The room's AI members by every key a `Mentions.ai` entry may use."""
    by_key: dict[str, AIMember] = {}
    for key in ("name", "handle", "ref"):         # a later key replaces an earlier one: ref, then handle, then name
        for member in room.ai_members:
            if _norm(getattr(member, key)):
                by_key[_norm(getattr(member, key))] = member
    return by_key


def _match_ai(entry: str, by_key: dict[str, AIMember]) -> AIMember | None:
    """The AI member a `Mentions.ai` entry names: as written (a ref may itself start with "@"), else
    without a leading "@" or "＠" (a host that passes "@handle")."""
    key = _norm(entry)
    return by_key.get(key) or by_key.get(_norm(key.lstrip(_AT)))


def unmatched_ai_mentions(msg: Message, room: Room) -> tuple[str, ...]:
    """The `Mentions.ai` entries of `msg` that name no current AI member of `room` (and are therefore
    ignored), in order. Empty when `msg.mentions` is None. A host can log these: an entry that never
    matches is usually an id the room does not carry as `AIMember.ref`."""
    if msg.mentions is None:
        return ()
    by_key = _ai_by_key(room)
    return tuple(e for e in msg.mentions.ai if _match_ai(e, by_key) is None)


def message_mentions(msg: Message, room: Room, config: RouterConfig | None = None) -> MessageMentions:
    """Who `msg` mentions. The one place that chooses between the host's mentions and the text.

    With `msg.mentions` set, the text is not parsed: `ai` entries are matched to current AI members by
    ref, then handle, then name (as written, then without a leading "@"; entries that match none are
    dropped, see `unmatched_ai_mentions`), `people` entries are kept as given, lowercased, and
    `everyone` is the @all. With `msg.mentions` None, `parse_mentions` reads the
    @handles from the text: a handle of an AI member is that member, a handle that calls a person
    (`person_handles`) is that person, and an @all word (`config.at_all_handles`) counts only when no
    member of the room has that handle or name.
    """
    given = msg.mentions
    if given is not None:
        by_key = _ai_by_key(room)
        members = [m for m in (_match_ai(e, by_key) for e in given.ai) if m is not None]
        people = [_norm(p) for p in given.people if _norm(p)]
        return MessageMentions(_dedupe(m.name for m in members), _dedupe(people), bool(given.everyone),
                               bool(given.ai or given.people or given.everyone))
    handles = parse_mentions(msg.text)
    ai_by_handle = {m.handle.lower(): m for m in room.ai_members}
    people_handles = person_handles(room)
    at_all_handles = {h.lower() for h in resolve_config(config).at_all_handles}
    # dedupe in order: "@analyst do X, @analyst do Y" is one responder, not a pile-on
    ai = _dedupe(ai_by_handle[h].name for h in handles if h in ai_by_handle)
    people = _dedupe(h for h in handles if h in people_handles)
    # an @all word counts only when no member of the room has that handle or name
    everyone = any(h in at_all_handles and h not in ai_by_handle and h not in people_handles for h in handles)
    return MessageMentions(ai, people, everyone, bool(handles))


# ---------------------------------------------------------------- person-directed (rule 5)

#: `_URL` and `_NO_SPACES` (scripts without spaces: a name there is matched as a substring) are
#: defined with the mention parser above.
_ADDRESS_MARK = ",:，：、"
_END_MARK = "?!.？！。~ "
#: Question marks of the scripts we see. The Greek question mark is written as an escape: U+037E
#: is canonically the ASCII semicolon, so a literal one turns into ";" when the file is normalised
#: (it did here once, and every "got it; pushing" became a question). Text that reached us already
#: NFC-normalised has lost its Greek question mark; that only costs a silence there.
_QUESTION_MARKS = "?\uff1f\u061f\u2047\u2048\u2049\u037e\u055e"


def _norm(name: str) -> str:
    return unicodedata.normalize("NFC", name).strip().lower()


def _name_forms(name: str, first_name: bool = True) -> list[str]:
    """The ways a person is called: the full name and, for "Maya Chen", the first name (3+ letters)."""
    full = _norm(name)
    forms = [full] if len(full) >= 2 else []
    first = full.split()[0] if full.split() else ""
    if first_name and first != full and len(first) >= 3:
        forms.append(first)
    return forms


#: A neighbour that makes the name part of a longer word: a letter, digit or _ of a script that puts
#: spaces between words. "atomic", "mañana" and "Tomás" do not contain Tom or Ana; a name glued to
#: Chinese text ("问一下tom这个") still counts.
_WORD_CHAR = r"[^\W぀-ヿ㐀-䶿一-鿿豈-﫿가-힯฀-๿]"


def _find_name(body: str, form: str):
    """Every place `form` stands as a whole name in `body` (already lowercased, NFC), as (start, end, at)."""
    if _NO_SPACES.search(form):
        pattern = "(@?)" + re.escape(form)
    else:
        pattern = rf"(?<!{_WORD_CHAR})(@?)" + re.escape(form) + rf"(?!{_WORD_CHAR})"
    return [(m.start(), m.end(), bool(m.group(1))) for m in re.finditer(pattern, body)]


def _name_use(text: str, name: str, first_name: bool = True) -> str | None:
    """How `text` uses a person's name: "address", "mention" or None.

    "address" is the form that speaks TO the person, read from position and punctuation alone: an
    @name, the name opening the message and set off by a comma or colon ("Tom, did you push?"), or
    the name closing it after a comma ("looks good, Tom?"). Any other appearance is a "mention":
    it may be about the person ("Maya said the logs are in S3") or an ordinary word that happens to
    be a name ("what's the max file size"), so it settles nothing and only gives the judge context.
    Quotes, code, blockquotes, emails and links do not count.
    """
    body = unicodedata.normalize("NFC", _URL.sub(" ", _strip_noise(text))).lower().strip()
    found = None
    for form in _name_forms(name, first_name):
        for start, end, at in _find_name(body, form):
            found = "mention"
            opens = start == 0 and end < len(body) and body[end] in _ADDRESS_MARK
            closes = (not body[end:].strip(_END_MARK) and start > 0
                      and body[:start].rstrip()[-1:] in _ADDRESS_MARK)
            if at or opens or closes:
                return "address"
    return found


def people_in_room(room: Room) -> list[str]:
    """The room's people whose name cannot be confused with an AI member's name or handle."""
    ai = {_norm(x) for m in room.ai_members for x in (m.name, m.handle)}
    return [p for p in room.people if not ai.intersection(_name_forms(p))]


def spoken_to(text: str, member: AIMember, room: Room) -> bool:
    """Whether `text` speaks TO this AI member by name, read from position alone: its name or handle
    opens the message ("Writer tighten this", "文案 把这段改短"), closes it after a comma
    ("…, Writer?"), or carries an @. A name that only appears somewhere in the text may be talk
    about the member or an ordinary word ("can you copy this into the deck", "这个数据能放进文案里吗")
    and does not count. Where one member's name contains another's ("Analyst" in "Data Analyst",
    "分析师" in "数据分析师"), the longer name is the one that was written.
    """
    body = unicodedata.normalize("NFC", _URL.sub(" ", _strip_noise(text))).lower().strip()

    def spans(m: AIMember) -> list[tuple[int, int, bool]]:
        return [(start, end, at) for x in (m.name, m.handle) for form in _name_forms(x, first_name=False)
                for start, end, at in _find_name(body, form)]

    longer = [(s, e) for m in room.ai_members if m.name != member.name for s, e, _ in spans(m)]
    for start, end, at in spans(member):
        if any(s <= start and end <= e and (e - s) > (end - start) for s, e in longer):
            continue
        closes = (not body[end:].strip(_END_MARK) and start > 0
                  and body[:start].rstrip()[-1:] in _ADDRESS_MARK)
        if at or start == 0 or closes:
            return True
    return False


def person_directed(msg: Message, room: Room, history: list[Message], other: Message | None = None, *,
                    config: RouterConfig | None = None) -> str | None:
    """Why this message is aimed at a PERSON, or None. Only meaningful while people are talking.

    Three cases, read from structure alone:
      1. it addresses another person in the room by name (see `_name_use`);
      2. it answers the other person's message, which addressed its sender, and asks nothing itself;
      3. it continues an exchange between just these two people in which one addressed the other,
         and asks nothing itself.
    "Asks nothing" is the absence of a question mark: a reply that carries a question may be put to
    the room, so the judge reads it. A message that names an AI member is never settled here.
    `other` is the other person's latest message (default: the previous message). `config` sets how far
    back, and across what gap, an exchange is followed.
    """
    cfg = resolve_config(config)
    other = other or (history[-1] if history else None)
    if other is None:
        return None
    # an AI member's full name or handle anywhere in the message: never settled here
    if any(_name_use(msg.text, x, first_name=False) for m in room.ai_members for x in (m.name, m.handle)):
        return None
    people = people_in_room(room)
    known = {_norm(p) for p in people}
    sender = _norm(msg.sender)
    for p in people:
        if _norm(p) != sender and _name_use(msg.text, p) == "address":
            return f"addresses {p}"
    if any(q in msg.text for q in _QUESTION_MARKS) or sender not in known or _norm(other.sender) not in known:
        return None
    # the first reply to a message that addressed the sender (a later line of the sender's own is
    # not "the answer" any more: the exchange case below covers it while only the two are talking)
    if history and history[-1] is other and _name_use(other.text, msg.sender) == "address":
        return f"answers {other.sender}"
    # an unbroken run of just these two people, in which one addressed the other
    pair = {sender, _norm(other.sender)}
    later = msg.ts
    for m in reversed(history[-cfg.exchange_lookback:]):
        if (m.sender_is_ai or _norm(m.sender) not in pair
                or (later - m.ts).total_seconds() > cfg.people_talking_gap_s):
            break
        partner = other.sender if _norm(m.sender) == sender else msg.sender
        if _name_use(m.text, partner) == "address":
            return f"exchange with {other.sender}"
        later = m.ts
    return None


def person_handles(room: Room) -> set[str]:
    """The @handles that call a person: each full name and its first name (see `_name_forms`).

    A room lists people by display name only, and a handle ends at whitespace, so "@Maya" and
    "@Maya Chen" both parse as "maya": the first name has to count. A first name shared by two
    people still calls a person (rule 2 only needs "a person, not an AI member"). A person's exact
    name always counts, as before; a derived form that is also an AI member's handle or name does
    not (an @ of an AI handle is rule 1 anyway; one of an AI member's display name is left to the judge).
    """
    ai = {_norm(x) for m in room.ai_members for x in (m.name, m.handle)}
    exact = {_norm(p) for p in room.people if _norm(p)}
    return exact | ({f for p in room.people for f in _name_forms(p)} - exact - ai)


def mentioned_names(msg: Message, room: Room) -> list[str]:
    """People in the room whose name appears in the message without addressing them: judge context."""
    sender = _norm(msg.sender)
    return [p for p in people_in_room(room) if _norm(p) != sender and _name_use(msg.text, p) == "mention"]


# ---------------------------------------------------------------- signals

def collect_signals(msg: Message, room: Room, history: list[Message], *,
                    config: RouterConfig | None = None) -> dict:
    cfg = resolve_config(config)
    mentions = message_mentions(msg, room, cfg)
    mentioned_ai = list(mentions.ai)
    mentioned_people = list(mentions.people)
    at_all = mentions.everyone

    def current(name: str) -> str | None:
        """A current AI member's name for `name`, or None (it left the room, or was renamed)."""
        member = room.by_name(name)
        return member.name if member else None

    # quote of a current AI member's message (a quoted message by a member no longer here is context only)
    quoted_ai = None
    if msg.quote_of:
        q = next((m for m in history if m.id == msg.quote_of), None)
        if q and q.sender_is_ai:
            quoted_ai = current(q.sender)
    # A quote alone says "this is for the member I am quoting". Not when the text hands the quoted
    # message to someone else: it speaks to another AI member by name ("Writer, tighten what
    # Analyst wrote here") or addresses a person by name ("Dana, did you see this?"). The quote
    # then settles nothing and the later rules run; if the judge is asked, it is shown the quoted
    # message. A name that merely appears hands nothing on, and neither does anything else once
    # the text speaks to the quoted member itself ("Analyst, break this down; Writer can polish it").
    quote_handed_on = None
    if quoted_ai:
        if not spoken_to(msg.text, room.by_name(quoted_ai), room):
            named = [m.name for m in room.ai_members if m.name != quoted_ai and spoken_to(msg.text, m, room)]
            person = next((p for p in people_in_room(room) if _norm(p) != _norm(msg.sender)
                           and _name_use(msg.text, p) == "address"), None)
            if named:
                quote_handed_on = f"speaks to {', '.join(named)}"
            elif person:
                quote_handed_on = f"addresses {person}"

    # open work by an AI member in THIS exchange, or this message replies to its task output.
    # `open_runs` is the integration's responsibility: it must list a run only when this message
    # belongs to that agent's exchange (its asker, its thread) — NOT every run open in the room, or
    # an unrelated "brb, lunch" would be swept into the agent's task. The replay fixtures set it
    # directly; a host fills it from the delegation/run that this message continues.
    open_ai = list(dict.fromkeys(n for n in map(current, msg.open_runs) if n))

    # people talking: the latest message that is not the sender's own comes from another PERSON
    # within the gap, with no AI message between. A person who writes two or three lines in a row
    # is still in the same conversation, as long as the other person's message is that recent.
    people_talking = False
    other = None
    for m in reversed(history):
        if m.sender_is_ai or msg.sender_is_ai or (msg.ts - m.ts).total_seconds() > cfg.people_talking_gap_s:
            break
        if _norm(m.sender) != _norm(msg.sender):
            people_talking, other = True, m
            break
    # ... and is this message aimed at one of them? (None = it may be put to the room)
    directed = person_directed(msg, room, history, other, config=cfg) if people_talking else None

    # follow-up: the person the AI reply answered (the last person to write before it) writes again
    # within the window after that reply, no other person between. Someone else writing next is not
    # this asker's follow-up: it goes on to rules 7/8, where the judge sees the recent lines unfiltered.
    # An AI message with no person shortly before it (it spoke on its own: a report, a reminder) has no
    # asker: anyone may follow it up. "Shortly" is the asker gap before the first of the AI replies.
    last_ai_i = next((i for i in range(len(history) - 1, -1, -1) if history[i].sender_is_ai), None)
    follow_up_member = None
    if last_ai_i is not None:
        last_ai = history[last_ai_i]
        gap = (msg.ts - last_ai.ts).total_seconds()
        first_ai_i = last_ai_i
        while first_ai_i > 0 and history[first_ai_i - 1].sender_is_ai:
            first_ai_i -= 1
        before = history[first_ai_i - 1] if first_ai_i > 0 else None
        asker = (before.sender if before is not None
                 and (history[first_ai_i].ts - before.ts).total_seconds() <= cfg.asker_gap_s else None)
        if (0 <= gap <= cfg.followup_window_s and asker in (None, msg.sender)
                and all(m.sender == msg.sender for m in history[last_ai_i + 1:])):
            follow_up_member = current(last_ai.sender)

    team_has_ai_reply = any(m.sender_is_ai for m in history)

    return {
        "mentioned_ai": mentioned_ai,
        "mentioned_people": mentioned_people,
        "at_all": at_all,
        "quoted_ai": quoted_ai,
        # why a quote of an AI member's message does not settle who replies, or None
        "quote_handed_on": quote_handed_on,
        "open_ai": open_ai,
        "people_talking": people_talking,
        "person_directed": directed,
        "mentioned_names": mentioned_names(msg, room),
        "follow_up_member": follow_up_member,
        "team_has_ai_reply": team_has_ai_reply,
        # a new team: nobody here has had an AI reply yet. A host may show its @-mention tip once.
        "new_team": not team_has_ai_reply and room.default_member() is not None,
        # the room's one person, writing with nobody else here to talk to
        "solo_person": (len(room.people) == 1 and _norm(msg.sender) == _norm(room.people[0])
                        and not people_talking and room.default_member() is not None),
    }


# ---------------------------------------------------------------- the eight ordered rules

def _aware(ts: datetime) -> bool:
    return ts.tzinfo is not None and ts.utcoffset() is not None


def _validate_mentions(m: Message) -> None:
    given = m.mentions
    if given is None:
        return
    if not isinstance(given, Mentions):
        raise TypeError(f"message {m.id!r}: mentions must be a Mentions or None, not {type(given).__name__}")
    for name in ("ai", "people"):
        value = getattr(given, name)
        if not isinstance(value, (tuple, list)):
            raise TypeError(f"message {m.id!r}: Mentions.{name} must be a tuple of str, not {type(value).__name__} "
                            f'(for one entry write ("name",))')
        for entry in value:
            if not isinstance(entry, str):
                raise TypeError(f"message {m.id!r}: Mentions.{name} must contain str, not {type(entry).__name__}")
    if not isinstance(given.everyone, bool):
        raise TypeError(f"message {m.id!r}: Mentions.everyone must be a bool, not {type(given.everyone).__name__}")


def _validate_config(config: RouterConfig | None) -> None:
    if config is None:
        return
    if not isinstance(config, RouterConfig):
        raise TypeError(f"config must be a RouterConfig or None, not {type(config).__name__}")
    for name in ("followup_window_s", "asker_gap_s", "people_talking_gap_s", "exchange_lookback"):
        value = getattr(config, name)
        whole = name == "exchange_lookback"
        if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)):
            raise TypeError(f"RouterConfig.{name} must be {'an int' if whole else 'a number'}, "
                            f"not {type(value).__name__}")
        if not value > 0:      # also rejects NaN
            raise ValueError(f"RouterConfig.{name} must be greater than 0, not {value!r}")
    handles = config.at_all_handles
    if isinstance(handles, (str, bytes)) or not isinstance(handles, (frozenset, set, tuple, list)):
        raise TypeError(f"RouterConfig.at_all_handles must be a set of str, not {type(handles).__name__}")
    for handle in handles:
        if not isinstance(handle, str):
            raise TypeError(f"RouterConfig.at_all_handles must contain str, not {type(handle).__name__}")
        if not handle.strip() or handle.strip()[0] in _AT:
            raise ValueError(f"RouterConfig.at_all_handles: {handle!r} must be the non-empty word without the "
                             f'leading "@" (for example "team"); as written it could never be matched')


def validate_input(msg: Message, room: Room, history: list[Message], *, config: RouterConfig | None = None) -> None:
    """Reject input that `decide` cannot route correctly. Valid input passes unchanged.

    Raises TypeError for an argument of the wrong type (a `Message.mentions` that is not a `Mentions`
    or whose `ai` / `people` is a single string, a `config` that is not a `RouterConfig`), and
    ValueError for:
      - a `config` window or look-back that is not greater than 0;
      - a `config` @all word that is empty or starts with "@" (it could never be matched);
      - a message written by an AI member (those are history, not routed);
      - a room with no AI members (there is nobody to route to);
      - an AI member handle that is empty or starts with "@" (it could never be matched);
      - two AI members whose handles differ only in case (handles are matched without regard to case);
      - two AI members with the same name, ignoring case and surrounding spaces (decisions list members by name);
      - timestamps that mix timezone-aware and naive datetimes (they cannot be compared).
    """
    if not isinstance(msg, Message):
        raise TypeError(f"msg must be a Message, not {type(msg).__name__}")
    if not isinstance(room, Room):
        raise TypeError(f"room must be a Room, not {type(room).__name__}")
    _validate_config(config)
    if isinstance(history, (str, bytes)) or not isinstance(history, (list, tuple)):
        raise TypeError(f"history must be a list of Message (earlier messages, oldest first), "
                        f"not {type(history).__name__}")
    if isinstance(room.ai_members, (str, bytes)) or isinstance(room.people, (str, bytes)):
        raise TypeError("Room.people and Room.ai_members must be tuples, not a single string")
    for member in room.ai_members:
        if not isinstance(member, AIMember):
            raise TypeError(f"Room.ai_members must contain AIMember objects, not {type(member).__name__}")
        if not isinstance(member.handle, str):
            raise TypeError(f"AIMember {member.name!r}: handle must be a str, not {type(member.handle).__name__}")
        if not member.handle or member.handle.startswith("@"):
            raise ValueError(f"AIMember {member.name!r}: handle {member.handle!r} must be the non-empty handle "
                             f'without the leading "@" (for example "assistant")')
    handles = [m.handle.lower() for m in room.ai_members]
    if len(set(handles)) != len(handles):
        twice = sorted({h for h in handles if handles.count(h) > 1})
        raise ValueError(f"two AI members share the handle {twice[0]!r} (handles are matched without regard to case); "
                         f"give each AI member its own handle")
    names = [_norm(m.name) for m in room.ai_members]
    if len(set(names)) != len(names):
        twice = sorted({n for n in names if names.count(n) > 1})
        same = [m.name for m in room.ai_members if _norm(m.name) == twice[0]]
        raise ValueError(f"two AI members share the name {twice[0]!r} ({', '.join(map(repr, same))}; names are matched "
                         f"ignoring case and surrounding spaces); decisions list members by name, so give each AI "
                         f"member its own name")
    if not room.ai_members:
        raise ValueError("room has no AI members, so there is nobody to route to; do not route messages in this room")
    if msg.sender_is_ai:
        raise ValueError(f"message {msg.id!r} was written by an AI member (sender_is_ai=True); only people's "
                         f"messages are routed. Append AI messages to history instead")
    if not isinstance(msg.text, str):
        raise TypeError(f"message {msg.id!r}: text must be a str, not {type(msg.text).__name__}")
    if not isinstance(msg.ts, datetime):
        raise TypeError(f"message {msg.id!r}: ts must be a datetime, not {type(msg.ts).__name__}")
    _validate_mentions(msg)
    aware = _aware(msg.ts)
    for m in history:
        if not isinstance(m, Message):
            raise TypeError(f"history must contain Message objects, not {type(m).__name__}")
        if not isinstance(m.ts, datetime):
            raise TypeError(f"message {m.id!r}: ts must be a datetime, not {type(m.ts).__name__}")
        if _aware(m.ts) != aware:
            raise ValueError(f"message {msg.id!r} and history message {m.id!r} mix timezone-aware and naive "
                             f"timestamps; use one kind for every message in a room")
        _validate_mentions(m)


def history_before(msg: Message, history: list[Message]) -> list[Message]:
    """`history` without `msg` itself: a host that stores the new message before reading the
    recent ones back passes it twice, and `msg` would then count as its own previous message."""
    return [m for m in history if m.id != msg.id]


def decide(msg: Message, room: Room, history: list[Message], *, config: RouterConfig | None = None) -> Decision:
    """First matching rule wins. Cases the judge settles return `needs judge`, and
    `signals["judge_context"]` names why: at_all, people_talking, follow_up, new_team, unclear,
    or solo_person in place of them when the room's one person is writing.

    `msg` is a person's message, `history` the earlier messages of the room (oldest first, AI
    members' messages included; `msg` itself may be among them). `config` replaces the default time
    windows and @all words (`RouterConfig`). Raises TypeError or ValueError for input that cannot be
    routed; see `validate_input`.
    """
    validate_input(msg, room, history, config=config)
    cfg = resolve_config(config)
    history = history_before(msg, history)
    s = collect_signals(msg, room, history, config=cfg)

    def D(responders, mode, tier, by, reason):
        names = [responders] if isinstance(responders, str) else list(responders)
        if by == "needs judge" and s["solo_person"]:
            # One person with nobody else to talk to. The judge is told so, in place of the
            # people-talking and new-team lines, and may still answer "nobody" (a thank-you, a note
            # to self). If it answers "a person" or is unsure, the default member takes the message.
            s["judge_context"] = ["solo_person"]
            s["fallback_member"] = room.default_member().name
            reason += ", one person in the room"
        return Decision(names, mode, tier, by, reason, s)

    # 1. Addressed to an AI member: by @handle in the text, or in the host's `Message.mentions`.
    if s["mentioned_ai"]:
        return D(s["mentioned_ai"], "reply", "balanced", "rule 1",
                 f"@-mentioned: {', '.join(s['mentioned_ai'])}")
    # @all with no named member: an announcement ("standup moved") wants no reply; a request
    # ("everyone send status") does. The judge classifies act/inform, so this is
    # NOT an automatic reply from the default member.
    if s["at_all"]:
        s["judge_context"] = ["at_all"]
        return D([], "silent", None, "needs judge", "@all, no named member → judge (act/inform)")

    # 2. Addressed to people only: no AI acts.
    if s["mentioned_people"] and not s["mentioned_ai"]:
        return D([], "silent", None, "rule 2", f"people only: @{', @'.join(s['mentioned_people'])}")

    # 3. Quote of an AI member's message: that member, unless the text hands the quoted message to
    #    someone else (it speaks to another AI member by name, or addresses a person by name). Then
    #    the quote settles nothing and the later rules run.
    if s["quoted_ai"] and not s["quote_handed_on"]:
        return D(s["quoted_ai"], "reply", "balanced", "rule 3", f"quotes {s['quoted_ai']}")

    # 4. Open work by an AI member in this exchange: it continues, same model.
    if s["open_ai"]:
        return D(s["open_ai"], "continue_task", "inherit", "rule 4",
                 f"{', '.join(s['open_ai'])} has work in progress")

    # 5. People trading messages, no AI addressed. Aimed at one of them (it addresses a person by
    #    name, or answers / continues an exchange in which one addressed the other): nobody.
    #    Otherwise it may be a question put to the room, which structure cannot tell from chatter:
    #    the judge decides, told that people are talking.
    new_team = s["new_team"]
    if s["people_talking"]:
        if s["person_directed"]:
            return D([], "silent", None, "rule 5", f"people talking to each other ({s['person_directed']})")
        s["judge_context"] = ["people_talking"] + (["new_team"] if new_team else [])
        return D([], "silent", None, "needs judge",
                 "people talking, not aimed at a person (rule 5)" + (", new team (rule 7)" if new_team else ""))

    # 6. Follow-up within the window of an AI reply: the judge checks if it's meant for that member.
    if s["follow_up_member"]:
        s["judge_context"] = ["follow_up"]
        return D([], "silent", None, "needs judge",
                 f"follow-up to {s['follow_up_member']} within {cfg.followup_window_s}s (rule 6)")

    # 7. New team: the chat has never had an AI reply. The judge decides, told that people here may
    #    not know to @-mention: a question or request gets an AI member, chatter gets nobody.
    if new_team:
        s["judge_context"] = ["new_team"]
        return D([], "silent", None, "needs judge", "new team, no AI reply yet (rule 7)")

    # 8. Anything else goes to the judge.
    s["judge_context"] = ["unclear"]
    return D([], "silent", None, "needs judge", "unclear (rule 8)")
