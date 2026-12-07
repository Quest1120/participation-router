"""Room Benchmark scoring: run routers over labelled chats and count the five results.

Every scored message ends in exactly one result:
  right     the replying members match the right answer
  unwanted  the right answer is nobody, and an AI member replies
  missed    an AI member should reply, and none does
  wrong     AI members reply, but not the right ones (none of a one_of set; a member of an all_of set missing)
  pile_on   the right reply is there, and more AI members reply than should
There is no blended score: a router that never speaks has no unwanted replies, and one that always speaks
never misses one, so a single number would hide the trade between them.

A sixth outcome, `error`, is kept apart: the router failed (a model call timed out or was refused, a
framework raised, a reply could not be parsed) and made no decision. Counting such a failure as "nobody"
would score it as right wherever the right answer is nobody, so errors are never counted as right.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import statistics

from participation_router.replay import load_messages, load_room, to_message

RESULTS = ("right", "unwanted", "missed", "wrong", "pile_on", "error")
OURS_PREFIX = "participation-router"


def score(answer: dict, members: list[str]) -> str:
    chosen = set(members)
    kind, want = answer["kind"], set(answer["members"])
    if kind == "nobody":
        return "right" if not chosen else "unwanted"
    if not chosen:
        return "missed"
    if kind == "one_of":
        if not chosen & want:
            return "wrong"
        return "right" if len(chosen) == 1 else "pile_on"
    if kind == "all_of":
        if not want <= chosen:
            return "wrong"
        return "right" if chosen == want else "pile_on"
    raise ValueError(f"unknown answer kind {kind!r}")


def load_labels(path: Path) -> dict[tuple[str, str], dict]:
    """(chat, id) → label. Labels of kind `open` (labellers could not agree) are not scored."""
    out = {}
    for line in path.read_text(encoding="utf-8-sig").split("\n"):   # not splitlines: a note may hold U+2028
        if line.strip():
            x = json.loads(line)
            if x["answer"]["kind"] != "open":
                out[(x["chat"], x["id"])] = x
    return out


def load_chats(chats_dir: Path) -> list[tuple[str, object, list]]:
    """[(chat, Room, [Message])] for every *.room.json in the folder, sorted by name."""
    chats = []
    for room_path in sorted(chats_dir.glob("*.room.json")):
        chat = room_path.name.removesuffix(".room.json")
        rows = load_messages(chats_dir / f"{chat}.jsonl")
        chats.append((chat, load_room(room_path), [to_message(r, chat) for r in rows]))
    return chats


@dataclass
class RouterResult:
    name: str
    uses_model: bool
    per_message: dict = field(default_factory=dict)      # (chat, id) → list of (members, result) per run
    times_ms: list = field(default_factory=list)
    model_calls: int = 0
    runs: int = 1
    #: Decisions that used at least one model call, summed over the runs. None: read from a results file
    #: written before this was recorded.
    model_messages: int | None = 0
    #: (chat, id) → the judge's reading per run, for a decision-model judge only (empty for every other router).
    judge: dict = field(default_factory=dict)
    #: (chat, id) → the router's note for each run that ended in an error (e.g. "error:plain:http_401").
    errors: dict = field(default_factory=dict)
    #: (chat, id) → the step that decided, per run ("rule N", "needs judge" or "judge"), for this library's
    #: routers only. Empty for every other router, and for a results file written before this was recorded.
    decided_by: dict = field(default_factory=dict)

    def error_reasons(self) -> Counter:
        """How many decisions failed for each reason, over all runs; the leading "error:" is left out."""
        return Counter((note.removeprefix("error").lstrip(":") or "error")
                       for notes in self.errors.values() for note in notes)

    def first(self) -> dict[tuple[str, str], str]:
        return {k: v[0][1] for k, v in self.per_message.items()}

    def mean_right(self, n: int) -> float:
        """Share of the n scored messages answered right, averaged over the runs (fairer than the first run
        alone for a router whose answers vary between runs)."""
        if not n:
            return 0.0
        return sum(1 for v in self.per_message.values() for _, x in v if x == "right") / (n * self.runs)

    def stable_share(self) -> float:
        if self.runs < 2 or not self.per_message:
            return 1.0
        same = sum(1 for v in self.per_message.values() if len({tuple(sorted(m)) for m, _ in v}) == 1)
        return same / len(self.per_message)


async def run_routers(chats, labels, routers, runs_with_model: int = 3) -> list[RouterResult]:
    """Route every labelled person message through each router. Unlabelled messages stay in the history."""
    out = []
    for router in routers:
        runs = runs_with_model if router.uses_model else 1
        res = RouterResult(router.name, router.uses_model, runs=runs)
        for _ in range(runs):
            for chat, room, msgs in chats:
                router.reset()
                history = []
                for msg in msgs:
                    label = labels.get((chat, msg.id))
                    if not msg.sender_is_ai and label is not None:
                        choice = await router.choose(room, history, msg)
                        failed = choice.note.startswith("error")
                        res.per_message.setdefault((chat, msg.id), []).append(
                            (choice.members, "error" if failed else score(label["answer"], choice.members)))
                        if failed:
                            res.errors.setdefault((chat, msg.id), []).append(choice.note)
                        step = getattr(choice, "decided_by", None)
                        if step is not None:
                            res.decided_by.setdefault((chat, msg.id), []).append(step)
                        reading = getattr(choice, "judge", None)
                        if reading is not None:
                            res.judge.setdefault((chat, msg.id), []).append(reading)
                        res.times_ms.append(choice.decide_ms)
                        res.model_calls += choice.model_calls
                        res.model_messages += 1 if choice.model_calls > 0 else 0
                    history.append(msg)
        out.append(res)
    return out


def _pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "–"


def _interval(right: int, n: int) -> str:
    if not n:
        return "–"
    low, high = wilson_interval(right, n)
    return f"{100 * low:.0f}% to {100 * high:.0f}%"


def _p(xs: list[float], q: float) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


SMALL_SAMPLE = 100
MAX_ERROR_REASONS = 5


def wilson_interval(right: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The Wilson score interval for a share of `right` out of `n` (z = 1.96: 95%). (0.0, 1.0) when n is 0."""
    if n <= 0:
        return 0.0, 1.0
    p = right / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def _count(x: float) -> str:
    return f"{x:.0f}" if abs(x - round(x)) < 1e-9 else f"{x:.1f}"


