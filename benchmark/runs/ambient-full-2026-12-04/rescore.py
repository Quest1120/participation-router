"""The Social AI Ambient Bench metrics of the full run, recomputed from the saved files next to this script.
No model calls and no dataset needed. Run from the repository root, with the package installed:

    python benchmark/runs/ambient-full-2026-12-04/rescore.py > benchmark/runs/ambient-full-2026-12-04/rescore.json

The dataset's RESPOND / SILENT label of a turn is read off the "always default" baseline, which replies to every
turn: where that is "right" the label is RESPOND, where it is "unwanted" the label is SILENT.

"all" is every scenario. "not_in_samples" leaves out the 200 scenarios of the two samples in
benchmark/external/ambient/, which were used while the rules were developed.
"""

from collections import Counter
import json
from pathlib import Path

from participation_router import scoring
from participation_router.external.ambient import own_metrics

HERE = Path(__file__).parent
SAMPLES = Path("benchmark/external/ambient")


def metrics(per_message: dict, labels: dict) -> dict:
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in own_metrics(per_message, labels).items()}


def main() -> dict:
    [router] = scoring.load_results(HERE / "router.json")
    baselines = {r.name: r for r in scoring.load_results(HERE / "baselines.json")}
    kinds = {"right": "one_of", "unwanted": "nobody"}
    labels = {key: {"answer": {"kind": kinds[runs[0][1]]}}
              for key, runs in baselines["always default"].per_message.items()}
    assert labels.keys() == router.per_message.keys()
    sampled = {p.name.removesuffix(".room.json") for p in SAMPLES.glob("*/chats/*.room.json")}
    assert len(sampled) == 200
    routers = {"participation-router + decision model": router.per_message,
               "mention only": baselines["mention only"].per_message,
               "never reply": {key: [([], "")] for key in labels},
               "always reply": baselines["always default"].per_message}
    subsets = {"all": labels, "not_in_samples": {k: v for k, v in labels.items() if k[0] not in sampled}}
    report = {name: {r: metrics(per_message, subset) for r, per_message in routers.items()}
              for name, subset in subsets.items()}

    needs_reply = {chat for (chat, _), label in labels.items() if label["answer"]["kind"] != "nobody"}
    for name, wanted in (("scenarios_with_a_respond_turn", True), ("scenarios_all_silent", False)):
        part = {k: v for k, v in labels.items() if (k[0] in needs_reply) == wanted}
        m = own_metrics(router.per_message, part)
        report[name] = {"scenarios": m["scenarios"], "passed": m["scenarios_passed"]}
    times = sorted(router.times_ms)
    report["run"] = {"turns": len(labels), "judged": len(router.judge),
                     "settled_by_rules": len(labels) - len(router.judge),
                     "failed_calls": dict(Counter(r[0]["fallback"] for r in router.judge.values() if r[0]["fallback"])),
                     "decision_ms_median": round(times[len(times) // 2]),
                     "decision_ms_p95": round(times[int(0.95 * len(times))])}
    return report


if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
