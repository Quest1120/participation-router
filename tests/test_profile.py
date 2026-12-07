"""The `profile` command: a numbers-only report on a folder of chats. No model, no network."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path

import pytest

from participation_router import profile
from participation_router.router import AIMember, Message, Room, RouterConfig
from participation_router.scoring import load_chats

CHATS = Path(__file__).resolve().parents[1] / "chats"
MARKER = "zebra-marker-7f3a"
PEOPLE = ["Ingrid Halvorsen", "Bartholomew"]


def write_chat(folder: Path, name: str, room: dict, rows: list[dict]) -> None:
    (folder / f"{name}.room.json").write_text(json.dumps(room), encoding="utf-8")
    (folder / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def row(i: int, minute: float, sender: str, text: str, **extra) -> dict:
    ts = datetime(2026, 11, 12, 9, 0) + timedelta(minutes=minute)
    return {"id": f"m{i}", "ts": ts.isoformat(), "sender": sender, "text": text, **extra}


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Two rooms. `one` has a default member, structured mentions, a quote and an open run; `two` has neither
    a default member nor an AI message."""
    one = {"people": PEOPLE, "ai_members": [
        {"name": "Quillon", "handle": "quillon", "default": True},
        {"name": "Ledgerbot", "handle": "ledgerbot"}]}
    write_chat(tmp_path, "one", one, [
        row(1, 0, PEOPLE[0], f"@quillon summarise {MARKER}"),                                   # rule 1
        row(2, 1, "Quillon", f"summary of {MARKER}", sender_is_ai=True),
        row(3, 1.5, PEOPLE[0], "and the second part?"),                                         # judge: follow_up
        row(4, 30, PEOPLE[1], "see this", quote_of="m2"),                                       # rule 3
        row(5, 60, PEOPLE[1], "over to you", mentions={"people": ["u-17"]}),                    # rule 2
        row(6, 90, PEOPLE[0], "keep going", open_runs=["Ledgerbot"]),                           # rule 4
        row(7, 120, PEOPLE[1], "status please", mentions={"everyone": True}),                   # judge: at_all
        row(8, 150, PEOPLE[0], "numbers?", mentions={"ai": ["ledgerbot"]}),                     # rule 1
        row(9, 150.5, PEOPLE[1], f"@{PEOPLE[1]} noted {MARKER}", quote_of="gone"),              # rule 2
    ])
    two = {"people": [PEOPLE[0], PEOPLE[1], "Oswin"], "ai_members": [{"name": "Tallybot", "handle": "tallybot"}]}
    write_chat(tmp_path, "two", two, [
        row(1, 0, PEOPLE[0], "anyone know the release date?"),                                  # judge: unclear
        row(2, 1, PEOPLE[1], f"{PEOPLE[0]}, it is on the ninth"),                               # rule 5
    ])
    return tmp_path