def _notes(results: list[RouterResult], labels: dict) -> list[str]:
    """The lines under the results table: what each model router sent to a model, the share that silence
    alone gets right, and a warning when the sample is small."""
    n = len(labels)
    lines = []
    for r in results:
        if not r.uses_model:
            continue
        over = f" (mean of {r.runs} runs)" if r.runs > 1 else ""
        if r.model_messages is None:
            lines.append(f"- {r.name}: {_count(r.model_calls / r.runs)} model calls for {n} messages{over}.")
        else:
            lines.append(f"- {r.name}: sent {_count(r.model_messages / r.runs)} of {n} messages to a model{over}.")
    for r in results:
        reasons = r.error_reasons()
        if reasons:
            listed = ", ".join(f"{reason} ×{count}" for reason, count in reasons.most_common(MAX_ERROR_REASONS))
            more = "" if len(reasons) <= MAX_ERROR_REASONS else f", and {len(reasons) - MAX_ERROR_REASONS} more reasons"
            lines.append(f"- {r.name}: {sum(reasons.values())} of {n * r.runs} decisions were errors, by reason: "
                         f"{listed}{more}. An error is not a decision and is never counted as right.")
    silent = sum(1 for lab in labels.values() if lab["answer"]["kind"] == "nobody")
    lines.append(f"- always silent is right on {silent} of {n} messages.")
    if n < SMALL_SAMPLE:
        lines.append(f"- With {n} messages, differences of a few points between routers are within noise: "
                     "read the 95% interval, not the single figure.")
    return lines


STEP_LEFT_OPEN = "needs judge"
STEP_LABELS = {STEP_LEFT_OPEN: "left open by the rules (this router has no judge and answers nobody)"}


