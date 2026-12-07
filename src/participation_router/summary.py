"""The big table: one row per router from one or more `room-benchmark run --save` files.

Every outcome is averaged over the router's runs (a router that calls a model runs several times, and its
first run alone would be luck). Rows are grouped — this router, the open-source routers, the fixed
baselines — and sorted by mean right within each group.

Run:  python -m participation_router.summary a.json b.json c.json --labels benchmark/labels/gold.jsonl [--out t.md]
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import statistics
import sys

from participation_router.scoring import OURS_PREFIX, RESULTS, RouterResult, _p, load_labels, load_results

GROUPS = ("ours", "open-source", "baselines")
OSS_PREFIXES = ("Aurelio", "Microsoft Agent Framework", "elizaOS")
DEEPSEEK = "DeepSeek-V4.1-Flash"
OPUS = "Claude Opus 5.5"


def group_of(name: str) -> str:
    if name.startswith(OURS_PREFIX):
        return "ours"
    if name.startswith(OSS_PREFIXES):
        return "open-source"
    return "baselines"


def model_of(r: RouterResult) -> str:
    """The model behind a router, from its name (the names the CLI and the adapters give)."""
    name = r.name
    if name.startswith("Aurelio"):
        return "embeddings"
    if "Claude Opus" in name or "(anthropic" in name:
        return OPUS
    if name.startswith(OURS_PREFIX):
        if not r.uses_model:
            return "none"
        if "(siliconflow" in name:
            return DEEPSEEK
        spec = name.partition("(")[2].rstrip(")")          # e.g. participation-router+judge (openai:gpt-x)
        return spec.partition(":")[2].partition("@")[0] or spec or "?"
    if name.startswith(OSS_PREFIXES):
        return DEEPSEEK                                    # the adapters' default profile is SiliconFlow
    return "none"


@dataclass
class Row:
    group: str
    name: str
    model: str
    shares: dict           # outcome → share of the n × runs decisions
    calls_per_100: float
    p50_ms: float
    p95_ms: float
    runs: int
    stable: float
    uses_model: bool


def row_of(r: RouterResult, labels: dict) -> Row:
    n = len(labels)
    decisions = [x for k, v in r.per_message.items() if k in labels for _, x in v]
    denom = n * r.runs
    shares = {k: (sum(1 for x in decisions if x == k) / denom if denom else 0.0) for k in RESULTS}
    return Row(group=group_of(r.name), name=r.name, model=model_of(r), shares=shares,
               calls_per_100=100 * r.model_calls / denom if denom else 0.0,
               p50_ms=statistics.median(r.times_ms) if r.times_ms else 0.0, p95_ms=_p(r.times_ms, 0.95),
               runs=r.runs, stable=r.stable_share(), uses_model=r.uses_model)


def rows_of(results: list[RouterResult], labels: dict) -> list[Row]:
    """Rows grouped ours → open-source → baselines, sorted by mean right (then name) within a group."""
    rows = [row_of(r, labels) for r in results]
    return sorted(rows, key=lambda x: (GROUPS.index(x.group), -x.shares["right"], x.name))


def _secs(ms: float) -> str:
    return f"{ms / 1000:.1f} s"


def table(results: list[RouterResult], labels: dict, title: str = "Room Benchmark — the big table") -> str:
    n = len(labels)
    lines = [f"# {title}", "",
             f"{len(results)} routers × {n} scored messages. Every outcome is averaged over the router's runs.", "",
             "| # | Group | Router | Model | Right (mean of runs) | Unwanted reply | Missed reply | Wrong responder "
             "| Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 | Runs | Stable |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, row in enumerate(rows_of(results, labels), 1):
        s = row.shares
        cells = [f"**{100 * s['right']:.1f}%**"] + [f"{100 * s[k]:.0f}%" for k in RESULTS[1:]]
        timing = f"{_secs(row.p50_ms)} / {_secs(row.p95_ms)}" if row.uses_model else "–"
        lines.append(f"| {i} | {row.group} | {row.name} | {row.model} | " + " | ".join(cells)
                     + f" | {row.calls_per_100:.0f} | {timing} | {row.runs} | {row.stable:.0%} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", type=Path, help="`room-benchmark run --save` files")
    p.add_argument("--labels", required=True, type=Path, help="the labels the runs were scored with")
    p.add_argument("--title", default="Room Benchmark — the big table")
    p.add_argument("--out", type=Path, help="also write the table to this Markdown file")
    args = p.parse_args(argv)
    if not args.labels.is_file():
        from participation_router.benchmark import labels_held_back
        print(labels_held_back(args.labels) or f"✗ {args.labels} not found (set the labels file with --labels <file>).",
              file=sys.stderr)
        return 2
    labels = load_labels(args.labels)
    results = [r for f in args.files for r in load_results(f)]
    md = table(results, labels, args.title)
    print(md)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