def cli(*argv: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    profile.add_subparser(sub)
    return parser.parse_args(["profile", *argv])


def n(value: dict) -> int:
    return value["n"]


def test_counts_on_a_hand_built_folder(folder):
    p = profile.profile_chats(load_chats(folder))

    chats = p["chats"]
    assert (chats["chats"], chats["messages"]) == (2, 11)
    assert chats["written_by_people"] == {"n": 10, "share": round(10 / 11, 4)}
    assert chats["written_by_ai_members"] == {"n": 1, "share": round(1 / 11, 4)}
    assert chats["people_per_room"] == {"min": 2, "median": 2.5, "max": 3}
    assert chats["ai_members_per_room"] == {"min": 1, "median": 1.5, "max": 2}
    assert chats["rooms_with_default_member"] == {"n": 1, "share": 0.5}

    sig = p["signals"]
    assert sig["person_messages"] == 10
    assert n(sig["mentions_ai_member"]) == 2          # one @handle in the text, one structured
    assert n(sig["mentions_person_only"]) == 2        # one structured, one @name in the text
    assert n(sig["at_all"]) == 1
    assert sig["quote"] == {"n": 2, "share": 0.2}
    assert sig["quote_of_ai_message"] == {"n": 1, "share": 0.5}
    assert n(sig["quote_target_not_in_chat"]) == 1
    assert n(sig["open_runs"]) == 1
    assert n(sig["structured_mentions"]) == 3
    assert n(sig["mentions_parsed_from_text"]) == 7

    rules = p["rules"]
    assert {k: n(v) for k, v in rules["decided_by"].items()} == {
        "rule 1": 2, "rule 2": 2, "rule 3": 1, "rule 4": 1, "rule 5": 1, "needs judge": 3}
    assert list(rules["decided_by"]) == ["rule 1", "rule 2", "rule 3", "rule 4", "rule 5", "needs judge"]
    assert {k: n(v) for k, v in rules["needs_judge_by_context"].items()} == {
        "at_all": 1, "follow_up": 1, "unclear": 1}
    assert rules["settled_by_rules"] == {"n": 7, "share": 0.7}
    assert rules["needs_judge"] == {"n": 3, "share": 0.3}
    assert n(rules["not_routed"]) == 0


def test_timing_uses_the_config(folder):
    chats = load_chats(folder)
    timing = profile.profile_chats(chats)["timing"]
    assert timing["gaps"] == 9                          # 8 in the first chat, 1 in the second
    assert timing["median_gap_s"] == 1710
    assert timing["zero_or_repeated_gaps"]["n"] == 3          # three 30-minute gaps that follow a 30-minute gap
    assert timing["p90_gap_s"] == 1800
    assert timing["out_of_order"] == 0
    assert timing["looks_synthetic"] is False
    assert timing["inside_people_talking_gap"]["n"] == 3      # 30 s, 30 s and 60 s after the message before
    assert timing["inside_followup_window"]["n"] == 1         # 30 s after the AI message

    wide = profile.profile_chats(chats, RouterConfig(followup_window_s=3600, people_talking_gap_s=1800))
    assert wide["timing"]["inside_followup_window"]["n"] == 3
    assert wide["timing"]["inside_people_talking_gap"]["n"] == 8
    assert wide["config"]["followup_window_s"] == 3600

    # the config reaches the rules too: with a 10 s window the message 30 s after the AI reply is no follow-up
    narrow = profile.profile_chats(chats, RouterConfig(followup_window_s=10))
    assert {k: v["n"] for k, v in narrow["rules"]["needs_judge_by_context"].items()} == {"at_all": 1, "unclear": 2}


def test_report_holds_no_text_names_or_handles(folder, capsys):
    assert profile.run(cli(str(folder))) == 0
    text = capsys.readouterr().out
    assert profile.run(cli(str(folder), "--json")) == 0
    as_json = capsys.readouterr().out
    private = [MARKER, *PEOPLE, "Ingrid", "Oswin", "Quillon", "quillon", "Ledgerbot", "ledgerbot", "Tallybot",
               "u-17", "release date", "m9", "gone"]
    for output in (text, as_json):
        assert "Rule coverage" in output or '"rules"' in output
        for word in private:
            assert word not in output, word
    for chat in ("one", "two"):
        assert f'"{chat}"' not in as_json


def test_json_output_is_the_profile(folder, capsys):
    assert profile.run(cli(str(folder), "--json")) == 0
    data = json.loads(capsys.readouterr().out)
    assert data == json.loads(json.dumps(profile.profile_chats(load_chats(folder))))
    assert set(data) == {"config", "chats", "signals", "timing", "rules", "warnings"}


def test_text_output_is_stable_and_shows_shares(folder, capsys):
    assert profile.run(cli(str(folder))) == 0
    first = capsys.readouterr().out
    assert profile.run(cli(str(folder))) == 0
    assert capsys.readouterr().out == first
    assert first.index("Chats") < first.index("Signals") < first.index("Timing") < first.index("Rule coverage")
    assert first.index("Rule coverage") < first.index("Warnings")
    assert "written by people" in first and "10 (91%)" in first
    assert "settled by the rules, no model  7 (70%)" in first


def test_warnings_on_the_hand_built_folder(folder):
    warnings = profile.profile_chats(load_chats(folder))["warnings"]
    assert any("fewer than 100" in w for w in warnings)
    assert any("1 of 2 rooms have no default member" in w for w in warnings)
    assert not any("quote" in w and "No message" in w for w in warnings)
    assert not any("No chat has a message from an AI member" in w for w in warnings)
    assert not any("synthetic" in w for w in warnings)
    assert not any("structured mentions" in w for w in warnings)     # some messages carry them


def _chat(messages: list[Message], default: bool = True):
    room = Room(("Ingrid", "Bartholomew"), (AIMember("Quillon", "quillon", default=default),))
    return [("c", room, messages)]


def _steady(count: int, text: str = "hello", step_s: float = 60) -> list[Message]:
    t0 = datetime(2026, 11, 12, 9, 0)
    return [Message(f"m{i}", t0 + timedelta(seconds=step_s * i), ("Ingrid", "Bartholomew")[i % 2], False, text)
            for i in range(count)]


def test_each_warning_appears_only_when_true():
    p = profile.profile_chats(_chat(_steady(8, "@quillon hello"), default=False))
    joined = "\n".join(p["warnings"])
    assert "No message has a quote" in joined
    assert "No chat has a message from an AI member" in joined
    assert "Timestamps look synthetic" in joined and p["timing"]["looks_synthetic"] is True
    assert "Only 8 messages written by people" in joined
    assert "1 of 1 rooms have no default member" in joined
    assert "Every mention was read from the message text: does the host have structured mentions" in joined
    assert all(w.count(". ") == 0 for w in p["warnings"])          # one sentence each

    # irregular gaps, enough messages, no mention at all: only the quote and AI-message warnings are left
    t0 = datetime(2026, 11, 12, 9, 0)
    irregular = [Message(f"m{i}", t0 + timedelta(seconds=i * i * 7 + i), ("Ingrid", "Bartholomew")[i % 2], False, "ok")
                 for i in range(120)]
    quiet = profile.profile_chats(_chat(irregular))
    assert [w.split(":")[0] for w in quiet["warnings"]] == ["No message has a quote",
                                                            "No chat has a message from an AI member"]


def test_out_of_order_and_unroutable_messages_are_counted_not_raised():
    t0 = datetime(2026, 11, 12, 9, 0)
    msgs = [Message("a", t0, "Ingrid", False, "one"), Message("b", t0 - timedelta(minutes=5), "Ingrid", False, "two")]
    p = profile.profile_chats(_chat(msgs))
    assert p["timing"]["out_of_order"] == 1
    assert any("earlier than the message before" in w for w in p["warnings"])

    no_ai = [("c", Room(("Ingrid", "Bartholomew"), ()), _steady(3))]
    p = profile.profile_chats(no_ai)
    assert p["rules"]["not_routed"]["n"] == 3 and p["rules"]["not_routed_by_error"] == {"ValueError": 3}
    assert any("could not be routed" in w for w in p["warnings"])
    assert "Ingrid" not in json.dumps(p)


def test_empty_input():
    p = profile.profile_chats([])
    assert p["chats"]["chats"] == 0 and p["chats"]["written_by_people"] == {"n": 0, "share": None}
    assert p["timing"]["median_gap_s"] is None
    assert "–" in profile.render(p)


def test_config_json_option(folder, capsys):
    args = cli(str(folder), "--json", "--config-json", '{"followup_window_s": 3600, "at_all_handles": ["team"]}')
    assert args.config_json == RouterConfig(followup_window_s=3600, at_all_handles=frozenset({"team"}))
    assert profile.run(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["config"]["followup_window_s"] == 3600 and data["config"]["at_all_handles_count"] == 1
    assert "team" not in json.dumps(data["config"])

    for bad in ("[1]", "not json", '{"no_such_field": 1}', '{"followup_window_s": 0}', '{"exchange_lookback": "6"}'):
        with pytest.raises(SystemExit):
            cli(str(folder), "--config-json", bad)
    capsys.readouterr()


def test_profile_chats_rejects_a_bad_config(folder):
    with pytest.raises(ValueError):
        profile.profile_chats(load_chats(folder), RouterConfig(followup_window_s=-1))


def test_missing_or_broken_folder_returns_2(tmp_path, capsys):
    assert profile.run(cli(str(tmp_path / "nowhere"))) == 2
    assert profile.run(cli(str(tmp_path))) == 2                      # a folder without chats
    (tmp_path / "x.room.json").write_text('{"people": [], "ai_members": []}', encoding="utf-8")
    assert profile.run(cli(str(tmp_path))) == 2                      # the room's .jsonl is missing
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err.count("✗") == 3


@pytest.mark.parametrize("change, where, what", [
    (lambda r: r.pop("ts"), "chat 'one', message 'm2'", "missing key 'ts'"),
    (lambda r: r.update(ts="yesterday"), "chat 'one', message 'm2'", "yesterday"),
    (lambda r: r.pop("id"), "chat 'one', line 2", "missing key 'id'"),
    (lambda r: r.update(mentions=["x"]), "chat 'one', message 'm2'", '"mentions" must be an object'),
    (lambda r: r.update(text=5), "chat 'one', message 'm2'", '"text" must be a string, not int'),
    (lambda r: r.update(text=None), "chat 'one', message 'm2'", '"text" must be a string, not NoneType'),
])
def test_an_unreadable_message_line_names_the_chat_and_the_message(folder, capsys, change, where, what):
    path = folder / "one.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    change(rows[1])
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    assert profile.run(cli(str(folder))) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err.count("✗") == 1 and captured.err.count("chat 'one'") == 1
    assert where in captured.err and what in captured.err
    assert MARKER not in captured.err                                # no message text in the line
    assert "Traceback" not in captured.err


@pytest.mark.parametrize("change, where, what", [
    (lambda r: r.pop("ts"), "chat 'one', message 'm2'", "missing key 'ts'"),
    (lambda r: r.pop("id"), "chat 'one', line 2", "missing key 'id'"),
    (lambda r: r.update(text=5), "chat 'one', message 'm2'", '"text" must be a string, not int'),
])
def test_the_replay_tool_gives_the_same_line_for_an_unreadable_message(folder, capsys, change, where, what):
    from participation_router import replay
    path = folder / "one.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    change(rows[1])
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    for target in (folder / "one", folder):                          # the one chat, and the folder it is in
        assert replay.main([str(target)]) == 2
        captured = capsys.readouterr()
        assert captured.out == "" and captured.err.count("\n") == 1 and captured.err.startswith("✗ could not read")
        assert where in captured.err and what in captured.err
        assert MARKER not in captured.err and "Traceback" not in captured.err


def test_the_replay_tool_names_a_room_file_it_cannot_read(folder, capsys):
    from participation_router import replay
    (folder / "one.room.json").write_text('{"people": []}', encoding="utf-8")
    assert replay.main([str(folder / "one")]) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "chat 'one', room file: KeyError: missing key 'ai_members'" in captured.err


def test_the_replay_table_widens_for_long_or_several_responders(tmp_path, capsys):
    from participation_router import replay
    long_name = "Quarterly Reporting Assistant"                      # 29 characters: wider than the old column
    room = {"people": PEOPLE, "ai_members": [{"name": long_name, "handle": "reports", "default": True},
                                             {"name": "Ledgerbot", "handle": "ledgerbot"}]}
    write_chat(tmp_path, "wide", room, [
        row(1, 0, PEOPLE[0], "@reports @ledgerbot compare the totals",
            expect=[long_name, "Ledgerbot"], expect_rule="rule 1"),
        row(2, 30, PEOPLE[1], f"@{PEOPLE[0]} lunch?", expect=[], expect_rule="rule 2"),
    ])
    assert replay.main([str(tmp_path / "wide")]) == 0
    header, first, second = capsys.readouterr().out.splitlines()[:3]
    both = f"{long_name},Ledgerbot"
    assert first.count(both) == 2
    for column in ("decision", "rule", "expected", "ok"):
        at = header.index(column)
        assert header[at - 1] == first[at - 1] == second[at - 1] == " "       # every column starts at one place
    assert first.index("rule 1") == second.index("rule 2") == header.index("rule")
    assert first.index("OK") == second.index("OK") == header.index("ok")


def test_an_unreadable_file_names_the_chat_and_the_file(folder, capsys):
    (folder / "one.jsonl").write_text('{"id": "m1", "ts"\n', encoding="utf-8")
    assert profile.run(cli(str(folder))) == 2
    assert "chat 'one', line 1: JSONDecodeError" in capsys.readouterr().err
    (folder / "one.jsonl").unlink()
    assert profile.run(cli(str(folder))) == 2
    assert "chat 'one', message file: FileNotFoundError" in capsys.readouterr().err
    (folder / "one.room.json").write_text('{"people": []}', encoding="utf-8")
    assert profile.run(cli(str(folder))) == 2
    assert "chat 'one', room file: KeyError: missing key 'ai_members'" in capsys.readouterr().err


def test_runs_on_the_repository_chats(capsys):
    assert profile.run(cli(str(CHATS))) == 0
    text = capsys.readouterr().out
    assert "Rule coverage" in text and "Warnings" in text
    p = profile.profile_chats(load_chats(CHATS))
    rules = p["rules"]
    assert p["chats"]["chats"] == len(list(CHATS.glob("*.room.json")))
    assert rules["settled_by_rules"]["n"] + rules["needs_judge"]["n"] == rules["person_messages"] > 0
    assert sum(v["n"] for v in rules["needs_judge_by_context"].values()) == rules["needs_judge"]["n"]
    for name in ("Maya", "Assistant"):
        assert name not in text
