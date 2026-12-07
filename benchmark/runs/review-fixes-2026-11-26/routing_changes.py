"""What a code change does to routing, without a model: writes routing-changes.json.

For every person message of the given chat folders it records what the router code on PYTHONPATH does:
the rule decision when a rule settles the message, or the exact judge prompt when one does not (the
judge's model call is replaced by a stub that records the prompt and fails). Two such dumps, from two
commits, are then compared message by message.

    # once per commit, with that commit's src on PYTHONPATH (git archive <commit> src | tar -x -C <dir>)
    PYTHONPATH=<dir>/src python routing_changes.py dump <commit>.json practice=chats \\
        capability-library=benchmark/capability-library/chats ...
    # then, with any version
    python routing_changes.py compare routing-changes.json \\
        --labels when2speak=benchmark/external/when2speak/labels.jsonl \\
        b21e7b7.json d0d2733.json earlier/9d65b98.json earlier/b21e7b7.json

The commits named here are from before the first public commit, so the dumps cannot be made again from the
public repository (see "Code versions" in benchmark/runs/README.md); the saved output is routing-changes.json
in this folder.

The second pair covers the one-person-room change: on the practice, capability-library and When2Speak sets, whose
"before" runs were made without it, and on the one-person chats for reference.

The scored chats are never passed: the dump refuses a folder under benchmark/scored.
"""

import asyncio
import json
from pathlib import Path
import sys

ATTACHMENTS = "The new message comes with attached files"
QUOTE = "The new message quotes an earlier message"
ONE_PERSON = "Only one person is in this chat"
NAME_LINE = "The new message contains the name of someone in this chat"


async def dump(out: Path, sets: list[str]) -> None:
    from participation_router.judge import decide_resolved
    from participation_router.router import decide
    from participation_router.scoring import load_chats

    result = {}
    for arg in sets:
        name, folder = arg.split("=", 1)
        if "benchmark/scored" in Path(folder).resolve().as_posix():
            raise SystemExit(f"refusing {folder}: the scored chats are not run")
        rows = {}
        for chat, room, msgs in load_chats(Path(folder)):
            history = []
            for msg in msgs:
                if not msg.sender_is_ai:
                    key = f"{chat} {msg.id}"
                    base = decide(msg, room, history)
                    if base.decided_by != "needs judge":
                        rows[key] = {"by": base.decided_by, "responders": list(base.responders)}
                    else:
                        prompts = []

                        async def stub(prompt, prompts=prompts, **_):
                            prompts.append(prompt)
                            return "", "stub"

                        await decide_resolved(msg, room, history, side_call=stub)
                        rows[key] = {"by": "needs judge", "reason": base.reason, "prompt": prompts[0]}
                history.append(msg)
        result[name] = {"folder": folder, "rows": rows}
    out.write_text(json.dumps(result, ensure_ascii=False))


def _kind(x: dict, y: dict) -> str:
    tags = []
    if ATTACHMENTS in y["prompt"] and ATTACHMENTS not in x["prompt"]:
        tags.append("attachments")
    if QUOTE in y["prompt"] and QUOTE not in x["prompt"]:
        tags.append("quote")
    if "rule 6" in x["reason"] and "rule 6" not in y["reason"]:
        tags.append("follow-up from another sender")
    if ONE_PERSON in y["prompt"] and ONE_PERSON not in x["prompt"]:
        tags.append("one person in the room")
    if (NAME_LINE in x["prompt"]) != (NAME_LINE in y["prompt"]):
        tags.append("line naming a person in the message " + ("added" if NAME_LINE in y["prompt"] else "dropped"))
    return " + ".join(tags) or "other"


def compare_pair(before: dict, after: dict, labels: dict) -> dict:
    out = {}
    for name, a in before.items():
        A, B = a["rows"], after[name]["rows"]
        assert A.keys() == B.keys(), name
        rule_changed, prompt_changed = [], {}
        for k in A:
            x, y = A[k], B[k]
            xj, yj = x["by"] == "needs judge", y["by"] == "needs judge"
            if xj != yj or (not xj and (x["responders"], x["by"]) != (y["responders"], y["by"])):
                rule_changed.append(k)
            elif xj and x["prompt"] != y["prompt"]:
                prompt_changed.setdefault(_kind(x, y), []).append(k)
        row = {"folder": a["folder"], "person_messages": len(A),
               "sent_to_judge": [sum(v["by"] == "needs judge" for v in A.values()),
                                 sum(v["by"] == "needs judge" for v in B.values())],
               "rule_outcome_changed": rule_changed,
               "judge_prompt_changed": {"count": sum(map(len, prompt_changed.values())), **prompt_changed}}
        if name in labels:
            labelled = labels[name]
            row["labelled_messages"] = len(labelled)
            row["labelled_judge_prompt_changed"] = {kind: [k for k in ids if k in labelled]
                                                  for kind, ids in prompt_changed.items()}
        out[name] = row
    return out


def compare(out: Path, args: list[str]) -> None:
    labels = {}
    while args and args[0] == "--labels":
        name, path = args[1].split("=", 1)
        labels[name] = {f"{x['chat']} {x['id']}" for x in map(json.loads, Path(path).read_text().splitlines())
                        if x["answer"]["kind"] != "open"}
        args = args[2:]
    comparisons = []
    for before_path, after_path in zip(args[::2], args[1::2], strict=True):
        before, after = json.loads(Path(before_path).read_text()), json.loads(Path(after_path).read_text())
        comparisons.append({"code_before": Path(before_path).stem, "code_after": Path(after_path).stem,
                            "sets": compare_pair(before, after, labels)})
    out.write_text(json.dumps({"made_by": "routing_changes.py, no model calls", "comparisons": comparisons},
                              ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    mode, target, *rest = sys.argv[1:]
    if mode == "dump":
        asyncio.run(dump(Path(target), rest))
    else:
        compare(Path(target), rest)
