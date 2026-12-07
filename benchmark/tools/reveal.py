#!/usr/bin/env python3
"""Label a chat one message at a time. You see the chat only up to the message you are labelling;
the next part appears after you have recorded your answer, and an answer cannot be changed.

  reveal.py <labeller> <chat> room                      the people and AI members in the room
  reveal.py <labeller> <chat> next                      show the chat up to the next message to label
                                                        (after each answer the next part is shown automatically)
  reveal.py <labeller> <chat> answer <id> nobody [--note "..."]
  reveal.py <labeller> <chat> answer <id> one_of <Member>[,<Member>...] [--note "..."]
  reveal.py <labeller> <chat> answer <id> all_of <Member>,<Member>[,...] [--note "..."]
  reveal.py <labeller> <chat> status

Why: the test chats are written with an AI reply wherever the author's answer says one is due, so a labeller
who can read ahead can read the answer off the next line. Chats come from $REVEAL_CHATS (a folder of
<chat>.room.json + <chat>.jsonl), answers go to $REVEAL_STATE/<labeller>/<chat>.json.
"""
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
#: Where the chats are read from and where each labeller's answers are kept. Point REVEAL_CHATS at a copy
#: of the chats outside the labeller's view; the tool is the only thing a labeller should open.
D = Path(os.environ.get("REVEAL_CHATS", HERE / ".d"))
STATE = Path(os.environ.get("REVEAL_STATE", HERE / "state"))
KINDS = ("nobody", "one_of", "all_of")


def _line(row: dict, by_id: dict) -> str:
    """One message as the labeller sees it: who, when, the text, and what came with it."""
    tag = "AI" if row.get("sender_is_ai") else "person"
    out = f"[{row['id']}] {row['ts']}  {row['sender']} ({tag}): {row.get('text', '')}"
    extra = []
    if row.get("attachments"):
        extra.append("attachments: " + ", ".join(row["attachments"]))
    if row.get("quote_of"):
        quoted = by_id.get(row["quote_of"])
        extra.append(f"quotes [{row['quote_of']}] {quoted['sender']}: {quoted.get('text', '')[:160]}" if quoted
                     else f"quotes {row['quote_of']}")
    if row.get("open_runs"):
        extra.append("AI members with work in progress right now: " + ", ".join(row["open_runs"]))
    return out + "".join("\n      " + e for e in extra)


def _check_answer(kind: str, members: list[str], ai: list[str]) -> str | None:
    """Why an answer is not acceptable, or None."""
    if kind not in KINDS:
        return "kind must be nobody, one_of or all_of"
    if kind == "nobody" and members:
        return "nobody takes no members"
    if kind == "one_of" and not members:
        return "one_of needs at least one member"
    if kind == "all_of" and len(members) < 2:
        return "all_of needs at least two members"
    bad = [m for m in members if m not in ai]
    if bad:
        return f"not AI members of this room: {bad}. AI members: {ai}"
    return None


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    who, chat, cmd, rest = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    room = json.loads((D / f"{chat}.room.json").read_text())
    rows = [json.loads(line) for line in (D / f"{chat}.jsonl").read_text().splitlines() if line.strip()]
    by_id = {r["id"]: r for r in rows}
    ai = [m["name"] for m in room["ai_members"]]
    scored = [i for i, r in enumerate(rows) if not r.get("sender_is_ai")]
    state_path = STATE / who / f"{chat}.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(state_path.read_text()) if state_path.exists() else {"answers": [], "shown": 0}
    done = len(state["answers"])

    def save() -> None:
        state_path.write_text(json.dumps(state, ensure_ascii=False))

    def show_next(done: int) -> None:
        if done >= len(scored):
            print("All messages are labelled. Nothing more to show.")
            return
        upto = scored[done]
        start = min(state["shown"], upto)   # already shown but not answered: repeat the pending message only
        for row in rows[start:upto + 1]:
            print(_line(row, by_id))
        state["shown"] = upto + 1
        save()
        print(f"\n>>> LABEL THIS MESSAGE NOW: {rows[upto]['id']}   ({done + 1} of {len(scored)})")

    if cmd == "room":
        print("People:", ", ".join(room["people"]))
        print("AI members:")
        for m in room["ai_members"]:
            default = " [default member]" if m.get("default") else ""
            print(f"  - {m['name']} (@{m['handle']}){default}: {m.get('description', '')}")
    elif cmd == "status":
        print(f"{done} of {len(scored)} labelled")
    elif cmd == "next":
        show_next(done)
    elif cmd == "answer":
        if done >= len(scored):
            sys.exit("All messages are already labelled.")
        if state["shown"] <= scored[done]:
            sys.exit("Run 'next' first: you have not been shown the message to label.")
        note = ""
        if "--note" in rest:
            i = rest.index("--note")
            note = " ".join(rest[i + 1:])
            rest = rest[:i]
        if len(rest) < 2:
            sys.exit("usage: answer <id> nobody | one_of A[,B] | all_of A,B")
        mid, kind = rest[0], rest[1]
        want = rows[scored[done]]["id"]
        if mid != want:
            sys.exit(f"The message to label now is {want}, not {mid}. Earlier answers cannot be changed.")
        members = [x.strip() for x in ",".join(rest[2:]).split(",") if x.strip()]
        problem = _check_answer(kind, members, ai)
        if problem:
            sys.exit(problem)
        state["answers"].append({"chat": chat, "id": mid, "answer": {"kind": kind, "members": members},
                                 "note": note})
        save()
        print(f"recorded {mid}: {kind} {members}. {len(scored) - done - 1} left.\n")
        show_next(done + 1)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
