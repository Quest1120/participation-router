"""The big table (summary.py) and the one-command official run (scripts/official_run.sh).

Everything here runs on the practice chats with no network: the judge is a stub, and the script's test
replaces room-benchmark and the keychain with stand-ins. Nothing here touches benchmark/scored.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from participation_router import routers, scoring, summary

ROOT = Path(__file__).resolve().parents[1]
PRACTICE_LABELS = ROOT / "benchmark" / "practice" / "labels.jsonl"
SCRIPT = ROOT / "scripts" / "official_run.sh"


class _FakeOSS(routers.AlwaysDefault):
    """Stands in for an open-source adapter (grouping and model column only)."""

    def __init__(self, name: str, uses_model: bool = True):
        self.name, self.uses_model = name, uses_model


def _results(tmp_path: Path) -> tuple[list[Path], dict]:
    chats = scoring.load_chats(ROOT / "chats")
    labels = scoring.load_labels(PRACTICE_LABELS)

    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        return '{"who": "nobody", "confidence": 0.9, "reason": "x"}', None

    judge = routers.ParticipationRouter(side_call=side_call, name="participation-router+judge (siliconflow)")
    a = asyncio.run(scoring.run_routers(chats, labels, [*routers.fixed_routers(), judge], runs_with_model=3))
    b = asyncio.run(scoring.run_routers(chats, labels, [
        _FakeOSS("Aurelio Semantic Router (as shipped)"),
        _FakeOSS("elizaOS shouldRespond · Claude Opus 5.5"),
        _FakeOSS("Microsoft Agent Framework group chat + nobody seat"),
    ], runs_with_model=2))
    paths = [tmp_path / "a.json", tmp_path / "b.json"]
    scoring.save_results(a, paths[0])
    scoring.save_results(b, paths[1])
    return paths, labels


def test_big_table_rows_grouped_sorted_and_averaged(tmp_path):
    paths, labels = _results(tmp_path)
    results = [r for p in paths for r in scoring.load_results(p)]
    rows = summary.rows_of(results, labels)

    assert [r.group for r in rows] == ["ours"] * 2 + ["open-source"] * 3 + ["baselines"] * 5
    for g in summary.GROUPS:
        rights = [r.shares["right"] for r in rows if r.group == g]
        assert rights == sorted(rights, reverse=True)
    by_name = {r.name: r for r in rows}
    assert by_name["participation-router (rules only)"].model == "none"
    assert by_name["participation-router+judge (siliconflow)"].model == "DeepSeek-V4.1-Flash"
    assert by_name["Aurelio Semantic Router (as shipped)"].model == "embeddings"
    assert by_name["elizaOS shouldRespond · Claude Opus 5.5"].model == "Claude Opus 5.5"
    assert by_name["Microsoft Agent Framework group chat + nobody seat"].model == "DeepSeek-V4.1-Flash"
    assert by_name["round robin"].model == "none"

    for r in rows:                                     # the six outcomes cover every decision of every run
        assert sum(r.shares.values()) == pytest.approx(1.0)
    rules = by_name["participation-router (rules only)"]
    assert rules.shares["right"] == pytest.approx(22 / len(labels)) and rules.runs == 1
    judge = by_name["participation-router+judge (siliconflow)"]
    assert judge.runs == 3 and judge.stable == 1.0
    assert judge.calls_per_100 == pytest.approx(100 * judge_calls(results) / (3 * len(labels)))
    assert by_name["Aurelio Semantic Router (as shipped)"].runs == 2


def judge_calls(results):
    return next(r.model_calls for r in results if r.name == "participation-router+judge (siliconflow)")


def test_summary_main_writes_markdown(tmp_path, capsys):
    paths, labels = _results(tmp_path)
    out = tmp_path / "t" / "summary.md"
    assert summary.main([*map(str, paths), "--labels", str(PRACTICE_LABELS), "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    assert md == capsys.readouterr().out.rstrip("\n") + "\n"
    assert f"10 routers × {len(labels)} scored messages" in md
    lines = [x for x in md.splitlines() if x.startswith("| ") and x[2].isdigit()]
    assert len(lines) == 10
    assert lines[0].startswith("| 1 | ours | participation-router")
    assert "| 0 | – | 1 | 100% |" in next(x for x in lines if "(rules only)" in x)   # no model: no timing
    assert " s / " in next(x for x in lines if "+judge" in x)


# ---------------------------------------------------------------- scripts/official_run.sh

needs_bash = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

FAKE_KEY = "FAKE-KEY-must-never-be-printed"

# Stands in for room-benchmark: gold/check/freeze are another piece's commands, so they are logged and
# succeed; `run` drops model-calling routers (no network) and must never be pointed at the scored chats.
STUB = """#!{python}
import os, sys
from pathlib import Path
args = sys.argv[1:]
with open(os.environ["STUB_LOG"], "a", encoding="utf-8") as log:
    keys = [k for k in ("SILICONFLOW_API_KEY", "ANTHROPIC_API_KEY") if os.environ.get(k) == "{key}"]
    log.write(" ".join([Path(sys.argv[0]).name, *args, "keys=" + ",".join(keys)]) + "\\n")
if args[0] in ("gold", "check", "freeze"):
    sys.exit(0)
if args[0] == "run":
    chats = args[args.index("--chats") + 1]
    assert Path(chats).resolve().name != "scored", "a test must never run a router on the scored chats"
    kept, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in ("--judge", "--oss"):
            skip = True
        else:
            kept.append(a)
    args = kept
