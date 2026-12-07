"""examples/local_agents.py: the scripted demo gives the decisions docs/INTEGRATING.md shows, and --run hands the
chosen agent the chat and records its reply."""

import asyncio
import importlib.util
from pathlib import Path
import re
import sys

import pytest

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "local_agents.py"


@pytest.fixture
def example(monkeypatch):
    spec = importlib.util.spec_from_file_location("local_agents_example", EXAMPLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_main(module, monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["local_agents.py", *argv])
    asyncio.run(module.main())


def test_demo_routes_without_a_model(example, monkeypatch, capsys):
    run_main(example, monkeypatch, "--demo")
    out = capsys.readouterr().out
    decisions = [re.match(r"  → (\S+)\s+(rule \d|needs judge|judge)\b", line).groups()
                 for line in out.splitlines() if line.startswith("  → ")]
    assert decisions == [
        ("Claude", "rule 1"),          # @claude
        ("(judge)", "needs judge"),    # follow-up with no @ (rule 6)
        ("nobody", "rule 5"),          # "Maya, are you joining…": people talking
        ("nobody", "rule 5"),          # "yes, see you there"
        ("Codex", "rule 1"),           # @codex
        ("nobody", "rule 2"),          # @Tom: a person only
        ("(judge)", "needs judge"),    # a question to the room
    ]


def test_the_guide_shows_real_demo_output(example, monkeypatch, capsys):
    run_main(example, monkeypatch, "--demo")
    out = capsys.readouterr().out.splitlines()
    guide = (EXAMPLE.parent.parent / "docs" / "INTEGRATING.md").read_text()
    blocks = [b for b in guide.split("```")[1::2] if "  → " in b]   # the fenced block of example output
    assert len(blocks) == 1
    for line in filter(None, blocks[0].splitlines()):
        assert line in out, line


def test_run_hands_the_chat_to_the_chosen_agent_and_records_the_reply(example, monkeypatch, capsys):
    calls = []

    def fake_run(command, **kwargs):
        assert kwargs["stdin"] is example.subprocess.DEVNULL
        calls.append(command)
        return type("Done", (), {"stdout": "on it", "stderr": "", "returncode": 0})()

    monkeypatch.setattr(example.shutil, "which", lambda name: "/bin/" + name)
    monkeypatch.setattr(example.subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "stdin", iter(["@codex run the tests\n", "Tom: nice\n", "quit\n"]))
    run_main(example, monkeypatch, "--run")

    out = capsys.readouterr().out
    assert len(calls) == 1
    assert calls[0][:2] == ["codex", "exec"]
    assert "Maya: @codex run the tests" in calls[0][-1]
    assert "Codex: on it" in out


def test_parse_line(example):
    assert example.parse_line("Tom: hi there") == ("Tom", "hi there")
    assert example.parse_line("see https://x.test: now") == ("Maya", "see https://x.test: now")


def test_a_failed_agent_leaves_no_reply_in_history(example, monkeypatch, capsys):
    monkeypatch.setattr(example.shutil, "which", lambda name: None)
    history = [example.Message("m1", example.datetime(2026, 1, 1), "Maya", False, "@codex hi")]
    assert example.run_agent("Codex", history) is None
    assert "not installed" in capsys.readouterr().out


def test_demo_and_run_together_are_refused(example, monkeypatch):
    with pytest.raises(SystemExit):
        run_main(example, monkeypatch, "--demo", "--run")
