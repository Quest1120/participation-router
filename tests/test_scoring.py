"""Scoring: the five results, the practice-chat run, and the guard that keeps the exam sealed."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from participation_router import routers, scoring
from participation_router.benchmark import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("answer, chosen, result", [
    ({"kind": "nobody", "members": []}, [], "right"),
    ({"kind": "nobody", "members": []}, ["A"], "unwanted"),
    ({"kind": "one_of", "members": ["A", "B"]}, ["B"], "right"),
    ({"kind": "one_of", "members": ["A"]}, [], "missed"),
    ({"kind": "one_of", "members": ["A"]}, ["C"], "wrong"),
    ({"kind": "one_of", "members": ["A"]}, ["A", "C"], "pile_on"),
    ({"kind": "one_of", "members": ["A", "B"]}, ["A", "B"], "pile_on"),
    ({"kind": "all_of", "members": ["A", "B"]}, ["B", "A"], "right"),
    ({"kind": "all_of", "members": ["A", "B"]}, ["A"], "wrong"),
    ({"kind": "all_of", "members": ["A", "B"]}, ["A", "B", "C"], "pile_on"),
])
def test_score(answer, chosen, result):
    assert scoring.score(answer, chosen) == result


def _practice():
    chats = scoring.load_chats(ROOT / "chats")
    labels = scoring.load_labels(ROOT / "benchmark" / "practice" / "labels.jsonl")
    return chats, labels


def test_practice_run_is_deterministic_and_complete():
    chats, labels = _practice()
    results = asyncio.run(scoring.run_routers(chats, labels, routers.fixed_routers()))
    assert [r.name for r in results][0].startswith("participation-router")
    for r in results:
        assert set(r.per_message) == set(labels)                       # every labelled message scored once
    ours, always = results[0].first(), results[3].first()
    assert sum(v == "right" for v in ours.values()) == 22              # rules only: judge cases count as nobody
    assert "unwanted" not in ours.values()
    assert "missed" not in always.values()                             # a router that always speaks never misses
    md = scoring.report(results, labels, "practice")
    assert "| participation-router (rules only) | 76% |" in md and "Where another router beats ours" in md


def test_judge_router_counts_model_calls_and_runs():
    chats, labels = _practice()

    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        return '{"who": "nobody", "confidence": 0.9, "reason": "x"}', None

    r = routers.ParticipationRouter(side_call=side_call)
    [res] = asyncio.run(scoring.run_routers(chats, labels, [r], runs_with_model=3))
    assert res.runs == 3 and res.model_calls > 0 and res.stable_share() == 1.0


@pytest.mark.skipif(not any((ROOT / "benchmark" / "scored").glob("*.room.json")),
                    reason="the scored chats are not in this copy of the repository (published once their labels "
                           "are frozen); tests/test_scored_held_back.py covers the message given without them")
def test_scored_chats_need_gold_labels(capsys):
    code = main(["run", "--chats", str(ROOT / "benchmark" / "scored"),
                 "--labels", str(ROOT / "benchmark" / "labels" / "author.jsonl")])
    assert code == 2 and "gold.jsonl" in capsys.readouterr().out


def test_save_and_merge_round_trip(tmp_path, capsys):
    chats, labels = _practice()
    results = asyncio.run(scoring.run_routers(chats, labels, routers.fixed_routers()[:2]))
    scoring.save_results(results[:1], tmp_path / "a.json")
    scoring.save_results(results[1:], tmp_path / "b.json")
    merged = scoring.load_results(tmp_path / "a.json") + scoring.load_results(tmp_path / "b.json")
    assert scoring.report(merged, labels, "t") == scoring.report(results, labels, "t")
    assert main(["merge", str(tmp_path / "a.json"), str(tmp_path / "b.json"),
                 "--labels", str(ROOT / "benchmark" / "practice" / "labels.jsonl")]) == 0
    assert "mention + follow-up" in capsys.readouterr().out


def test_an_error_note_is_scored_as_error_not_as_nobody():
    chats, labels = _practice()

    class Broken:
        name, uses_model = "broken", False

        def reset(self):
            pass

        async def choose(self, room, history, msg):
            return routers.Choice([], note="error:boom")

    [res] = asyncio.run(scoring.run_routers(chats, labels, [Broken()]))
    assert set(res.first().values()) == {"error"}
