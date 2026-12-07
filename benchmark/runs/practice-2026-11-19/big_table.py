"""The big table: every router on the practice chats, each outcome averaged over its runs."""
import json
import statistics
import sys

T = __import__("os").path.dirname(__import__("os").path.abspath(__file__)) + "/"
OUT = ("right", "unwanted", "missed", "wrong", "pile_on", "error")
rows = [r for f in ("runA.json", "runB.json", "runC.json") for r in json.load(open(T + f))]


def kind(name):
    if name.startswith("participation-router"):
        return "ours"
    if name in ("mention + follow-up", "mention only", "always default", "round robin"):
        return "baseline"
    return "oss"


def model(name):
    if "anthropic" in name or "Opus" in name:
        return "Claude Opus 5.5"
    if "siliconflow" in name or name.startswith(("Microsoft", "elizaOS")):
        return "DeepSeek-V4.1-Flash"
    if name.startswith("Aurelio"):
        return "Qwen3-Embedding-0.6B (no LLM)"
    return "none (rules)"


def clean(name):
    for s in (" · Claude Opus 5.5", " (siliconflow)", " (anthropic)"):
        name = name.replace(s, "")
    return name.replace("participation-router+judge", "participation-router + judge")


lines = ["| # | Router | Model | Right (mean of runs) | Unwanted reply | Missed reply | Wrong responder | Pile-on "
         "| Error | Model calls / 100 msgs | Decision p50 / p95 | Runs | Stable |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
order = {"ours": 0, "oss": 1, "baseline": 2}
data = []
for r in rows:
    n, runs = len(r["per_message"]), r["runs"]
    share = {o: sum(1 for v in r["per_message"].values() for _, x in v if x == o) / (n * runs) for o in OUT}
    stable = sum(1 for v in r["per_message"].values() if len({tuple(sorted(m)) for m, _ in v}) == 1) / n
    t = sorted(r["times_ms"])
    p50, p95 = statistics.median(t), t[min(len(t) - 1, round(0.95 * (len(t) - 1)))]
    data.append((order[kind(r["name"])], -share["right"], r["name"], share, stable, p50, p95, runs,
                 100 * r["model_calls"] / (n * runs)))
data.sort()
for i, (_, _, name, s, stable, p50, p95, runs, calls) in enumerate(data, 1):
    lat = "–" if p95 < 1 else f"{p50 / 1000:.1f} s / {p95 / 1000:.1f} s"
    lines.append(f"| {i} | {clean(name)} | {model(name)} | **{100 * s['right']:.1f}%** | "
                 + " | ".join(f"{100 * s[o]:.0f}%" for o in OUT[1:])
                 + f" | {calls:.0f} | {lat} | {runs} | {100 * stable:.0f}% |")
print("\n".join(lines))
sys.stderr.write(f"{len(data)} routers\n")
