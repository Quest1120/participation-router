"""Replay tool: run the router over a scripted chat and print each decision next to its expected.

Reads a room file + one JSON line per message (format: docs/REFERENCE.md). Needs no database, runs in CI.
AI members' own messages are history/context, never routed. A person's message line may carry
`expect` (responders) and `expect_rule` for self-checking, and any message line may carry
`mentions` ({"ai": [...], "people": [...], "everyone": false}): who the message mentions, used
instead of the @handles in its text. An AI member in the room file may carry `ref`, the host's
stable id, which a `mentions.ai` entry may then use.

Run:  participation-router chats/chat_a        (reads chat_a.room.json + chat_a.jsonl)
      participation-router chats/               (every chat in the folder)
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

from participation_router.router import AIMember, Mentions, Message, Room, decide

REPO_URL = "https://github.com/Quest1120/participation-router"


def load_room(path: Path) -> Room:
    d = json.loads(path.read_text())
    members = tuple(AIMember(m["name"], m["handle"].lower(), m.get("description", ""),
                             m.get("default", False), str(m.get("ref") or "")) for m in d["ai_members"])
    return Room(tuple(d["people"]), members)


def load_messages(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").split("\n") if line.strip()]


_MENTION_KEYS = ("ai", "people", "everyone")


def to_mentions(value, chat: str = "", message_id: str = "") -> Mentions | None:
    """A message line's optional `mentions` object as a `Mentions` (None when the line has none).

    Raises ValueError, naming the chat and the message id, for anything but an object with the keys
    `ai` and `people` (lists of strings) and `everyone` (true or false), each optional.
    """
    if value is None:
        return None
    where = f"chat {chat!r}, message {message_id!r}" if chat else f"message {message_id!r}"
    if not isinstance(value, dict):
        raise ValueError(f'{where}: "mentions" must be an object like {{"ai": [], "people": [], "everyone": false}}, '
                         f"not {type(value).__name__}")
    unknown = sorted(set(value) - set(_MENTION_KEYS))
    if unknown:
        raise ValueError(f'{where}: unknown key in "mentions": {", ".join(map(repr, unknown))} '
                         f"(known keys: {', '.join(_MENTION_KEYS)})")
    for key in ("ai", "people"):
        entries = value.get(key, [])
        if not isinstance(entries, list) or not all(isinstance(e, str) for e in entries):
            raise ValueError(f'{where}: "mentions"."{key}" must be a list of strings')
    if not isinstance(value.get("everyone", False), bool):
        raise ValueError(f'{where}: "mentions"."everyone" must be true or false')
    return Mentions(ai=tuple(value.get("ai", ())), people=tuple(value.get("people", ())),
                    everyone=value.get("everyone", False))


def to_message(row: dict, chat: str = "") -> Message:
    """One message line as a `Message`. `chat` is the chat's name, used in error messages."""
    return Message(id=row["id"], ts=datetime.fromisoformat(row["ts"]), sender=row["sender"],
                   sender_is_ai=row.get("sender_is_ai", False), text=row.get("text", ""),
                   quote_of=row.get("quote_of"), attachments=tuple(row.get("attachments", ())),
                   open_runs=tuple(row.get("open_runs", ())),
                   mentions=to_mentions(row.get("mentions"), chat, row["id"]))


def chat_files(stem: Path) -> tuple[Path, Path]:
    """The room file and the message file of a chat stem. The stem may hold dots ("proj.alpha"):
    the two endings are added to the whole name, not put in place of what follows its last dot."""
    return stem.with_name(stem.name + ".room.json"), stem.with_name(stem.name + ".jsonl")


def _load(stem: Path):
    """A chat stem's room, message lines and messages; `profile.ChatFileError` when a file cannot be read."""
    from participation_router.profile import load_chat_named
    return load_chat_named(stem.name, *chat_files(stem))