def _step_order(step: str) -> tuple:
    """Rules in rule order, then the messages the rules left open, then the judge, then anything else."""
    head, _, number = step.partition(" ")
    if head == "rule" and number.isdigit():
        return 0, int(number), ""
    return (1, 0, "") if step == STEP_LEFT_OPEN else (2, 0, "") if step == "judge" else (3, 0, step)


def _by_deciding_step(results: list[RouterResult]) -> list[str]:
    """One table per router that recorded what decided each message: the six results for each rule and for
    the judge. Nothing for a router without that record, so a report of older files is unchanged."""
    lines = []
    names = Counter(r.name for r in results)
    seen = Counter()
    for r in results:
        seen[r.name] += 1
        if not r.decided_by:
            continue
        # Merged files can hold two rows of one name: say which row of the first table a section belongs to.
        numbered = names[r.name] > 1
        heading = f"{r.name} ({seen[r.name]})" if numbered else r.name
        first = r.first()
        by_step = defaultdict(Counter)
        for key, steps in r.decided_by.items():
            if key in first and steps:
                by_step[steps[0]][first[key]] += 1
        lines += ["", f"## By deciding step: {heading}", "",
                  "| Deciding step | n | Right | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error |",
                  "|---|---|---|---|---|---|---|---|"]
        for step in sorted(by_step, key=_step_order):
            c = by_step[step]
            n = sum(c.values())
            lines.append(f"| {STEP_LABELS.get(step, step)} | {n} | "
                         + " | ".join(f"{c[k]} ({_pct(c[k], n)})" for k in RESULTS) + " |")
        lines += ["", "- A rule's row shows how often that rule was right when it decided, so a rule with many "
                      "unwanted or missed replies is the one to look at."]
        if r.runs > 1:
            lines.append(f"- Each message is counted once, by the first of the {r.runs} runs: the step that "
                         "decided it in that run and that run's result.")
        missing = len(first) - sum(sum(c.values()) for c in by_step.values())
        if missing:
            lines.append(f"- {missing} of this router's {len(first)} scored messages "
                         f"{'has' if missing == 1 else 'have'} no recorded deciding step and "
                         f"{'is' if missing == 1 else 'are'} in no row.")
        if numbered:
            lines.append(f"- The first table has {names[r.name]} rows named {r.name}; this section is for "
                         f"number {seen[r.name]} of them, counted from the top.")
    return lines


