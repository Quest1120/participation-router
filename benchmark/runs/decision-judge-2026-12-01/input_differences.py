"""Which judged messages would be asked differently by a host that passes less than these chats hold?
No model call. Run from the repository root, with the package installed:

    python benchmark/runs/decision-judge-2026-12-01/input_differences.py \
        > benchmark/runs/decision-judge-2026-12-01/input_differences.json

The development chats carry attached file names, runs in progress and a description for every AI member. A
host may pass none of these. For each such difference this rebuilds the decision-model request of every
labelled message with the library's own functions and lists the messages whose request is not the one the
saved runs sent (including messages that the rules settle in the chats as written and hand to the judge once
the input is missing, and the other way round). It says which requests change, not whether the answers do.
"""

import dataclasses
from datetime import timezone
import json
from pathlib import Path

from participation_router import scoring
from participation_router.decision import build_decision_request
from participation_router.judge import judge_inputs
from participation_router.router import decide, history_before

SETS = {"cap": ("benchmark/capability-library/chats", "benchmark/capability-library/labels/gold.jsonl"),
        "practice": ("chats", "benchmark/practice/labels.jsonl"),
        "solo": ("benchmark/solo-room/chats", "benchmark/solo-room/labels/gold.jsonl"),
        "nq": ("benchmark/names-and-quotes/chats", "benchmark/names-and-quotes/labels/gold.jsonl")}
#: A host that passes only the latest messages: this many.
WINDOW = 20


def cases():
    """(set, chat, id), message, room, every earlier message: one per labelled message from a person."""
    for name, (chats, labels) in SETS.items():
        labelled = scoring.load_labels(Path(labels))
        for chat, room, msgs in scoring.load_chats(Path(chats)):
            earlier = []
            for m in msgs:
                if not m.sender_is_ai and (chat, m.id) in labelled:
                    yield (name, chat, m.id), m, room, list(earlier)
                earlier.append(m)


def request(m, room, earlier):
    """The decision-model request for this message, or None when a rule settles it."""
    history = history_before(m, earlier)
    base = decide(m, room, history)
    if base.decided_by != "needs judge":
        return None
    return build_decision_request(m, room, **judge_inputs(m, room, history, base))


def no_attachments(m, room, earlier):
    return (dataclasses.replace(m, attachments=()), room,
            [dataclasses.replace(x, attachments=()) for x in earlier])


def no_open_runs(m, room, earlier):
    return (dataclasses.replace(m, open_runs=()), room,
            [dataclasses.replace(x, open_runs=()) for x in earlier])


def default_member_without_description(m, room, earlier):
    members = tuple(dataclasses.replace(a, description="") if a.default else a for a in room.ai_members)
    return m, dataclasses.replace(room, ai_members=members), earlier


def last_messages_in_utc(m, room, earlier):
    """A control: only the latest WINDOW messages (plus a quoted one further back), timestamps given a UTC zone."""
    def utc(x):
        return dataclasses.replace(x, ts=x.ts.replace(tzinfo=timezone.utc)) if x.ts.tzinfo is None else x
    window = earlier[-WINDOW:]
    if m.quote_of and all(x.id != m.quote_of for x in window):
        window = [x for x in earlier if x.id == m.quote_of] + window
    return utc(m), room, [utc(x) for x in window]


DIFFERENCES = {
    "no_attachments": no_attachments,
    "no_open_runs": no_open_runs,
    "default_member_without_description": default_member_without_description,
    "control_last_20_messages_utc": last_messages_in_utc,
}


def main() -> dict:
    all_cases = list(cases())
    as_written = {key: request(m, room, earlier) for key, m, room, earlier in all_cases}
    report = {"about": ("Labelled messages whose decision-model request changes when a host passes less than "
                        "the development chats hold. Made by input_differences.py in this folder, with no model "
                        "call. 'request_changed': the judge is asked in both cases, with a different request; "
                        "'newly_judged': a rule settles it in the chats as written, the judge is asked without "
                        "the input; 'no_longer_judged': the reverse."),
              "messages": len(all_cases),
              "judged_as_written": sum(r is not None for r in as_written.values()),
              "differences": {}}
    for name, change in DIFFERENCES.items():
        kinds = {"request_changed": [], "newly_judged": [], "no_longer_judged": []}
        for key, m, room, earlier in all_cases:
            before, after = as_written[key], request(*change(m, room, earlier))
            if after == before:
                continue
            kind = ("newly_judged" if before is None else "no_longer_judged" if after is None
                    else "request_changed")
            kinds[kind].append("/".join(key))
        every = sorted(k for ks in kinds.values() for k in ks)
        by_set = {s: sum(k.startswith(s + "/") for k in every) for s in SETS}
        report["differences"][name] = {"count": len(every), "by_set": by_set,
                                       **{k: {"count": len(v), "messages": v} for k, v in kinds.items()}}
    return report


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