def run(stem: Path, loaded=None) -> int:
    room, rows, messages = loaded or _load(stem)
    history: list[Message] = []
    checked = mismatches = 0
    table: list[tuple[str, str, str, str, str | None, str]] = []   # id, sender, decision, rule, expected, ok
    for row, msg in zip(rows, messages, strict=True):
        if msg.sender_is_ai:
            history.append(msg)
            continue
        dec = decide(msg, room, history)
        got = ",".join(dec.responders) or ("needs_judge" if dec.decided_by == "needs judge" else "nobody")
        want = verdict = None
        if "expect" in row:
            checked += 1
            want = ",".join(row["expect"]) if row["expect"] else (
                "needs_judge" if "judge" in row.get("expect_rule", "") else "nobody")
            rule_ok = row.get("expect_rule", dec.decided_by) == dec.decided_by
            ok = (got == want) and rule_ok
            mismatches += not ok
            verdict = "OK" if ok else "MISMATCH (" + dec.reason + ")"
        table.append((str(msg.id), str(msg.sender), got, dec.decided_by, want, verdict or ""))
        history.append(msg)

    # Every column but the last grows to its longest value, so a long id or name, or several responders,
    # keep the table aligned.
    id_w = max([4] + [len(r[0]) for r in table])
    sender_w = max([len("sender")] + [len(r[1]) for r in table])
    got_w = max([22] + [len(r[2]) for r in table])
    want_w = max([22] + [len(r[4]) for r in table if r[4] is not None])
    print(f"{'id':<{id_w}} {'sender':<{sender_w}} {'decision':<{got_w}} {'rule':<12} {'expected':<{want_w}} ok")
    for mid, sender, got, rule, want, verdict in table:
        line = f"{mid:<{id_w}} {sender:<{sender_w}} {got:<{got_w}} {rule:<12}"
        if want is not None:
            line += f" {want:<{want_w}} {verdict}"
        print(line)

    if checked:
        print(f"\n{checked - mismatches}/{checked} routed messages match the expected decision + rule")
    else:
        print(f"\n{len(table)} message{'' if len(table) == 1 else 's'} routed. "
              f"None carries an expected answer (`expect`), so nothing was checked.")
    return 1 if mismatches else 0


def stems(target: Path) -> list[Path]:
    """A chat stem (chats/chat_a) or a folder of chats (every *.room.json in it, sorted)."""
    if target.is_dir():
        return sorted(p.with_name(p.name.removesuffix(".room.json")) for p in target.glob("*.room.json"))
    return [target]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", help="a chat stem (chats/chat_a) or a folder of chats (chats/)")
    target = Path(p.parse_args(argv).target)
    # The benchmark's scored chats are absent until their labels are frozen. Only the repository's own
    # benchmark folder gets that notice: a chat or folder of yours that is named "scored" is replayed as usual.
    if target.resolve().name == "scored":
        from participation_router.benchmark import scored_held_back
        notice = scored_held_back(target.resolve().parent, target)
        if notice:
            print(notice, file=sys.stderr)
            return 2
    found = stems(target)
    if not found:
        p.error("no *.room.json found")
    for stem in found:
        missing = [f for f in chat_files(stem) if not f.is_file()]
        if missing:
            where = f"{target} is not a folder, and " if stem == target else ""
            print(f"✗ {where}{missing[0]} not found. Pass a folder of chats (every *.room.json in it is replayed) or a "
                  f"chat stem such as chats/chat_a, which reads chat_a.room.json and chat_a.jsonl. "
                  f"The example chats are in the chats/ folder of the repository ({REPO_URL}); "
                  f"they are not part of the installed package.", file=sys.stderr)
            return 2
    from participation_router.profile import ChatFileError
    loaded = {}
    for stem in found:
        try:
            loaded[stem] = _load(stem)
        except ChatFileError as exc:   # names the chat and the message id or line, never the message text
            print(f"✗ could not read {stem}: {exc}", file=sys.stderr)
            return 2
        if not loaded[stem][0].ai_members:
            print(f"✗ {chat_files(stem)[0]}: the room has no AI members, so there is nobody to route to. "
                  f"Leave chats without an AI member out of the folder.", file=sys.stderr)
            return 2
    failed = 0
    for stem in found:
        if len(found) > 1:
            print(f"\n== {stem.name}")
        failed += run(stem, loaded[stem])
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