from participation_router.benchmark import main
sys.exit(main(args))
"""


def _env(tmp_path: Path) -> dict:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    sec = bin_dir / "security"                         # the keychain, faked
    sec.write_text(f"#!/bin/sh\necho {FAKE_KEY}\n")
    for name in ("rb", "rb-aurelio"):
        p = bin_dir / name
        p.write_text(STUB.format(python=sys.executable, key=FAKE_KEY))
    for p in bin_dir.iterdir():
        p.chmod(0o755)
    out = tmp_path / "out"
    # The script prefers an exported key to the keychain: drop any real key so the faked keychain is used.
    base = {k: v for k, v in os.environ.items() if k not in ("SILICONFLOW_API_KEY", "ANTHROPIC_API_KEY")}
    return {**base, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "RB": str(bin_dir / "rb"), "AURELIO_PY": str(bin_dir / "rb-aurelio"), "PY": sys.executable,
            "OFFICIAL_RUN_CHATS": "chats", "OFFICIAL_RUN_LABELS": str(PRACTICE_LABELS),
            "OFFICIAL_RUN_OUT": str(out), "STUB_LOG": str(tmp_path / "calls.log")}


def _labeller_files(tmp_path: Path) -> list[str]:
    files = [tmp_path / "labeller-a.jsonl", tmp_path / "labeller-b.jsonl"]
    for f in files:
        f.write_text("", encoding="utf-8")
    return [str(f) for f in files]


@needs_bash
def test_dry_run_prints_every_step_and_runs_nothing(tmp_path):
    env = _env(tmp_path)
    p = subprocess.run(["bash", str(SCRIPT), "--dry-run"], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    order = [" gold benchmark/labels/labeller-a.jsonl benchmark/labels/labeller-b.jsonl", " check\n", " freeze\n",
             " check --frozen", "Claude Opus 5.5 calls",
             "--judge siliconflow --judge anthropic --oss maf --oss elizaos --runs 3 --save",
             "--no-baselines --oss aurelio --runs 3",
             "--oss maf:anthropic --oss elizaos:anthropic --runs 1", " merge ", "participation_router.summary"]
    at = [p.stdout.index(x) for x in order]
    assert at == sorted(at)
    assert 'security find-generic-password -s siliconflow-benchmark' in p.stdout     # shown unexpanded
    assert FAKE_KEY not in p.stdout + p.stderr
    assert not (tmp_path / "calls.log").exists() and not (tmp_path / "out").exists()


@needs_bash
def test_stops_at_once_in_a_copy_of_the_repository_without_the_scored_chats(tmp_path):
    env = {k: v for k, v in _env(tmp_path).items() if not k.startswith("OFFICIAL_RUN_")}
    copy = tmp_path / "copy"                           # the script works from the folder above its own
    (copy / "scripts").mkdir(parents=True)
    (copy / "benchmark").mkdir()
    shutil.copy(SCRIPT, copy / "scripts" / "official_run.sh")
    p = subprocess.run(["bash", str(copy / "scripts" / "official_run.sh"), "--yes", *_labeller_files(tmp_path)],
                       cwd=tmp_path, env=env, capture_output=True, text=True)
    assert p.returncode == 2 and p.stdout == ""
    assert "The scored chats are not in this copy of the repository (no chats in benchmark/scored)" in p.stderr
    assert "their labels are frozen" in p.stderr and p.stderr.count("\n") == 1
    assert not (tmp_path / "calls.log").exists()       # no command was run


@needs_bash
def test_stops_before_the_runs_without_confirmation(tmp_path):
    env = _env(tmp_path)
    p = subprocess.run(["bash", str(SCRIPT), *_labeller_files(tmp_path)], cwd=tmp_path, env=env, input="n\n",
                       capture_output=True, text=True)
    assert p.returncode == 1 and "stopped before the runs" in p.stdout
    calls = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert [c.split()[1] for c in calls] == ["gold", "check", "freeze", "check"]


@needs_bash
def test_fake_run_on_the_practice_chats(tmp_path):
    env = _env(tmp_path)
    res = tmp_path / "resolutions.csv"
    res.write_text("chat,id\n", encoding="utf-8")
    p = subprocess.run(["bash", str(SCRIPT), "--yes", "--resolutions", str(res), *_labeller_files(tmp_path)],
                       cwd=tmp_path, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert FAKE_KEY not in p.stdout + p.stderr

    calls = (tmp_path / "calls.log").read_text(encoding="utf-8").splitlines()
    assert [c.split()[1] for c in calls] == ["gold", "check", "freeze", "check", "run", "run", "run", "merge"]
    assert f"--resolutions {res}" in calls[0] and "check --frozen" in calls[3]
    run_a, run_b, run_c = calls[4:7]
    assert run_a.startswith("rb run") and run_a.endswith("keys=SILICONFLOW_API_KEY,ANTHROPIC_API_KEY")
    assert run_b.startswith("rb-aurelio run") and run_b.endswith("keys=SILICONFLOW_API_KEY")
    assert run_c.startswith("rb run") and run_c.endswith("keys=ANTHROPIC_API_KEY")
    assert calls[7].endswith("keys=")                  # merge needs no key

    out = tmp_path / "out"
    for name in ("a.json", "b.json", "c.json", "merged.md", "summary.md"):
        assert (out / name).exists(), name
    table = (out / "summary.md").read_text(encoding="utf-8")
    assert "| 1 | ours | participation-router (rules only) | none | **75.9%** |" in table
