"""Profile a folder of chats: what the router would see in them, in numbers only.

`room-benchmark profile <folder>` reads every `<chat>.room.json` + `<chat>.jsonl` in a folder and
reports how the chats are built: how many messages people and AI members wrote, which signals the
messages carry (mentions, quotes, open runs), how the timestamps are spaced, and which rule settles
each person's message. Run it on your own chats before integrating, to see which signals your export
fills and what share of messages the rules settle without a model.

The report holds counts, shares and time statistics only. It never contains message text, names of
people or AI members, handles, chat names or message ids, so it can be run on private chats and the
report passed on. No model is called and nothing is sent anywhere.

When a chat file cannot be read there is no report: the command prints one error line instead, and
that line names the chat and the message id at fault (the line number when the line has no readable
id, "room file" or "message file" when the fault is not in one message) and the key or timestamp
value that was wrong, so that it can be fixed. Do not pass that line on where chat names must stay private.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import fields
import json
from pathlib import Path
import statistics
import sys

from participation_router.router import (
    RouterConfig,
    _validate_config,
    decide,
    message_mentions,
    resolve_config,
    unmatched_ai_mentions,
)

#: Below this many person messages the shares are rough.
MIN_PERSON_MESSAGES = 100
#: Timestamps are reported as looking synthetic from this share of regular gaps, given enough gaps to tell.
SYNTHETIC_GAP_SHARE = 0.5
MIN_GAPS = 5

_NUMBER_FIELDS = ("followup_window_s", "asker_gap_s", "people_talking_gap_s", "exchange_lookback")


def _share(n: int, d: int) -> dict:
    """A count and its share of `d` (None when there is nothing to take a share of)."""
    return {"n": n, "share": round(n / d, 4) if d else None}


def _spread(values: list[int]) -> dict:
    if not values:
        return {"min": None, "median": None, "max": None}
    return {"min": min(values), "median": statistics.median(values), "max": max(values)}


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(q * (len(ordered) - 1))))]


def _seconds(later, earlier) -> float | None:
    """Seconds from `earlier` to `later`, or None when the two timestamps cannot be compared."""
    try:
        return (later.ts - earlier.ts).total_seconds()
    except TypeError:      # one has a timezone and the other has none
        return None


def _rule_order(key: str) -> tuple:
    head, _, number = key.partition(" ")
    return (0, int(number), "") if head == "rule" and number.isdigit() else (1, 0, key)


def profile_chats(chats, config: RouterConfig | None = None) -> dict:
    """The profile of `chats` (what `scoring.load_chats` returns) as a dict of counts, shares and seconds.

    `config` sets the time windows and @all words used for the mention, timing and rule numbers; without
    one the defaults apply. The result holds no message text, names, handles, chat names or ids.
    Raises TypeError or ValueError for a `config` the router would refuse.
    """
    _validate_config(config)
    cfg = resolve_config(config)
    n_messages = n_ai = n_person = 0
    people_per_room: list[int] = []
    ai_per_room: list[int] = []
    with_default = 0
    signals: Counter[str] = Counter()
    gaps: list[float] = []
    regular_gaps = uncomparable = 0
    timing: Counter[str] = Counter()
    decided_by: Counter[str] = Counter()
    judge_context: Counter[str] = Counter()
    not_routed: Counter[str] = Counter()

    for _chat, room, messages in chats:
        people_per_room.append(len(room.people))
        ai_per_room.append(len(room.ai_members))
        with_default += room.default_member() is not None
        history: list = []
        last_ai = None
        previous_gap = None
        for msg in messages:
            n_messages += 1
            gap = _seconds(msg, history[-1]) if history else None
            if history:
                if gap is None:
                    uncomparable += 1
                else:
                    gaps.append(gap)
                    regular_gaps += gap == 0 or gap == previous_gap
                    timing["out_of_order"] += gap < 0
                previous_gap = gap
            if msg.sender_is_ai:
                n_ai += 1
                last_ai = msg
                history.append(msg)
                continue

            n_person += 1
            mentions = message_mentions(msg, room, cfg)
            signals["mentions_ai_member"] += bool(mentions.ai)
            signals["mentions_person_only"] += bool(mentions.people) and not mentions.ai
            signals["at_all"] += mentions.everyone
            signals["any_mention"] += mentions.any
            signals["structured_mentions"] += msg.mentions is not None
            signals["structured_ai_entry_unmatched"] += bool(unmatched_ai_mentions(msg, room))
            signals["open_runs"] += bool(msg.open_runs)
            if msg.quote_of:
                signals["quote"] += 1
                quoted = next((m for m in history if m.id == msg.quote_of), None)
                signals["quote_of_ai_message"] += quoted is not None and quoted.sender_is_ai
                signals["quote_target_not_in_chat"] += quoted is None

            timing["inside_people_talking_gap"] += gap is not None and 0 <= gap <= cfg.people_talking_gap_s
            since_ai = _seconds(msg, last_ai) if last_ai is not None else None
            timing["inside_followup_window"] += since_ai is not None and 0 <= since_ai <= cfg.followup_window_s

            try:
                decision = decide(msg, room, history, config=cfg)
            except (TypeError, ValueError) as exc:
                # The error text may quote names or ids, so only its type is kept.
                not_routed[type(exc).__name__] += 1
            else:
                decided_by[decision.decided_by] += 1
                if decision.decided_by == "needs judge":
                    judge_context["+".join(decision.signals.get("judge_context") or ["unclear"])] += 1
            history.append(msg)

    n_chats = len(people_per_room)
    n_gaps = len(gaps)
    regular_share = regular_gaps / n_gaps if n_gaps else None
    looks_synthetic = n_gaps >= MIN_GAPS and regular_share >= SYNTHETIC_GAP_SHARE
    needs_judge = decided_by["needs judge"]
    by_rules = sum(n for key, n in decided_by.items() if key != "needs judge")
    text_parsed = n_person - signals["structured_mentions"]
    without_default = n_chats - with_default

    warnings = []
    if n_person and not signals["quote"]:
        warnings.append("No message has a quote: the host may not have mapped replies or threads to quote_of, "
                        "so rule 3 never applies.")
    if n_messages and not n_ai:
        warnings.append("No chat has a message from an AI member: AI replies must be appended to the history, "
                        "or follow-ups and quotes of them cannot be seen.")
    if looks_synthetic:
        warnings.append(f"Timestamps look synthetic: {regular_gaps} of {n_gaps} gaps between consecutive messages "
                        "are zero or equal to the gap before, so the timing rules may not behave as on real chats.")
    if timing["out_of_order"]:
        warnings.append(f"{timing['out_of_order']} messages are earlier than the message before them: "
                        "messages must be in time order, oldest first.")
    if n_person < MIN_PERSON_MESSAGES:
        warnings.append(f"Only {n_person} messages written by people (fewer than {MIN_PERSON_MESSAGES}): "
                        "the shares are rough.")
    if without_default:
        warnings.append(f"{without_default} of {n_chats} rooms have no default member: rule 7 and the "
                        "solo-person fallback do nothing there.")
    if signals["any_mention"] and not signals["structured_mentions"]:
        warnings.append("Every mention was read from the message text: does the host have structured mentions "
                        "(user ids, mention chips) it could pass as `mentions`?")
    if signals["structured_ai_entry_unmatched"]:
        warnings.append(f"{signals['structured_ai_entry_unmatched']} messages carry a structured mention of an AI "
                        "member that matches no AI member of their room, so it is ignored: write each `ai` entry "
                        "as the member's name or handle, or as its `ref` when the room file carries that `ref`.")
    if not_routed:
        warnings.append(f"{sum(not_routed.values())} messages could not be routed (invalid input, for example a "
                        "room with no AI members or mixed timezone-aware and naive timestamps).")

    return {
        "config": {**{name: getattr(cfg, name) for name in _NUMBER_FIELDS},
                   "at_all_handles_count": len(cfg.at_all_handles)},
        "chats": {
            "chats": n_chats,
            "messages": n_messages,
            "written_by_people": _share(n_person, n_messages),
            "written_by_ai_members": _share(n_ai, n_messages),
            "people_per_room": _spread(people_per_room),
            "ai_members_per_room": _spread(ai_per_room),
            "rooms_with_default_member": _share(with_default, n_chats),
        },
        "signals": {
            "person_messages": n_person,
            "mentions_ai_member": _share(signals["mentions_ai_member"], n_person),
            "mentions_person_only": _share(signals["mentions_person_only"], n_person),
            "at_all": _share(signals["at_all"], n_person),
            "quote": _share(signals["quote"], n_person),
            "quote_of_ai_message": _share(signals["quote_of_ai_message"], signals["quote"]),
            "quote_target_not_in_chat": _share(signals["quote_target_not_in_chat"], signals["quote"]),
            "open_runs": _share(signals["open_runs"], n_person),
            "structured_mentions": _share(signals["structured_mentions"], n_person),
            "structured_ai_entry_unmatched": _share(signals["structured_ai_entry_unmatched"],
                                                    signals["structured_mentions"]),
            "mentions_parsed_from_text": _share(text_parsed, n_person),
        },
        "timing": {
            "gaps": n_gaps,
            "zero_or_repeated_gaps": _share(regular_gaps, n_gaps),
            "out_of_order": timing["out_of_order"],
            "uncomparable_timestamps": uncomparable,
            "looks_synthetic": looks_synthetic,
            "median_gap_s": statistics.median(gaps) if gaps else None,
            "p90_gap_s": _percentile(gaps, 0.9),
            "inside_people_talking_gap": _share(timing["inside_people_talking_gap"], n_person),
            "inside_followup_window": _share(timing["inside_followup_window"], n_person),
        },
        "rules": {
            "person_messages": n_person,
            "settled_by_rules": _share(by_rules, n_person),
            "needs_judge": _share(needs_judge, n_person),
            "not_routed": _share(sum(not_routed.values()), n_person),
            "decided_by": {key: _share(decided_by[key], n_person) for key in sorted(decided_by, key=_rule_order)},
            "needs_judge_by_context": {key: _share(judge_context[key], needs_judge) for key in sorted(judge_context)},
            "not_routed_by_error": {key: not_routed[key] for key in sorted(not_routed)},
        },
        "warnings": warnings,
    }


# ---------------------------------------------------------------- text report

def _count(value: dict) -> str:
    if value["share"] is None:
        return f"{value['n']} (–)"
    return f"{value['n']} ({100 * value['share']:.0f}%)"


def _number(value) -> str:
    if value is None:
        return "–"
    return f"{value:g}" if isinstance(value, float) else str(value)


def _three(value: dict) -> str:
    return " / ".join(_number(value[k]) for k in ("min", "median", "max"))


def _table(title: str, rows: list[tuple[str, str]]) -> list[str]:
    width = max(len(label) for label, _ in rows)
    return [title] + [f"  {label:<{width}}  {value}" for label, value in rows] + [""]


def render(profile: dict) -> str:
    """The profile as plain text: one table per section, shares as "n (x%)"."""
    cfg, chats, sig, timing, rules = (profile[k] for k in ("config", "chats", "signals", "timing", "rules"))
    lines = _table("Chats", [
        ("chats", str(chats["chats"])),
        ("messages", str(chats["messages"])),
        ("written by people", _count(chats["written_by_people"])),
        ("written by AI members", _count(chats["written_by_ai_members"])),
        ("people per room (min / median / max)", _three(chats["people_per_room"])),
        ("AI members per room (min / median / max)", _three(chats["ai_members_per_room"])),
        ("rooms with a default member", _count(chats["rooms_with_default_member"])),
    ])
    lines += _table(f"Signals (share of the {sig['person_messages']} messages written by people)", [
        ("mentions an AI member", _count(sig["mentions_ai_member"])),
        ("mentions people only", _count(sig["mentions_person_only"])),
        ("addresses everyone (@all)", _count(sig["at_all"])),
        ("has a quote (quote_of)", _count(sig["quote"])),
        ("  of those, quote an AI member's message", _count(sig["quote_of_ai_message"])),
        ("  of those, quoted message not in the chat", _count(sig["quote_target_not_in_chat"])),
        ("has open_runs", _count(sig["open_runs"])),
        ("carries structured mentions", _count(sig["structured_mentions"])),
        ("  of those, an AI entry matches no AI member", _count(sig["structured_ai_entry_unmatched"])),
        ("mentions parsed from the text", _count(sig["mentions_parsed_from_text"])),
    ])
    lines += _table("Timing", [
        ("gaps between consecutive messages", str(timing["gaps"])),
        ("  zero or equal to the gap before", _count(timing["zero_or_repeated_gaps"])),
        ("  message earlier than the one before", str(timing["out_of_order"])),
        ("timestamps look synthetic", "yes" if timing["looks_synthetic"] else "no"),
        ("median gap (s)", _number(timing["median_gap_s"])),
        ("p90 gap (s)", _number(timing["p90_gap_s"])),
        (f"at most {_number(cfg['people_talking_gap_s'])} s after the message before (people-talking gap)",
         _count(timing["inside_people_talking_gap"])),
        (f"at most {_number(cfg['followup_window_s'])} s after the latest AI message (follow-up window)",
         _count(timing["inside_followup_window"])),
    ])
    rule_rows = [("settled by the rules, no model", _count(rules["settled_by_rules"]))]
    rule_rows += [(f"  {key}", _count(value)) for key, value in rules["decided_by"].items() if key != "needs judge"]
    rule_rows.append(("goes to the judge", _count(rules["needs_judge"])))
    rule_rows += [(f"  {key}", _count(value)) for key, value in rules["needs_judge_by_context"].items()]
    if rules["not_routed"]["n"]:
        rule_rows.append(("could not be routed (invalid input)", _count(rules["not_routed"])))
        rule_rows += [(f"  {key}", str(n)) for key, n in rules["not_routed_by_error"].items()]
    lines += _table(f"Rule coverage (share of the {rules['person_messages']} messages written by people; "
                    "judge contexts as a share of those that go to the judge)", rule_rows)
    lines.append("Warnings")
    lines += [f"  - {w}" for w in profile["warnings"]] or ["  none"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- command line

def config_from_json(text: str) -> RouterConfig:
    """An argparse type: a JSON object of `RouterConfig` fields, e.g. '{"followup_window_s": 300}'."""
    known = [f.name for f in fields(RouterConfig)]
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise argparse.ArgumentTypeError(f"expected a JSON object with any of: {', '.join(known)}")
    unknown = sorted(set(value) - set(known))
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown field {unknown[0]!r} (known fields: {', '.join(known)})")
    handles = value.get("at_all_handles")
    if isinstance(handles, list) and all(isinstance(h, str) for h in handles):
        value["at_all_handles"] = frozenset(handles)
    config = RouterConfig(**value)
    try:
        _validate_config(config)
    except (TypeError, ValueError) as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return config


def add_subparser(sub) -> None:
    """Add the `profile` command to an argparse subparsers object."""
    p = sub.add_parser("profile", help="report the structure of a folder of chats (counts and timing only, "
                                       "no message text or names): signal coverage and what the rules settle",
                       description="Report the structure of a folder of chats. The report holds counts, shares "
                                   "and time statistics only: no message text, names, handles, chat names or "
                                   "message ids. If a chat file cannot be read, the one error line printed "
                                   "instead does name the chat and the message id at fault.")
    p.add_argument("chats", type=Path, help="folder of <chat>.room.json + <chat>.jsonl files")
    p.add_argument("--json", action="store_true", help="print the report as JSON")
    p.add_argument("--config-json", type=config_from_json, default=None, metavar="JSON",
                   help='RouterConfig fields as a JSON object, e.g. \'{"followup_window_s": 300}\'')


class ChatFileError(ValueError):
    """A chat file that cannot be read. The text names the chat and, for a message line, its id or line number."""


_READ_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError)


def _detail(exc: Exception) -> str:
    return f"{type(exc).__name__}: " + (f"missing key {exc}" if isinstance(exc, KeyError) else str(exc))


def load_chat_named(chat: str, room_path: Path, messages_path: Path) -> tuple[object, list[dict], list]:
    """One chat as (room, message lines as dicts, the same lines as `Message`s), with every failure turned
    into a `ChatFileError` that says where it is: the chat, the file, and for a message line its id (or its
    line number when the line has no readable id). The error never quotes message text."""
    from participation_router.replay import load_room, to_message

    try:
        room = load_room(room_path)
    except _READ_ERRORS as exc:
        raise ChatFileError(f"chat {chat!r}, room file: {_detail(exc)}") from exc
    try:
        lines = messages_path.read_text(encoding="utf-8").split("\n")
    except _READ_ERRORS as exc:
        raise ChatFileError(f"chat {chat!r}, message file: {_detail(exc)}") from exc
    rows, messages = [], []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        where = f"chat {chat!r}, line {number}"
        try:
            row = json.loads(line)
            if isinstance(row, dict) and "id" in row:
                where = f"chat {chat!r}, message {row['id']!r}"
            message = to_message(row, chat)
        except _READ_ERRORS as exc:
            detail = _detail(exc)
            if isinstance(exc, ValueError) and str(exc).startswith(f"chat {chat!r}, message "):
                raise ChatFileError(str(exc)) from exc         # the loader already said where
            raise ChatFileError(f"{where}: {detail}") from exc
        if not isinstance(message.text, str):                  # the type only: the value may be private
            raise ChatFileError(f'{where}: "text" must be a string, not {type(message.text).__name__}')
        rows.append(row)
        messages.append(message)
    return room, rows, messages


def load_chats_named(folder: Path) -> list[tuple[str, object, list]]:
    """`scoring.load_chats`, with every failure turned into a `ChatFileError` (see `load_chat_named`)."""
    chats = []
    for room_path in sorted(folder.glob("*.room.json")):
        chat = room_path.name.removesuffix(".room.json")
        room, _rows, messages = load_chat_named(chat, room_path, folder / f"{chat}.jsonl")
        chats.append((chat, room, messages))
    return chats


def run(args) -> int:
    """Print the profile of the chats in `args.chats`. Returns 0, or 2 when the folder cannot be read."""
    folder = Path(args.chats)
    if not folder.is_dir() or not any(folder.glob("*.room.json")):
        print(f"✗ no *.room.json in {folder}. Pass a folder with one <chat>.room.json and one <chat>.jsonl "
              f"per chat.", file=sys.stderr)
        return 2
    try:
        chats = load_chats_named(folder)
    except ChatFileError as exc:
        # The line names the chat, the message id (or line number) and the key or timestamp at fault (the
        # module text and --help say so); it does not quote message text.
        print(f"✗ could not read the chats in {folder}: {exc}", file=sys.stderr)
        return 2
    profile = profile_chats(chats, getattr(args, "config_json", None))
    if getattr(args, "json", False):
        print(json.dumps(profile, ensure_ascii=False, indent=2))
    else:
        print(render(profile), end="")
    return 0
