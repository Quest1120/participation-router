"""Overall right share on the four development sets from the saved runs, with and without the "also" members.
No model calls: reads the files `room-benchmark run --save` wrote next to this script. Run from the repository
root, with the package installed:

    python benchmark/runs/decision-judge-2026-12-01/rescore.py > benchmark/runs/decision-judge-2026-12-01/rescore.json

A run that timed out on a message is an error, not an answer. Each message is scored on the first run that
answered it (all runs send the same request); a message no run answered counts as not right. Stability is
measured across the runs that answered.
"""

import json
from pathlib import Path
import sys

from participation_router import scoring

HERE = Path(__file__).parent
SETS = {"cap": "benchmark/capability-library/labels/gold.jsonl", "practice": "benchmark/practice/labels.jsonl",
        "solo": "benchmark/solo-room/labels/gold.jsonl", "nq": "benchmark/names-and-quotes/labels/gold.jsonl"}
#: The "also" rule at other thresholds, recomputed from the saved yes probabilities. 0.975 is the library's
#: threshold; 1.01 can never be reached, so it is the choice question alone.
THRESHOLDS = (0.9, 0.95, 0.975, 0.99, 1.01)
NOT_A_MEMBER = ("a person", "nobody")


def count(folder: Path, sets: dict) -> dict:
    out = {"messages": 0, "judged": 0, "answered_judged": 0, "unanswered": 0, "calls": 0, "errors_first_run": 0,
           "errors_all_runs": 0, "error_reasons": {}, "stable_answered": 0, "right_with_also": 0,
           "right_choice_only": 0, "right_at": {str(t): 0 for t in THRESHOLDS}}
    for name, labels_path in sets.items():
        labels = scoring.load_labels(Path(labels_path))
        [res] = scoring.load_results(folder / f"{name}.json")
        for key, label in labels.items():
            runs = res.per_message[key]                        # [(members, result)] per run
            readings = res.judge.get(key) or []                # one reading per run when the judge was asked
            out["messages"] += 1
            if not readings:                                   # decided by a rule: the same in every run
                right = runs[0][1] == "right"
                out["right_with_also"] += right
                out["right_choice_only"] += right
                for t in out["right_at"]:
                    out["right_at"][t] += right
                out["stable_answered"] += len({tuple(sorted(m)) for m, _ in runs}) == 1
                continue
            assert len(readings) == len(runs), key
            out["judged"] += 1
            out["calls"] += len(runs)
            errors = [i for i, (_, result) in enumerate(runs) if result == "error"]
            for i in errors:
                reason = readings[i]["fallback"]
                out["error_reasons"][reason] = out["error_reasons"].get(reason, 0) + 1
            out["errors_all_runs"] += len(errors)
            out["errors_first_run"] += 0 in errors
            answered = [i for i in range(len(runs)) if i not in errors]
            if not answered:
                out["unanswered"] += 1
                continue
            out["answered_judged"] += 1
            out["stable_answered"] += len({tuple(sorted(runs[i][0])) for i in answered}) == 1
            members, result = runs[answered[0]]
            reading = readings[answered[0]]
            out["right_with_also"] += result == "right"
            pick = [m for m in members if m not in reading["also"]]
            out["right_choice_only"] += scoring.score(label["answer"], pick) == "right"
            member_picked = reading["who"] not in NOT_A_MEMBER
            for t in THRESHOLDS:
                extra = [m for m, p in (reading["yes"] or {}).items()
                         if member_picked and m not in pick and p >= t]
                out["right_at"][str(t)] += scoring.score(label["answer"], pick + extra) == "right"
    n = out["messages"]
    assert out["right_at"]["0.975"] == out["right_with_also"]       # self-checks: the saved also rule ...
    assert out["right_at"]["1.01"] == out["right_choice_only"]      # ... and the choice alone
    out["share_with_also"] = round(100 * out["right_with_also"] / n, 1)
    out["share_choice_only"] = round(100 * out["right_choice_only"] / n, 1)
    out["stable_share_answered"] = round(100 * out["stable_answered"] / (n - out["unanswered"]), 1)
    return out


def main(folder: Path) -> dict:
    report = {"about": ("The decision-model judge on the four development sets, recomputed from the saved runs in "
                        "this folder by rescore.py, with no model call. right_choice_only uses the choice question "
                        "alone; right_with_also adds the members whose yes probability reached 0.975; right_at "
                        "gives the same count at other thresholds (1.01 = never)."),
              "all": count(folder, SETS)}
    report["by_set"] = {name: count(folder, {name: path}) for name, path in SETS.items()}
    return report


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE), indent=1))
