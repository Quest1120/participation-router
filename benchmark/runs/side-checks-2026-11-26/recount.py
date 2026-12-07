"""Recount figures in side-checks-2026-11-26.md from the saved runs in this folder. No model is called.

Reads only the run files next to this script and the two label files under benchmark/external/. It does not
open any chat. Run from the repository root:

    python benchmark/runs/side-checks-2026-11-26/recount.py > benchmark/runs/side-checks-2026-11-26/recount.md

Errors are their own outcome and are never counted as right. On When2Speak, where the answer is binary, an error
is scored as the wrong answer for its row: on a "silent" row it counts as replying, on a "speak" row as staying
silent. That is the most an error can cost, so the figures are a floor.
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXTERNAL = HERE.parents[1] / "external"


def labels(name: str) -> dict[str, dict]:
    rows = (json.loads(line) for line in (EXTERNAL / name / "labels.jsonl").read_text().splitlines() if line.strip())
    return {f"{r['chat']}\t{r['id']}": r for r in rows}


def router(file: str, name_start: str) -> dict[str, str]:
    """Saved outcome of each message for the first router whose name starts with name_start (one run each)."""
    for r in json.loads((HERE / file).read_text()):
        if r["name"].startswith(name_start):
            assert r["runs"] == 1, (file, r["name"], r["runs"])
            return {k: v[0][1] for k, v in r["per_message"].items()}
    raise KeyError((file, name_start))


def router_members(file: str, name_start: str) -> dict[str, list[str]]:
    for r in json.loads((HERE / file).read_text()):
        if r["name"].startswith(name_start):
            return {k: v[0][0] for k, v in r["per_message"].items()}
    raise KeyError((file, name_start))


def f1(tp: int, fp: int, fn: int) -> float:
    return 2 * tp / (2 * tp + fp + fn) if tp else 0.0


def when2speak() -> None:
    lab = labels("when2speak")
    speak = {k for k, r in lab.items() if r["answer"]["kind"] != "nobody"}
    print("## When2Speak (500 decision points)\n")
    print(f"Labels: {len(speak)} speak, {len(lab) - len(speak)} silent.\n")
    print("| Router | Right | Errors (on silent / speak rows) | Macro F1 | FIR | MIR |")
    print("|---|---|---|---|---|---|")
    for title, file, start in [
        ("Router + DeepSeek-V4.1-Flash judge", "when2speak-deepseek.json", "participation-router+judge"),
        ("Router + Claude Opus 5.5 judge", "when2speak-opus.json", "participation-router+judge"),
        ("elizaOS shouldRespond", "when2speak-elizaos.json", "elizaOS"),
        ("Rules only", "when2speak-deepseek.json", "participation-router (rules only)"),
    ]:
        out = router(file, start)
        assert set(out) == set(lab)
        c = Counter((k in speak, o) for k, o in out.items())
        assert not set(o for _, o in c) - {"right", "unwanted", "missed", "error"}, c
        err_silent, err_speak = c[(False, "error")], c[(True, "error")]
        tp = c[(True, "right")]  # spoke on a speak row
        tn = c[(False, "right")]  # stayed silent on a silent row
        fp = c[(False, "unwanted")] + err_silent  # replied, or errored, on a silent row
        fn = c[(True, "missed")] + err_speak  # stayed silent, or errored, on a speak row
        n_silent, n_speak = tn + fp, tp + fn
        macro = (f1(tp, fp, fn) + f1(tn, fn, fp)) / 2
        right = tp + tn
        print(f"| {title} | {right / len(lab):.1%} ({right}) | {err_silent + err_speak} ({err_silent} / {err_speak}) "
              f"| {macro:.3f} | {fp / n_silent:.1%} ({fp}/{n_silent}) | {fn / n_speak:.1%} ({fn}/{n_speak}) |")
    print()


def clinc150() -> None:
    lab = labels("clinc150")

    def part(k: str) -> str:
        s = lab[k]["situation"]
        return "chat" if s in ("small_talk", "meta") else ("oos" if s == "oos" else "task")

    parts = {p: {k for k in lab if part(k) == p} for p in ("task", "chat", "oos")}
    print("## CLINC150 (500 requests)\n")
    print("Parts: task = eight task domains (320); chat = small talk + about the assistant (80); oos = out of scope "
          "(100).\n")
    print("### Outcomes by part\n")
    print("| Router | Part | right | wrong | missed | pile_on | error |")
    print("|---|---|---|---|---|---|---|")
    runs = [
        ("Router + DeepSeek judge", "clinc150-deepseek.json", "participation-router+judge"),
        ("Router + Opus judge", "clinc150-opus.json", "participation-router+judge"),
        ("Microsoft Agent Framework, as shipped", "clinc150-maf.json", "Microsoft Agent Framework group chat (as"),
        ("Microsoft Agent Framework + nobody seat", "clinc150-maf.json", "Microsoft Agent Framework group chat +"),
        ("Aurelio Semantic Router, as shipped", "clinc150-aurelio.json", "Aurelio Semantic Router (as"),
        ("Aurelio Semantic Router + nobody seat", "clinc150-aurelio.json", "Aurelio Semantic Router +"),
        ("elizaOS shouldRespond", "clinc150-elizaos.json", "elizaOS"),
    ]
    for title, file, start in runs:
        out = router(file, start)
        for p, keys in parts.items():
            c = Counter(out[k] for k in keys)
            print(f"| {title} | {p} | {c['right']} | {c['wrong']} | {c['missed']} | {c['pile_on']} | {c['error']} |")
    print()

    ds = router("clinc150-deepseek.json", "participation-router+judge")
    op = router("clinc150-opus.json", "participation-router+judge")
    dm = {k for k, o in ds.items() if o == "missed"}
    om = {k for k, o in op.items() if o == "missed"}
    print("### Requests left with no reply (outcome `missed`; errors not included)\n")
    print("| Part | DeepSeek | Opus | Both | At least one |")
    print("|---|---|---|---|---|")
    for p, keys in [*parts.items(), ("all", set(lab))]:
        print(f"| {p} | {len(dm & keys)} | {len(om & keys)} | {len(dm & om & keys)} | {len((dm | om) & keys)} |")
    print()

    print("### elizaOS on the 320 task requests\n")
    el = router("clinc150-elizaos.json", "elizaOS")
    em = router_members("clinc150-elizaos.json", "elizaOS")
    c = Counter((len(em[k]) > 1, el[k]) for k in parts["task"])
    many = sum(n for (multi, _), n in c.items() if multi)
    print(f"More than one member answered on {many}: "
          + ", ".join(f"{n} scored {o}" for (multi, o), n in sorted(c.items()) if multi) + ".\n")

    print("### Estimated fallback: a request left with no reply goes to the default member\n")
    print("Re-scores the saved decisions; nothing is re-run. Errors stay errors.\n")
    print("| Judge | task | chat | oos | All |")
    print("|---|---|---|---|---|")
    for title, out in [("DeepSeek", ds), ("Opus", op)]:
        for variant in ("as run", "with the fallback"):
            row, total = [], 0
            for _, keys in parts.items():
                n = 0
                for k in keys:
                    o = out[k]
                    if o == "missed" and variant != "as run":
                        o = "right" if "Assistant" in lab[k]["answer"]["members"] else "wrong"
                    n += o == "right"
                row.append(f"{n} / {len(keys)}")
                total += n
            print(f"| {title}, {variant} | {' | '.join(row)} | {total / len(lab):.1%} ({total}) |")
    print()


if __name__ == "__main__":
    print("# Recount of the side checks from the saved runs\n")
    print("Written by `recount.py` in this folder. No model was called.\n")
    when2speak()
    clinc150()
