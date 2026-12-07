"""A copy of the repository without the scored chats: every command that reads them says so in one line
and exits with code 2, with no traceback. With the chats in place the commands behave as before."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from participation_router import benchmark, replay, summary

ROOT = Path(__file__).resolve().parents[1]
ROOM = {"people": ["Ana"], "ai_members": [{"name": "Assistant", "handle": "assistant", "description": "general help",
                                           "default": True}]}
MSG = {"id": "m1", "ts": "2026-11-18T09:00:00", "sender": "Ana", "text": "hello"}


@pytest.fixture
def copy(tmp_path, monkeypatch):
    """A checkout as it is before the scored chats are published: benchmark/ with the plan and the practice
    labels, no scored/ folder and no labels/situations.jsonl. Commands run from its root."""
    bench = tmp_path / "benchmark"
    (bench / "labels" / "sheets").mkdir(parents=True)
    (bench / "practice").mkdir()
    (bench / "coverage.csv").write_text("chat,lang,ADR,NOC,PER,TLK,ABT,FUP,OPN,WHI,WIP,COR,NOI\n"
                                        "s01,en,1,0,0,0,0,0,0,0,0,0,0\n", encoding="utf-8")
    (bench / "practice" / "labels.jsonl").write_text("", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _one_line(capsys, folder: str = "benchmark/scored") -> str:
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.count("\n") == 1 and "Traceback" not in captured.err
    for text in ("The scored chats are not in this copy of the repository", f"no chats in {folder}",
                 "two people have labelled them and the labels are frozen", "--chats <folder>"):
        assert text in captured.err, text
    return captured.err


@pytest.mark.parametrize("argv", [
    ["check"],
    ["check", "--frozen"],
    ["check", "benchmark"],
    ["sheet", "out.csv"],
    ["page", "out.html"],
    ["page", "out.html", "--lang", "en"],
    ["import", "filled.csv", "labeller-a"],
    ["import", "labeller-a.jsonl", "labeller-a"],
    ["gold", "a.jsonl", "b.jsonl"],
    ["freeze"],
    ["run", "--chats", "benchmark/scored"],
    ["run", "--chats", "benchmark/scored", "--labels", "benchmark/labels/gold.jsonl"],
    ["run", "--chats", "benchmark/scored", "--provisional"],
    ["profile", "benchmark/scored"],
])
def test_commands_that_read_the_scored_chats_say_they_are_not_here(copy, capsys, argv):
    assert benchmark.main(argv) == 2
    _one_line(capsys)
    assert sorted(p.name for p in copy.iterdir()) == ["benchmark"]          # nothing was written
    assert not (copy / "benchmark" / "labels" / "gold.jsonl").exists()
    assert not (copy / "benchmark" / "FROZEN.sha256").exists()


def test_an_empty_scored_folder_gets_the_same_line(copy, capsys):
    (copy / "benchmark" / "scored").mkdir()
    assert benchmark.main(["check"]) == 2
    _one_line(capsys)


def test_the_gold_labels_of_the_scored_chats_get_the_same_line(copy, capsys):
    (copy / "a.json").write_text("[]", encoding="utf-8")
    assert benchmark.main(["merge", "a.json", "--labels", "benchmark/labels/gold.jsonl"]) == 2
    _one_line(capsys)
    assert summary.main(["a.json", "--labels", "benchmark/labels/gold.jsonl"]) == 2
    _one_line(capsys)
    assert benchmark.main(["run", "--labels", str(copy / "benchmark" / "labels" / "gold.jsonl")]) == 2
    _one_line(capsys, str(copy / "benchmark" / "scored"))


def test_summary_names_any_other_missing_labels_file(copy, capsys):
    (copy / "a.json").write_text("[]", encoding="utf-8")
    assert summary.main(["a.json", "--labels", "nowhere/labels.jsonl"]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "nowhere/labels.jsonl not found" in captured.err


def test_replay_of_the_scored_chats_says_they_are_not_here(copy, capsys):
    assert replay.main(["benchmark/scored"]) == 2
    _one_line(capsys)


def test_your_own_chats_still_work_in_such_a_copy(copy, capsys):
    mine = copy / "mine"
    mine.mkdir()
    (mine / "c1.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    (mine / "c1.jsonl").write_text(json.dumps(MSG) + "\n", encoding="utf-8")
    assert benchmark.main(["page", "out.html", "--chats", "mine", "--lang", "en"]) == 0
    assert "1 messages to label" in capsys.readouterr().out
    labels = copy / "labeller-a.jsonl"
    labels.write_text(json.dumps({"chat": "c1", "id": "m1", "answer": {"kind": "nobody", "members": []}}) + "\n",
                      encoding="utf-8")
    assert benchmark.main(["import", str(labels), "labeller-a", "--chats", "mine", "--root", "mine"]) == 0
    assert benchmark.main(["run", "--chats", "mine", "--labels", "mine/labels/labeller-a.jsonl"]) == 0
    assert "Room Benchmark" in capsys.readouterr().out


def test_with_the_scored_chats_in_place_nothing_changes(copy, capsys):
    scored = copy / "benchmark" / "scored"
    scored.mkdir()
    (scored / "s01.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    (scored / "s01.jsonl").write_text(json.dumps(MSG) + "\n", encoding="utf-8")
    assert benchmark.main(["check"]) == 1                                   # the checker runs and reports
    assert "situation tags" in capsys.readouterr().out
    assert benchmark.main(["sheet", "out.csv"]) == 0
    assert "1 messages to label" in capsys.readouterr().out
    assert benchmark.main(["run", "--chats", "benchmark/scored"]) == 2      # the exam guard, as before
    assert "gold.jsonl" in capsys.readouterr().out
    assert benchmark.main(["freeze"]) == 1
    assert "missing" in capsys.readouterr().out


def test_outside_a_checkout_the_missing_folder_is_named_as_before(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)                                             # no benchmark/ folder at all
    assert benchmark.main(["freeze"]) == 2
    err = capsys.readouterr().err
    assert "folder benchmark not found" in err and "not in this copy" not in err


@pytest.mark.skipif(any((ROOT / "benchmark" / "scored").glob("*.room.json")),
                    reason="the scored chats are in this copy of the repository")
def test_this_copy_of_the_repository_gives_the_line_for_its_own_benchmark_folder(monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    for argv in (["check"], ["page", str(ROOT / "never-written.html")], ["freeze"]):
        assert benchmark.main(argv) == 2
        _one_line(capsys)
    assert not (ROOT / "never-written.html").exists()


# ---------------------------------------------------------------- only the repository's benchmark folder

def _held_back_nowhere(capsys) -> str:
    captured = capsys.readouterr()
    assert "not in this copy" not in captured.err + captured.out
    return captured.err


def test_a_chat_of_your_own_that_is_named_scored_is_replayed(tmp_path, monkeypatch, capsys):
    chats = tmp_path / "chats"
    chats.mkdir()
    (chats / "scored.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    (chats / "scored.jsonl").write_text(json.dumps(MSG) + "\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert replay.main(["chats/scored"]) == 0
    captured = capsys.readouterr()
    assert captured.err == "" and "1 message routed" in captured.out
    monkeypatch.chdir(chats)                                                # the same chat, named from its folder
    assert replay.main(["scored"]) == 0
    assert "1 message routed" in capsys.readouterr().out


def test_a_folder_of_your_own_that_is_named_scored_is_replayed(tmp_path, monkeypatch, capsys):
    mine = tmp_path / "scored"
    mine.mkdir()
    (mine / "c1.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    (mine / "c1.jsonl").write_text(json.dumps(MSG) + "\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert replay.main(["scored"]) == 0
    assert "1 message routed" in capsys.readouterr().out
    assert benchmark.main(["profile", "scored"]) == 0
    assert "not in this copy" not in capsys.readouterr().err


def test_a_missing_chat_named_scored_gets_the_usual_not_found_line(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)                                             # nothing here at all
    assert replay.main(["scored"]) == 2
    err = _held_back_nowhere(capsys)
    assert "scored is not a folder" in err and "scored.room.json not found" in err
    (tmp_path / "scored").mkdir()                                           # an empty folder of that name
    with pytest.raises(SystemExit):
        replay.main(["scored"])
    assert "no *.room.json found" in _held_back_nowhere(capsys)


def test_your_own_benchmark_folder_gets_the_messages_about_what_is_missing(tmp_path, monkeypatch, capsys):
    """A folder of your own has no coverage.csv, so it is never taken for the repository's benchmark folder,
    even when its labels file is called gold.jsonl or its chats are in a folder called scored."""
    mine = tmp_path / "mine"
    (mine / "labels").mkdir(parents=True)
    (mine / "c1.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    (mine / "c1.jsonl").write_text(json.dumps(MSG) + "\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert benchmark.main(["run", "--chats", "mine", "--labels", "mine/labels/gold.jsonl"]) == 2
    assert "mine/labels/gold.jsonl not found (set the labels file with --labels <file>)" in _held_back_nowhere(capsys)
    assert benchmark.main(["gold", "a.jsonl", "b.jsonl", "--root", "mine"]) == 2
    assert "a.jsonl not found (pass two label files" in _held_back_nowhere(capsys)
    (tmp_path / "a.json").write_text("[]", encoding="utf-8")
    assert benchmark.main(["merge", "a.json", "--labels", "mine/labels/gold.jsonl"]) == 2
    assert "mine/labels/gold.jsonl not found" in _held_back_nowhere(capsys)
    assert summary.main(["a.json", "--labels", "mine/labels/gold.jsonl"]) == 2
    assert "mine/labels/gold.jsonl not found" in _held_back_nowhere(capsys)
    assert benchmark.main(["page", "out.html", "--root", "mine"]) == 2
    assert "folder mine/scored not found (set the chats with --chats <folder>)" in _held_back_nowhere(capsys)
    assert benchmark.main(["freeze", "--root", "mine"]) == 1                # runs, and lists what it needs
    captured = capsys.readouterr()
    assert "not in this copy" not in captured.out + captured.err
    assert benchmark.main(["check", "mine"]) == 2
    assert "mine/coverage.csv not found" in _held_back_nowhere(capsys)
    assert benchmark.main(["profile", "mine/scored"]) == 2
    assert "no *.room.json in mine/scored" in _held_back_nowhere(capsys)
    assert not (tmp_path / "out.html").exists()
