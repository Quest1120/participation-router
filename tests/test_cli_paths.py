"""Both command-line tools, run where their data is not (an installed wheel outside a checkout):
a message that says which folder to pass, a non-zero exit code, and no traceback."""

from __future__ import annotations

from pathlib import Path

import pytest

from participation_router import benchmark, replay

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Quest1120/participation-router"


@pytest.fixture
def elsewhere(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("argv, names", [
    (["check"], ["benchmark/coverage.csv", "room-benchmark check <folder>"]),
    (["run"], ["folder chats not found", "--chats"]),
    (["freeze"], ["folder benchmark not found", "--root"]),
    (["sheet", "out.csv"], ["folder benchmark not found", "--root"]),
    (["agree", "a.jsonl", "b.jsonl"], ["a.jsonl not found"]),
    (["merge", "a.json"], ["benchmark/practice/labels.jsonl not found", "--labels"]),
])
def test_room_benchmark_defaults_outside_a_checkout(elsewhere, capsys, argv, names):
    assert benchmark.main(argv) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    for text in [*names, REPO, "not in the installed package"]:
        assert text in captured.err, text


def test_room_benchmark_run_names_the_missing_labels_and_empty_chats(elsewhere, capsys):
    (elsewhere / "chats").mkdir()
    assert benchmark.main(["run"]) == 2
    assert "no *.room.json in chats" in capsys.readouterr().err
    assert benchmark.main(["run", "--chats", str(ROOT / "chats")]) == 2
    err = capsys.readouterr().err
    assert "benchmark/practice/labels.jsonl not found" in err and "--labels" in err


def test_room_benchmark_reports_a_file_missing_inside_the_folder(elsewhere, capsys, monkeypatch):
    def dispatch(args):                        # the folder is there, a file a command reads in it is not
        raise FileNotFoundError(2, "No such file or directory", "benchmark/scored/chat_01.jsonl")

    (elsewhere / "benchmark" / "scored").mkdir(parents=True)
    (elsewhere / "benchmark" / "scored" / "chat_01.room.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(benchmark, "_dispatch", dispatch)
    assert benchmark.main(["freeze"]) == 2
    err = capsys.readouterr().err
    assert "benchmark/scored/chat_01.jsonl not found" in err and REPO in err


def test_room_benchmark_rejects_a_bad_judge_spec_with_a_message(capsys):
    code = benchmark.main(["run", "--chats", str(ROOT / "chats"),
                           "--labels", str(ROOT / "benchmark/practice/labels.jsonl"), "--judge", "nosuch:model"])
    out = capsys.readouterr().out
    assert code == 2 and "--judge nosuch:model" in out and "siliconflow" in out


def test_room_benchmark_in_a_checkout_is_unchanged(monkeypatch, capsys):
    monkeypatch.chdir(ROOT)
    assert benchmark.main(["run", "--no-baselines"]) == 0
    assert "Room Benchmark" in capsys.readouterr().out


@pytest.mark.parametrize("target", ["chats/", "chats/chat_a", "nowhere"])
def test_replay_outside_a_checkout(elsewhere, capsys, target):
    assert replay.main([target]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "not found" in captured.err and REPO in captured.err
    assert "chats/ folder of the repository" in captured.err


def test_replay_names_a_missing_message_file(elsewhere, capsys):
    (elsewhere / "chat_x.room.json").write_text("{}", encoding="utf-8")
    assert replay.main(["chat_x"]) == 2
    assert "chat_x.jsonl not found" in capsys.readouterr().err


def test_replay_in_a_checkout_is_unchanged(capsys):
    assert replay.main([str(ROOT / "chats")]) == 0
    assert "routed messages match" in capsys.readouterr().out
