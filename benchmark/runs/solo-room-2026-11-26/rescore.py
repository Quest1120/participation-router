"""Score the saved one-person-chat runs against both answer files, with no model call.

The saved runs were scored against `gold.jsonl` only. This takes the choices they saved and scores
them again with `participation_router.scoring.score` against `gold.jsonl` and against
`gold-sequential.jsonl`; a saved error stays an error. Run from the repository root:

    PYTHONPATH=src python benchmark/runs/solo-room-2026-11-26/rescore.py \
        > benchmark/runs/solo-room-2026-11-26/rescore.json
"""

from collections import Counter
import json
from pathlib import Path

from participation_router.scoring import RESULTS, load_labels, score

HERE = Path(__file__).parent
LABELS = {name: load_labels(Path("benchmark/solo-room/labels") / f"{name}.jsonl")
          for name in ("gold", "gold-sequential")}
RUNS = ("solo-before-deepseek", "solo-after-deepseek", "solo-before-opus", "solo-after-opus")


def main() -> None:
    report = {"about": ("The judge row of each saved one-person-chat run, its saved choices scored against both "
                        "answer files. Made with rescore.py in this folder. A saved error stays an error and is "
                        "never right. 'differ' lists the messages whose results differ between the two files."),
              "runs": {}}
    for run in RUNS:
        rows = json.loads((HERE / f"{run}.json").read_text(encoding="utf-8"))
        judge = next(r for r in rows if r["name"].startswith("participation-router+judge"))
        out = {"router": judge["name"], "runs": judge["runs"]}
        results = {}
        for name, labels in LABELS.items():
            per = {}
            for key, saved in judge["per_message"].items():
                chat, mid = key.split("\t")
                per[f"{chat}/{mid}"] = [res if res == "error" else score(labels[(chat, mid)]["answer"], members)
                                        for members, res in saved]
                if name == "gold":
                    assert per[f"{chat}/{mid}"] == [res for _, res in saved], key
            counts = Counter(r for v in per.values() for r in v)
            n = sum(counts.values())
            out[name] = {"decisions": n, **{r: counts[r] for r in RESULTS},
                         "right_pct": round(100 * counts["right"] / n, 1)}
            results[name] = per
        out["differ"] = {k: {"gold": results["gold"][k], "gold-sequential": results["gold-sequential"][k],
                             "chosen": [m for m, _ in judge["per_message"][k.replace("/", "\t")]]}
                         for k in results["gold"] if results["gold"][k] != results["gold-sequential"][k]}
        report["runs"][run] = out
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
