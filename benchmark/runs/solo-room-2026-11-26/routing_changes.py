"""Which person messages the one-person-room change touches, with no model call.

For every person message of the test sets below, each code version gives either a rule decision
(responders, mode, rule) or, when the rules hand over to the judge, the exact judge prompt. The
judge is replaced by a stub that records the prompt, so nothing is sent anywhere. The two versions
are then compared message by message.

It was run from the repository root, with each version's `src` extracted somewhere. The two versions are from
before the first public commit, so this cannot be repeated from the public repository (see "Code versions" in
benchmark/runs/README.md); the saved output is routing-changes.json in this folder.

    mkdir -p ../before ../after
    git archive eca212a src | tar -x -C ../before
    git archive b21e7b7 src | tar -x -C ../after
    python benchmark/runs/solo-room-2026-11-26/routing_changes.py ../before/src ../after/src \
        > benchmark/runs/solo-room-2026-11-26/routing-changes.json
"""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

SETS = {
    "practice": "chats",
    "capability-library": "benchmark/capability-library/chats",
    "ambient-dev": "benchmark/external/ambient/dev/chats",
    "ambient-holdout": "benchmark/external/ambient/holdout/chats",
    "when2speak": "benchmark/external/when2speak/chats",
    "clinc150": "benchmark/external/clinc150/chats",
}
LABELS = {
    "practice": "benchmark/practice/labels.jsonl",
    "capability-library": "benchmark/capability-library/labels/gold.jsonl",
    "ambient-dev": "benchmark/external/ambient/dev/labels.jsonl",
    "ambient-holdout": "benchmark/external/ambient/holdout/labels.jsonl",
    "when2speak": "benchmark/external/when2speak/labels.jsonl",
    "clinc150": "benchmark/external/clinc150/labels.jsonl",
}


async def dump() -> dict:
    from participation_router.judge import decide_resolved
    from participation_router.router import decide
    from participation_router.scoring import load_chats

    out = {}
    for name, folder in SETS.items():
        assert "scored" not in Path(folder).parts
        rows = {}
        for chat, room, msgs in load_chats(Path(folder)):
            history = []
            for msg in msgs:
                if not msg.sender_is_ai:
                    seen = []

                    async def side_call(prompt, seen=seen, **_):
                        seen.append(prompt)
                        return '{"who": "nobody", "confidence": 1, "reason": "stub"}', None

                    base = decide(msg, room, history)
                    rec = {"decision": [base.decided_by, list(base.responders), base.mode],
                           "one_person_room": len(room.people) == 1}
                    if base.decided_by == "needs judge":
                        await decide_resolved(msg, room, history, side_call=side_call)
                        rec["prompt"] = hashlib.sha256(seen[0].encode()).hexdigest()
                    rows[f"{chat}/{msg.id}"] = rec
                history.append(msg)
        out[name] = rows
    return out


def scored(name: str) -> set:
    if name not in LABELS:
        return set()
    rows = [json.loads(line) for line in Path(LABELS[name]).read_text(encoding="utf-8").splitlines() if line.strip()]
    return {f"{x['chat']}/{x['id']}" for x in rows if x["answer"]["kind"] != "open"}


def main() -> None:
    if sys.argv[1:] == ["--dump"]:
        print(json.dumps(asyncio.run(dump())))
        return
    before, after = (
        json.loads(subprocess.run([sys.executable, __file__, "--dump"], check=True, capture_output=True, text=True,
                                  env={**os.environ, "PYTHONPATH": src, "PYTHONDONTWRITEBYTECODE": "1"}).stdout)
        for src in sys.argv[1:3])
    report = {
        "about": ("Person messages whose rule decision or judge prompt differs between the code before the "
                  "one-person-room change (eca212a) and after it (b21e7b7). Made with routing_changes.py in this "
                  "folder: no model call, the judge replaced by a stub that records the prompt. A message counts "
                  "as changed when its rule decision (rule, responders, mode) differs, or when it reaches the "
                  "judge and the prompt text differs. 'scored' = has a label other than kind 'open' in the set's "
                  "label file."),
        "before": "eca212a",
        "after": "b21e7b7",
        "sets": {},
    }
    for name in SETS:
        a, b = before[name], after[name]
        assert a.keys() == b.keys()
        decision = [k for k in a if a[k]["decision"] != b[k]["decision"]]
        prompt = [k for k in a if a[k].get("prompt") != b[k].get("prompt")]
        changed = sorted(set(decision) | set(prompt))
        report["sets"][name] = {
            "folder": SETS[name],
            "person_messages": len(a),
            "reach_judge": sum(1 for v in a.values() if "prompt" in v),
            "decision_changed": len(decision),
            "prompt_changed": len(prompt),
            "changed": len(changed),
            "changed_in_one_person_rooms": sum(1 for k in changed if a[k]["one_person_room"]),
            "changed_and_scored": len(set(changed) & scored(name)),
            "changed_chats": len({k.split("/")[0] for k in changed}),
            "changed_ids": changed,
        }
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