def report(results: list[RouterResult], labels: dict, title: str, notes: list[str] | None = None) -> str:
    """The results table as Markdown: overall, per situation, and where another router beats ours.
    `notes` are extra lines for the list under the table (the caller's own, e.g. labels that matched nothing).
    For each of this library's routers that recorded it, a last section counts the results by deciding step."""
    n = len(labels)
    situations = sorted({lab.get("situation", "") for lab in labels.values()} - {""})
    lines = [f"# {title}", "", f"{n} scored messages.", "",
             "| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on "
             "| Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs | Right, 95% interval |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        c = Counter(r.first().values())
        calls = 100 * r.model_calls / (n * r.runs) if n else 0
        p50 = statistics.median(r.times_ms) if r.times_ms else 0
        runs = f"{r.runs} run{'s' if r.runs > 1 else ''}"
        cells = [_pct(c[k], n) for k in RESULTS]
        cells.insert(1, f"{100 * r.mean_right(n):.1f}%" if n else "–")
        lines.append(f"| {r.name} | " + " | ".join(cells)
                     + f" | {calls:.0f} | {p50:.2f} / {_p(r.times_ms, 0.95):.2f} | {r.stable_share():.0%} ({runs})"
                     + f" | {_interval(c['right'], n)} |")
    lines += ["", *_notes(results, labels), *(notes or [])]

    if situations:
        lines += ["", "## Right decisions by situation", "",
                  "| Situation | n | " + " | ".join(r.name for r in results) + " |",
                  "|---|---|" + "---|" * len(results)]
        by_sit = defaultdict(list)
        for k, lab in labels.items():
            by_sit[lab.get("situation", "")].append(k)
        for s in situations:
            keys = by_sit[s]
            cells = []
            for r in results:
                first = r.first()
                cells.append(_pct(sum(1 for k in keys if first.get(k) == "right"), len(keys)))
            lines.append(f"| {s} | {len(keys)} | " + " | ".join(cells) + " |")

        ours = [r for r in results if r.name.startswith(OURS_PREFIX)]
        if ours:
            best_ours = max(ours, key=lambda r: sum(v == "right" for v in r.first().values()))
            beaten = []
            for s in situations:
                keys = by_sit[s]
                mine = sum(1 for k in keys if best_ours.first().get(k) == "right")
                for r in results:
                    if r in ours:
                        continue
                    theirs = sum(1 for k in keys if r.first().get(k) == "right")
                    if theirs > mine:
                        beaten.append(f"- **{s}**: {r.name} {_pct(theirs, len(keys))} vs {best_ours.name} "
                                      f"{_pct(mine, len(keys))}")
            lines += ["", f"## Where another router beats ours ({best_ours.name})", ""]
            lines += beaten or ["- none"]
    lines += _by_deciding_step(results)
    return "\n".join(lines) + "\n"


def details(results: list[RouterResult], labels: dict) -> list[dict]:
    """One row per (router, message): the answer, what the router chose, and the result; for this library's
    routers also `decided_by`, the step that decided in each run."""
    rows = []
    for r in results:
        for (chat, mid), runs in sorted(r.per_message.items()):
            lab = labels[(chat, mid)]
            row = {"router": r.name, "chat": chat, "id": mid, "situation": lab.get("situation", ""),
                   "answer": lab["answer"], "chosen": [m for m, _ in runs], "result": [x for _, x in runs]}
            if (chat, mid) in r.decided_by:
                row["decided_by"] = r.decided_by[(chat, mid)]
            if (chat, mid) in r.judge:
                row["judge"] = r.judge[(chat, mid)]
            if (chat, mid) in r.errors:
                row["errors"] = r.errors[(chat, mid)]
            rows.append(row)
    return rows


def save_results(results: list[RouterResult], path: Path) -> None:
    """Write raw results, so routers that need different environments (conflicting pins) can be run
    separately and merged into one table with `load_results`."""
    data = []
    for r in results:
        row = {"name": r.name, "uses_model": r.uses_model, "runs": r.runs, "model_calls": r.model_calls,
               "times_ms": r.times_ms,
               "per_message": {f"{c}\t{i}": [[m, x] for m, x in v] for (c, i), v in r.per_message.items()}}
        if r.model_messages:   # only a router that calls a model has any; other routers' files are as before
            row["model_messages"] = r.model_messages
        if r.judge:      # only a decision-model judge has readings; other routers' files are as before
            row["judge"] = {f"{c}\t{i}": v for (c, i), v in r.judge.items()}
        if r.errors:     # only a router that failed somewhere has any
            row["errors"] = {f"{c}\t{i}": v for (c, i), v in r.errors.items()}
        if r.decided_by:   # only this library's routers record the deciding step
            row["decided_by"] = {f"{c}\t{i}": v for (c, i), v in r.decided_by.items()}
        data.append(row)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def load_results(path: Path) -> list[RouterResult]:
    out = []
    for d in json.loads(path.read_text(encoding="utf-8")):
        r = RouterResult(d["name"], d["uses_model"], runs=d["runs"], model_calls=d["model_calls"],
                         times_ms=d["times_ms"])
        r.per_message = {tuple(k.split("\t")): [(m, x) for m, x in v] for k, v in d["per_message"].items()}
        r.judge = {tuple(k.split("\t")): v for k, v in d.get("judge", {}).items()}
        r.errors = {tuple(k.split("\t")): v for k, v in d.get("errors", {}).items()}
        r.decided_by = {tuple(k.split("\t")): v for k, v in d.get("decided_by", {}).items()}
        # A file from before this count was kept has no key; neither has a router that sent nothing to a model.
        r.model_messages = d.get("model_messages", 0 if not d["model_calls"] else None)
        out.append(r)
    return out
