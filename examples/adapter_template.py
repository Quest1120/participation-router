"""Adapter template: turn a chat product's own messages into Room / AIMember / Message.

The adapter is the part of an integration that decides how well the router works: every rule reads
a field this file fills in. Copy the file into your product and rewrite its first half: the three
functions marked REPLACE (`fetch_chats`, `to_room`, `to_messages`) and the helpers under them
(`to_message`, `parse_ts`, `render_text`, `open_runs_for`), which read the invented export's shape
too. Nothing below the line "keep as it is" reads your product's shape: it only calls the three
functions.

    python examples/adapter_template.py router-eval/chats    # write <chat>.room.json + <chat>.jsonl
    python examples/adapter_template.py --demo               # print each decision for the invented chat

The "host export" below is invented: a list of dicts shaped like a generic chat API (user ids, a
bot flag, mention entities, reply ids, ISO timestamps, a list of agent runs). No real product,
person or message is in it. Everything runs on this machine: no network, no model call.
The mapping, field by field, with what goes wrong when it is loose, is in docs/ADAPTING.md.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from participation_router import AIMember, Mentions, Message, Room, decide

# ---------------------------------------------------------------- an invented host export
# One chat. A real adapter reads this from the product's database or API instead (REPLACE 1).

HOST_EXPORT = [{
    "id": "launch-planning",
    "members": [
        {"id": "U1", "display_name": "Ines Okafor", "is_bot": False},
        {"id": "U2", "display_name": "Jonas Weller", "is_bot": False},
        {"id": "U3", "display_name": "Rin Takeda", "is_bot": False},
        {"id": "B1", "display_name": "Helper", "is_bot": True, "username": "helper", "is_default": True,
         "about": "the team's general assistant: drafts, summaries, look-ups"},
        {"id": "B2", "display_name": "Ledger", "is_bot": True, "username": "ledger",
         "about": "works with invoices, budgets and spreadsheets"},
    ],
    "messages": [
        {"id": "1000", "type": "member_joined", "user": "U3", "ts": "2026-03-02T08:59:00Z", "text": ""},
        # The person picked Ledger from a menu: a mention entity, and no "@" anywhere in the text.
        {"id": "1001", "user": "U1", "ts": "2026-03-02T09:00:05Z", "text": "can you total the March invoices?",
         "entities": [{"type": "mention", "user_id": "B2"}]},
        {"id": "1002", "user": "B2", "ts": "2026-03-02T09:00:40Z", "text": "March invoices total 48,210."},
        # A thread reply. It sits in 1001's thread but quotes nothing, so it gets no quote_of.
        {"id": "1003", "user": "U1", "ts": "2026-03-02T09:01:10Z", "text": "and February?", "thread_root": "1001"},
        {"id": "1004", "user": "B2", "ts": "2026-03-02T09:01:30Z", "text": "February invoices total 39,875."},
        # A mention chip of a person, stored as a token in the text plus an entity.
        {"id": "1005", "user": "U2", "ts": "2026-03-02T09:05:00Z", "text": "<@U3> are you joining the call at 3?",
         "entities": [{"type": "mention", "user_id": "U3"}]},
        {"id": "1006", "user": "U3", "ts": "2026-03-02T09:05:30Z", "text": "yes, see you there"},
        # A quote-reply of one message: the only case that becomes quote_of.
        {"id": "1007", "user": "U2", "ts": "2026-03-02T09:20:00Z", "text": "this looks low, are credit notes included?",
         "reply_to": "1002"},
        {"id": "1008", "user": "B2", "ts": "2026-03-02T09:20:20Z", "text": "Without credit notes. With them: 46,900."},
        {"id": "1009", "user": "U1", "ts": "2026-03-02T09:30:00Z", "text": "<@B1> draft the vendor summary for Friday",
         "entities": [{"type": "mention", "user_id": "B1"}]},
        # Helper is still working (see "runs"). Ines asked for that work; Jonas did not.
        {"id": "1010", "user": "U1", "ts": "2026-03-02T09:31:00Z", "text": "use the Q1 template",
         "files": [{"name": "q1_template.docx"}]},
        {"id": "1011", "user": "U2", "ts": "2026-03-02T09:31:20Z", "text": "lunch anyone?"},
        {"id": "1012", "user": "B1", "ts": "2026-03-02T09:34:00Z", "text": "The draft is in the shared folder."},
        {"id": "1013", "user": "U3", "ts": "2026-03-02T09:50:00Z", "text": "reminder: timesheets are due today",
         "entities": [{"type": "mention_everyone"}]},
    ],
    # Agent runs: which agent worked, for whom, started by which message, from when to when.
    "runs": [
        {"bot_id": "B1", "requested_by": "U1", "trigger_message_id": "1009",
         "started_at": "2026-03-02T09:30:02Z", "finished_at": "2026-03-02T09:34:00Z"},
    ],
}]

_MENTION_TOKEN = re.compile(r"<@([A-Za-z0-9]+)>")


# ---------------------------------------------------------------- the three functions to replace

def fetch_chats() -> list[tuple[str, dict]]:
    """REPLACE 1 of 3: read a sample of real chats from your product, on your own machine.

    Return one (name, chat) pair per chat. `name` becomes the file name (<name>.room.json,
    <name>.jsonl) after `file_stem` has made it safe, and that file name is the chat's name in label
    files, so keep it the same from one export to the next. Two names that give the same file name
    stop the export. `chat` is whatever your store gives: `to_room` and `to_messages` are its only
    readers.

    Leave out chats that have no AI member that can reply: there is nobody to route to in them
    (`export` skips them and says how many). For a first measurement, pick chats that add up to 100
    or more messages written by people.
    """
    return [(chat["id"], chat) for chat in HOST_EXPORT]


def to_room(chat: dict) -> Room:
    """REPLACE 2 of 3: the people and the AI members that are in the chat now.

    - `people`: display names. They are how the rules tell a person from an AI member in the text.
    - One `AIMember` per agent that can reply. `name` is the name its messages carry and the name
      decisions return; `handle` is what people type after "@"; `description` is all the judge
      knows about it; `ref` is your stable id, so a later rename does not break your records.
    - Bots that never reply to people (a build notifier, a webhook) are not AI members.
    """
    people = tuple(m["display_name"] for m in chat["members"] if not m["is_bot"])
    ai = tuple(AIMember(name=m["display_name"], handle=m["username"], description=m.get("about", ""),
                        default=m.get("is_default", False), ref=m["id"])
               for m in chat["members"] if m["is_bot"])
    return Room(people=people, ai_members=ai)


def to_messages(chat: dict, room: Room) -> list[Message]:
    """REPLACE 3 of 3: every message of the chat as a `Message`, people's and AI members' alike.

    Rows that are not chat messages (joins, renames, pins) are left out. The order does not matter
    here: `convert` sorts by time. The mapping of one row is `to_message`, just below.
    """
    return [m for m in (to_message(raw, chat, room) for raw in chat["messages"]) if m is not None]


# ---------------------------------------------------------------- helpers of the three functions
# These read the invented export's shape as well. Rewrite them for your product, or delete the ones
# your `to_messages` does not need.

def to_message(raw: dict, chat: dict, room: Room) -> Message | None:
    """One host message as a `Message`, or None for a row that is not a chat message.

    Each field is a signal a rule reads, so map it only from what the host really records:
    - `sender`: the CURRENT display name, looked up by stable id (a renamed member keeps one identity).
    - `mentions`: the host's own mention entities. When they are set the text is not parsed for
      @handles, so pass `Mentions()` for "this message mentions nobody". An `ai` entry is the
      member's name, handle or `ref`; an entry that matches no AI member of the room is ignored
      without an error, and `room-benchmark profile` counts those.
    - `quote_of`: only when the message quotes or replies to ONE message. Thread membership is not a quote.
    - `open_runs`: only the agents working on THIS sender's request at that moment (see `open_runs_for`).
    """
    if raw.get("type", "message") != "message":            # joins, renames, pins: not messages
        return None
    members = {m["id"]: m for m in chat["members"]}
    author = members.get(raw["user"])
    if author is None:                                     # an account that has left: keep the text as context
        author = {"display_name": raw.get("user_name", raw["user"]), "is_bot": False}
    entities = raw.get("entities", ())
    mentioned = [members[e["user_id"]] for e in entities if e["type"] == "mention" and e["user_id"] in members]
    mentions = Mentions(
        ai=tuple(m["display_name"] for m in mentioned if m["is_bot"] and room.by_name(m["display_name"])),
        people=tuple(m["display_name"] for m in mentioned if not m["is_bot"]),
        everyone=any(e["type"] == "mention_everyone" for e in entities),
    )
    ts = parse_ts(raw["ts"])
    return Message(
        id=raw["id"],
        ts=ts,
        sender=author["display_name"],
        sender_is_ai=bool(author["is_bot"]),
        text=render_text(raw.get("text", ""), members),
        quote_of=raw.get("reply_to"),                      # NOT raw.get("thread_root")
        attachments=tuple(f["name"] for f in raw.get("files", ())),
        open_runs=() if author["is_bot"] else open_runs_for(raw, ts, chat, members),
        mentions=mentions,
    )


def parse_ts(value: str) -> datetime:
    """An ISO 8601 string as a timezone-aware UTC datetime. Every message of a room must be the same
    kind (all aware, or all naive); converting everything to aware UTC here is the simple way. A host
    that stores epoch seconds or milliseconds converts them here instead."""
    ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if ts.tzinfo is None:                      # a host that stores naive UTC: say so once, here
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def render_text(text: str, members: dict) -> str:
    """The text as the person saw it: a mention token becomes "@Display Name". The judge and a person
    labelling the chat read this text; the rules read `mentions`, not these "@" signs."""
    def name(match: re.Match) -> str:
        member = members.get(match.group(1))
        return "@" + member["display_name"] if member else match.group(0)
    return _MENTION_TOKEN.sub(name, text)


def open_runs_for(raw: dict, ts: datetime, chat: dict, members: dict) -> tuple[str, ...]:
    """Names of the agents whose unfinished work this message continues: the run was in progress when
    the message was sent, and the sender is the person who asked for it. A run that is merely open in
    the room is not listed, or rule 4 would hand that agent every message written while it works.

    This scope still sends EVERY message the requester writes during the run to the agent, with no
    model call: also a "yes" that answers another person's question, and a quote-reply to another
    person's message. If your product knows that a message replies to another person, list no run on
    it. If it can tell which messages belong to the task (a task thread, a reply to the agent's
    message), list the run only on those. If it cannot, check the unwanted replies that rule 4 makes
    in your labelled results."""
    names = []
    for run in chat.get("runs", ()):
        started = parse_ts(run["started_at"])
        finished = parse_ts(run["finished_at"]) if run.get("finished_at") else None
        in_progress = started < ts and (finished is None or ts < finished)
        if in_progress and run["requested_by"] == raw["user"] and run["bot_id"] in members:
            names.append(members[run["bot_id"]]["display_name"])
    return tuple(dict.fromkeys(names))


# ================================================================ keep as it is
# Nothing from here on reads the product's own shape.

def convert(chat) -> tuple[Room, list[Message]]:
    """One host chat as a room and its messages, oldest first."""
    room = to_room(chat)
    return room, sorted(to_messages(chat, room), key=lambda m: m.ts)


# ---------------------------------------------------------------- chat files

def room_to_dict(room: Room) -> dict:
    """The room file. `ref` is written when the member has one, so that a `mentions.ai` entry given
    as a ref still finds its member when the files are read back."""
    members = []
    for m in room.ai_members:
        row = {"name": m.name, "handle": m.handle, "description": m.description, "default": m.default}
        if m.ref:
            row["ref"] = m.ref
        members.append(row)
    return {"people": list(room.people), "ai_members": members}


def message_to_row(msg: Message) -> dict:
    """One line of <chat>.jsonl. Optional fields are written only when they hold something, except
    `mentions`: an empty one still means "the host says this message mentions nobody"."""
    row: dict = {"id": msg.id, "ts": msg.ts.isoformat(), "sender": msg.sender}
    if msg.sender_is_ai:
        row["sender_is_ai"] = True
    row["text"] = msg.text
    if msg.quote_of:
        row["quote_of"] = msg.quote_of
    if msg.attachments:
        row["attachments"] = list(msg.attachments)
    if msg.open_runs:
        row["open_runs"] = list(msg.open_runs)
    if msg.mentions is not None:
        row["mentions"] = {"ai": list(msg.mentions.ai), "people": list(msg.mentions.people),
                           "everyone": msg.mentions.everyone}
    return row


def file_stem(name) -> str:
    """A chat's name as a file name: anything but letters, digits, "-", "_" and "." becomes "_".

    The result, not the name it was made from, is what every command of this library calls the chat,
    and so the chat name in label files. Different names can give the same result ("a b" and "a/b",
    or two names that differ only in upper and lower case on a file system that ignores case);
    `export` stops when that happens."""
    return re.sub(r"[^\w.-]+", "_", str(name)).strip(".") or "chat"


def write_chat_files(folder: Path, stem: str, room: Room, messages: list[Message]) -> None:
    """Write <stem>.room.json and <stem>.jsonl, the two files every command of this library reads."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stem}.room.json").write_text(
        json.dumps(room_to_dict(room), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / f"{stem}.jsonl").write_text(
        "".join(json.dumps(message_to_row(m), ensure_ascii=False) + "\n" for m in messages), encoding="utf-8")


class SameFileName(ValueError):
    """Two chats whose names give the same file name. `export` raises it before it writes anything."""


def export(folder: Path) -> tuple[int, int]:
    """Convert every fetched chat and write its files. Returns (how many messages people wrote, how
    many chats were skipped because they have no AI member: there is nobody to route to in them).

    Raises SameFileName when two chats would get the same file name: one would overwrite the other
    and their labels could not be told apart. Every chat is converted and every name checked before
    the first file is written, so an export that stops this way, or on an error in the mapping
    functions, writes nothing."""
    skipped = 0
    converted: list[tuple[str, Room, list[Message]]] = []
    taken: dict[str, tuple[object, str]] = {}              # file name, compared without case → (chat name, file name)
    for name, chat in fetch_chats():
        room, messages = convert(chat)
        if not room.ai_members:
            skipped += 1
            continue
        stem = file_stem(name)
        if stem.casefold() in taken:
            first, first_stem = taken[stem.casefold()]
            clash = (f"{first!r} and {name!r} both give the file name {stem!r}" if stem == first_stem else
                     f"{first!r} gives the file name {first_stem!r} and {name!r} gives {stem!r}, which are the "
                     f"same file where upper and lower case are not told apart")
            raise SameFileName(f"two chats would be written to the same files: {clash}. Nothing was written. "
                               f"Return names from fetch_chats that still differ once everything but letters, "
                               f"digits, '-', '_' and '.' is replaced, ignoring case (a stable chat id works).")
        taken[stem.casefold()] = (name, stem)
        converted.append((stem, room, messages))
    for stem, room, messages in converted:
        write_chat_files(folder, stem, room, messages)
    return sum(not m.sender_is_ai for _, _, messages in converted for m in messages), skipped


# ---------------------------------------------------------------- demo

def demo() -> None:
    """Route the converted chat the way a live host would: rules only, no model."""
    for _name, chat in fetch_chats():
        room, messages = convert(chat)
        if not room.ai_members:                            # nobody to route to: `decide` would raise
            continue
        history: list[Message] = []
        rows: list[tuple[Message, str, str, str]] = []
        for msg in messages:
            if not msg.sender_is_ai:                       # only people's messages are routed
                decision = decide(msg, room, history)
                unresolved = decision.decided_by == "needs judge"
                who = ", ".join(decision.responders) or ("(judge)" if unresolved else "nobody")
                rows.append((msg, who, decision.decided_by, decision.reason))
            history.append(msg)                            # AI replies too: later rules depend on them
        width = max([14] + [len(who) for _, who, _, _ in rows])    # long or several names keep the columns aligned
        for msg, who, decided_by, reason in rows:
            print(f"{msg.sender}: {msg.text}")
            print(f"  → {who:<{width}} {decided_by:<12} {reason}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", nargs="?", type=Path, help="folder to write <chat>.room.json and <chat>.jsonl into")
    parser.add_argument("--demo", action="store_true", help="print the rules' decision for each message of the chat")
    args = parser.parse_args(argv)
    if args.out is None and not args.demo:
        parser.error("pass a folder to write chat files into, or --demo")
    if args.out is not None:
        try:
            count, skipped = export(args.out)
        except SameFileName as exc:                        # any other error is a fault in the mapping: let it show
            print(f"✗ {exc}")
            return 2
        print(f"{count} messages from people → {args.out} (message text stays in these files, on this machine)")
        if skipped:
            print(f"{skipped} chats without an AI member were left out")
        print(f"next: room-benchmark profile {args.out}")
    if args.demo:
        demo()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
