"""examples/adapter_template.py: the chat files it writes load with the library's own loader, and the
host's structured mention, not an "@" in the text, is what settles rule 1."""

from dataclasses import replace
import importlib.util
from pathlib import Path

import pytest

from participation_router import Mentions, decide, scoring
from participation_router.replay import load_room

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "adapter_template.py"
CHAT = "launch-planning"


@pytest.fixture(scope="module")
def template():
    spec = importlib.util.spec_from_file_location("adapter_template_example", EXAMPLE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def chat(template, tmp_path):
    """The template run into a folder, read back with the loader `room-benchmark` uses."""
    assert template.main([str(tmp_path)]) == 0
    (name, room, messages), = scoring.load_chats(tmp_path)
    assert name == CHAT
    return room, messages


def decisions(room, messages):
    out, history = {}, []
    for msg in messages:
        if not msg.sender_is_ai:
            out[msg.id] = decide(msg, room, history)
        history.append(msg)
    return out


def test_the_files_load_with_the_library_loader(template, tmp_path, chat):
    room, messages = chat
    assert sorted(p.name for p in tmp_path.iterdir()) == [f"{CHAT}.jsonl", f"{CHAT}.room.json"]
    assert room == load_room(tmp_path / f"{CHAT}.room.json")
    assert room.people == ("Ines Okafor", "Jonas Weller", "Rin Takeda")
    assert [(m.name, m.handle, m.default) for m in room.ai_members] == [("Helper", "helper", True),
                                                                         ("Ledger", "ledger", False)]
    # a row that is not a chat message (a join) is left out; every other row is there, in time order
    assert [m.id for m in messages] == [str(n) for n in range(1001, 1014)]
    assert [m.ts for m in messages] == sorted(m.ts for m in messages)
    assert all(m.ts.tzinfo is not None for m in messages)
    assert all(m.mentions is not None for m in messages)
    assert {m.sender for m in messages if m.sender_is_ai} == {"Helper", "Ledger"}


def test_what_is_written_is_what_the_template_built(template, chat):
    room, messages = chat
    [(name, host_chat)] = template.fetch_chats()
    built_room, built = template.convert(host_chat)
    assert name == CHAT and messages == built
    assert room == built_room                      # refs included: the room file carries them
    assert [m.ref for m in room.ai_members] == ["B1", "B2"]


# A product whose export has nothing in common with the template's invented one: other key names,
# epoch milliseconds, numeric ids, no runs list.
OTHER_EXPORT = [
    {"channel_id": 77, "participants": [("p1", "Dara", None), ("a1", "Scribe", "scribe")],
     "events": [{"eid": 2, "who": "a1", "at_ms": 1_772_442_030_000, "body": "Here it is."},
                {"eid": 1, "who": "p1", "at_ms": 1_772_442_000_000, "body": "notes please", "tags": ["a1"]}]},
    {"channel_id": "proj.alpha/ops", "participants": [("p1", "Dara", None), ("p2", "Eli", None)],
     "events": [{"eid": 3, "who": "p1", "at_ms": 1_772_442_000_000, "body": "lunch?"}]},
]


def test_replacing_the_three_functions_is_enough_for_another_export_shape(template, tmp_path, monkeypatch, capsys):
    from datetime import datetime, timezone

    from participation_router import AIMember, Message, Room

    def to_room(chat):
        return Room(people=tuple(n for _, n, handle in chat["participants"] if handle is None),
                    ai_members=tuple(AIMember(n, handle, ref=uid) for uid, n, handle in chat["participants"] if handle))

    def to_messages(chat, room):
        names = {uid: (n, handle is not None) for uid, n, handle in chat["participants"]}
        return [Message(id=str(e["eid"]), ts=datetime.fromtimestamp(e["at_ms"] / 1000, tz=timezone.utc),
                        sender=names[e["who"]][0], sender_is_ai=names[e["who"]][1], text=e["body"],
                        mentions=Mentions(ai=tuple(e.get("tags", ())))) for e in chat["events"]]

    monkeypatch.setattr(template, "fetch_chats", lambda: [(c["channel_id"], c) for c in OTHER_EXPORT])
    monkeypatch.setattr(template, "to_room", to_room)
    monkeypatch.setattr(template, "to_messages", to_messages)
    assert template.main([str(tmp_path), "--demo"]) == 0
    out = capsys.readouterr().out
    assert "1 chats without an AI member were left out" in out       # nobody to route to there
    assert "  → Scribe" in out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["77.jsonl", "77.room.json"]
    (name, room, messages), = scoring.load_chats(tmp_path)
    assert [m.id for m in messages] == ["1", "2"]                    # sorted by time
    # the mention was given as the host's id: the room file carries the ref, so it still settles rule 1
    assert messages[0].mentions == Mentions(ai=("a1",)) and room.ai_members[0].ref == "a1"
    d = decide(messages[0], room, [])
    assert (d.decided_by, d.responders) == ("rule 1", ["Scribe"])


def test_a_chat_name_becomes_a_safe_file_name(template):
    assert template.file_stem("proj.alpha/ops") == "proj.alpha_ops"
    assert template.file_stem(77) == "77"
    assert template.file_stem("../..") == "_"


@pytest.mark.parametrize("second", ["ops/eu", "OPS eu"])
def test_two_chats_with_one_file_name_stop_the_export(template, tmp_path, monkeypatch, capsys, second):
    [(_, chat)] = template.fetch_chats()
    monkeypatch.setattr(template, "fetch_chats", lambda: [("ops eu", chat), (second, chat)])
    with pytest.raises(ValueError, match="same files") as err:
        template.export(tmp_path / "direct")
    assert "'ops eu'" in str(err.value) and repr(second) in str(err.value)
    assert isinstance(err.value, template.SameFileName)
    assert not (tmp_path / "direct").exists()                        # stopped before the first file
    assert template.main([str(tmp_path / "cli")]) == 2
    out = capsys.readouterr().out
    assert out.startswith("✗ two chats would be written to the same files") and "next:" not in out
    assert not (tmp_path / "cli").exists()


def test_the_message_names_the_file_name_each_chat_gives(template, monkeypatch, tmp_path):
    [(_, chat)] = template.fetch_chats()
    monkeypatch.setattr(template, "fetch_chats", lambda: [("ops eu", chat), ("ops/eu", chat)])
    with pytest.raises(template.SameFileName, match="'ops eu' and 'ops/eu' both give the file name 'ops_eu'"):
        template.export(tmp_path)
    monkeypatch.setattr(template, "fetch_chats", lambda: [("ops eu", chat), ("OPS eu", chat)])
    with pytest.raises(template.SameFileName,
                       match="'ops eu' gives the file name 'ops_eu' and 'OPS eu' gives 'OPS_eu'"):
        template.export(tmp_path)


def test_a_collision_after_other_chats_leaves_an_existing_folder_empty(template, tmp_path, monkeypatch):
    [(_, chat)] = template.fetch_chats()
    monkeypatch.setattr(template, "fetch_chats", lambda: [("first", chat), ("ops eu", chat), ("ops/eu", chat)])
    with pytest.raises(template.SameFileName):
        template.export(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_an_error_in_the_mapping_code_is_not_reduced_to_one_line(template, tmp_path, monkeypatch, capsys):
    """A ValueError from the user's own functions (here a timestamp that is not ISO 8601) is a fault to
    find with its traceback, not a file-name collision."""
    [(name, chat)] = template.fetch_chats()
    broken = {**chat, "messages": [*chat["messages"][:-1], {**chat["messages"][-1], "ts": "yesterday at noon"}]}
    monkeypatch.setattr(template, "fetch_chats", lambda: [(name, broken)])
    with pytest.raises(ValueError, match="isoformat") as err:
        template.main([str(tmp_path / "out")])
    assert not isinstance(err.value, template.SameFileName)
    assert capsys.readouterr().out == ""
    assert not (tmp_path / "out").exists()


def test_the_requester_answering_a_person_during_a_run_goes_to_the_agent(template):
    """The pitfall the template's comment and docs/ADAPTING.md describe: with open runs listed for the
    requester, rule 4 takes every message the requester writes during the run."""
    [(_, chat)] = template.fetch_chats()
    chat = {**chat, "messages": [*chat["messages"],
                                 {"id": "2001", "user": "U2", "ts": "2026-03-02T09:32:00Z", "text": "Ines, call at 3?"},
                                 {"id": "2002", "user": "U1", "ts": "2026-03-02T09:32:20Z", "text": "yes"}]}
    room, messages = template.convert(chat)
    answer = decisions(room, messages)["2002"]
    assert (answer.decided_by, answer.responders) == ("rule 4", ["Helper"])


def test_a_structured_mention_settles_rule_1_with_no_at_sign_in_the_text(chat):
    room, messages = chat
    first = messages[0]
    assert "@" not in first.text and "ledger" not in first.text.lower()
    assert first.mentions == Mentions(ai=("Ledger",))
    d = decide(first, room, [])
    assert (d.decided_by, d.responders) == ("rule 1", ["Ledger"])
    # the same words without the host's mention are not rule 1: the mention is what decided
    for without in (replace(first, mentions=None), replace(first, mentions=Mentions())):
        assert decide(without, room, []).decided_by != "rule 1"


def test_each_host_signal_reaches_the_rule_that_reads_it(chat):
    room, messages = chat
    by_id = {m.id: m for m in messages}
    got = {mid: (d.decided_by, d.responders) for mid, d in decisions(room, messages).items()}
    assert got == {
        "1001": ("rule 1", ["Ledger"]),      # a mention entity of an AI member
        "1003": ("needs judge", []),         # a follow-up in a thread: no quote, so the judge is asked
        "1005": ("rule 2", []),              # a mention entity of a person
        "1006": ("rule 5", []),              # that person answers
        "1007": ("rule 3", ["Ledger"]),      # a reply to one message becomes quote_of
        "1009": ("rule 1", ["Helper"]),
        "1010": ("rule 4", ["Helper"]),      # the asker writes while the agent it asked is working
        "1011": ("needs judge", []),         # someone else writes during that run: not swept into it
        "1013": ("needs judge", []),         # a mention of everyone
    }
    assert by_id["1003"].quote_of is None and by_id["1007"].quote_of == "1002"
    assert by_id["1010"].open_runs == ("Helper",) and by_id["1011"].open_runs == ()
    assert by_id["1010"].attachments == ("q1_template.docx",)
    assert by_id["1013"].mentions.everyone is True
    assert by_id["1005"].text.startswith("@Rin Takeda ")     # the mention token is shown as the name


def test_demo_prints_one_decision_per_person_message(template, capsys):
    assert template.main(["--demo"]) == 0
    out = capsys.readouterr().out.splitlines()
    arrows = [line for line in out if line.startswith("  → ")]
    assert len(arrows) == 9
    assert arrows[0].split()[1:4] == ["Ledger", "rule", "1"]


def test_no_arguments_is_a_usage_error(template, capsys):
    with pytest.raises(SystemExit) as stop:
        template.main([])
    assert stop.value.code == 2
    assert "--demo" in capsys.readouterr().err
