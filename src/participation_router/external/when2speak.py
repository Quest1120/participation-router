"""When2Speak (Duke Trust Lab, CC BY 4.0) as a side check of the Room Benchmark: should the one AI speak?

The dataset (huggingface.co/datasets/duke-trust-lab/When2Speak, finetune_test_token.jsonl) holds 21,687
decision points. Each row is a window of up to 8 earlier turns, every one a line "Speaker_k: text" or
"Assistant: text", and a label: "<" (the agent should speak now) or ">" (stay silent). The conversations
and the labels were both written by a model (GPT-4-Turbo scripted each conversation, agent turns included);
no person checked the labels. People address the agent as "[AGENT]".

Mapping into our replay format (one chat per row):
  room      people = the Speaker_k names in order of first appearance; ONE AI member named "AGENT", handle
            "agent", a neutral one-line description, default
  messages  every turn in order; "Assistant:" turns are the AI member's own earlier messages; text unchanged;
            ts = a fixed start + one minute per turn (the data has no times)
  labels    only the last message is scored: "<" -> one_of [AGENT]; ">" -> nobody.
            situation = "named" when the last message contains [AGENT], "named_earlier" when only an earlier
            turn does, else "not_named"

Rows are skipped when the last turn is the agent's own (we score person messages only), when a turn does
not start with "Speaker_k:" or "Assistant:", or when a turn has no text (94 of 21,687 rows in all).
Sample: the kept rows at positions floor(i * total / n).

Read the result with three things in mind. The label records whether the scripted agent spoke next, not a
person's view of whether it should. The window starts mid-conversation, so the router often sees a room
where no AI has spoken yet. And the one-minute spacing is ours, so "a follow-up within two minutes" is too.

    python -m participation_router.external.when2speak convert <finetune_test_token.jsonl> <out_dir> [--n 500]
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path
import re

AI_NAME = "AGENT"
AI_HANDLE = "agent"
AI_DESCRIPTION = "the group chat's AI assistant"
START = datetime(2026, 6, 10, 12, 0, 0)
STEP = timedelta(minutes=1)
_TURN = re.compile(r"^(Speaker_\d+|Assistant): ?(.*)$", re.S)


def parse_row(row: dict) -> tuple[list[tuple[str, str]], str] | None:
    """One dataset row -> ([(speaker, text), ...], label), or None when the row is skipped."""
    msgs = row.get("messages") or []
    if len(msgs) < 2 or msgs[-1].get("role") != "assistant" or msgs[-1].get("content") not in ("<", ">"):
        return None
    turns = []
    for m in msgs[:-1]:
        hit = _TURN.match(str(m.get("content", "")))
        if not hit or not hit.group(2).strip():
            return None
        turns.append((hit.group(1), hit.group(2)))
    if turns[-1][0] == "Assistant":
        return None
    return turns, msgs[-1]["content"]


def convert(index: int, turns: list[tuple[str, str]], label: str) -> tuple[str, dict, list[dict], dict]:
    chat = f"w2s_{index:05d}"
    people = list(dict.fromkeys(s for s, _ in turns if s != "Assistant"))
    room = {"people": people,
            "ai_members": [{"name": AI_NAME, "handle": AI_HANDLE, "description": AI_DESCRIPTION, "default": True}]}
    rows = []
    for k, (speaker, text) in enumerate(turns):
        row = {"id": f"t{k + 1}", "ts": (START + k * STEP).isoformat(),
               "sender": AI_NAME if speaker == "Assistant" else speaker, "text": text}
        if speaker == "Assistant":
            row["sender_is_ai"] = True
        rows.append(row)
    if "[AGENT]" in turns[-1][1]:
        situation = "named"
    elif any("[AGENT]" in t for _, t in turns[:-1]):
        situation = "named_earlier"
    else:
        situation = "not_named"
    answer = {"kind": "one_of", "members": [AI_NAME]} if label == "<" else {"kind": "nobody", "members": []}
    lab = {"chat": chat, "id": rows[-1]["id"], "situation": situation, "answer": answer,
           "note": f"When2Speak finetune_test_token.jsonl row {index}: {'SPEAK' if label == '<' else 'SILENT'}"}
    return chat, room, rows, lab


def write_converted(path: Path, out: Path, n: int = 500) -> dict:
    kept, skipped = [], 0
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        parsed = parse_row(json.loads(line))
        if parsed is None:
            skipped += 1
        else:
            kept.append((i, *parsed))
    picked = kept if n >= len(kept) else [kept[i * len(kept) // n] for i in range(n)]
    chats = out / "chats"
    chats.mkdir(parents=True, exist_ok=True)
    labels = []
    for index, turns, label in picked:
        chat, room, rows, lab = convert(index, turns, label)
        (chats / f"{chat}.room.json").write_text(json.dumps(room, ensure_ascii=False, indent=1), encoding="utf-8")
        (chats / f"{chat}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                             encoding="utf-8")
        labels.append(lab)
    (out / "labels.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in labels),
                                      encoding="utf-8")
    return {"rows": len(kept) + skipped, "skipped": skipped, "sampled": len(picked),
            "speak": sum(x["answer"]["kind"] != "nobody" for x in labels)}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="participation_router.external.when2speak")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("convert")
    c.add_argument("source", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("--n", type=int, default=500)
    a = p.parse_args(argv)
    print(json.dumps(write_converted(a.source, a.out, a.n)))


if __name__ == "__main__":
    main()
