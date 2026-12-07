"""What an integration gets wrong without an error, and where the tools now say so: a mention entry
that matches nobody, a chat with no AI member, labels that do not belong to the chats, a model key
that is not set. No test here calls a model or the network."""

import asyncio
from datetime import datetime, timedelta
import json
from pathlib import Path
import shutil

import pytest

from participation_router import (
    AIMember,
    Mentions,
    Message,
    Room,
    RouterConfig,
    decide,
    llm,
    replay,
    routers,
    scoring,
)
from participation_router.benchmark import check_chat, main
from participation_router.profile import config_from_json, profile_chats, render
from participation_router.router import message_mentions, unmatched_ai_mentions, validate_input

ROOT = Path(__file__).resolve().parents[1]
CHATS = ROOT / "chats"
PRACTICE_LABELS = ROOT / "benchmark" / "practice" / "labels.jsonl"
T0 = datetime(2026, 3, 2, 9, 0, 0)

ROOM = Room(people=("Maya Chen", "Tom"), ai_members=(
    AIMember("Assistant", "assistant", "general help", default=True),
    AIMember("Analyst", "analyst", "numbers", ref="@bot-7:example"),
    AIMember("Helper", "helper", "drafts", ref="901"),
))


def msg(mid, seconds, sender, text, ai=False, **kw):
    return Message(id=mid, ts=T0 + timedelta(seconds=seconds), sender=sender, sender_is_ai=ai, text=text, **kw)


# ---------------------------------------------------------------- Mentions.ai entries

@pytest.mark.parametrize("entry, member", [
    ("analyst", "Analyst"),
    ("@analyst", "Analyst"),            # a host that passes the handle with its "@"
    ("＠Analyst", "Analyst"),
    ("@bot-7:example", "Analyst"),      # a ref that itself starts with "@" matches as written
    ("901", "Helper"),
    ("@901", "Helper"),
])
def test_an_ai_mention_with_a_leading_at_sign_still_finds_its_member(entry, member):
    m = msg("m1", 0, "Tom", "can you look at this?", mentions=Mentions(ai=(entry,)))
    assert message_mentions(m, ROOM).ai == (member,)
    assert unmatched_ai_mentions(m, ROOM) == ()
    d = decide(m, ROOM, [])
    assert (d.decided_by, d.responders) == ("rule 1", [member])


def test_unmatched_ai_mentions_lists_the_entries_that_are_ignored():
    m = msg("m1", 0, "Tom", "can you look at this?", mentions=Mentions(ai=("Analyst", "U-404", "@ghost")))
    assert unmatched_ai_mentions(m, ROOM) == ("U-404", "@ghost")
    assert message_mentions(m, ROOM).ai == ("Analyst",)
    assert unmatched_ai_mentions(msg("m2", 0, "Tom", "@ghost hi"), ROOM) == ()     # no host mentions: nothing to match


@pytest.mark.parametrize("handles", [{"@team"}, {"team", "＠all"}, {""}, {"  "}])
def test_an_at_all_word_with_an_at_sign_or_empty_is_refused(handles):
    config = RouterConfig(at_all_handles=frozenset(handles))
    with pytest.raises(ValueError, match="at_all_handles"):
        validate_input(msg("m1", 0, "Tom", "@team standup moved"), ROOM, [], config=config)
    with pytest.raises(ValueError, match="at_all_handles"):
        decide(msg("m1", 0, "Tom", "@team standup moved"), ROOM, [], config=config)


def test_an_at_all_word_without_the_at_sign_works_in_any_case():
    config = RouterConfig(at_all_handles=frozenset({"TEAM"}))
    d = decide(msg("m1", 0, "Tom", "@team standup moved"), ROOM, [], config=config)
    assert d.signals["at_all"] is True and d.signals["judge_context"] == ["at_all"]
    with pytest.raises(Exception, match="at_all_handles"):       # the profile option refuses the same input
        config_from_json('{"at_all_handles": ["@team"]}')


def test_host_mentions_turn_off_text_mentions_but_not_names_used_as_an_address():
    """What the docs say `Message.mentions` replaces: the @handle reading of rule 1, rule 2 and @all.
    A name used as an address is still read from the text."""
    empty = Mentions()
    # rule 1, rule 2 and @all no longer come from the text
    assert decide(msg("a", 0, "Tom", "@analyst total?", mentions=empty), ROOM, []).decided_by != "rule 1"
    assert decide(msg("b", 0, "Tom", "@maya ping", mentions=empty), ROOM, []).decided_by != "rule 2"
    assert decide(msg("c", 0, "Tom", "@all standup moved", mentions=empty), ROOM, []).signals["at_all"] is False
    # rule 5 still reads "@Maya" as addressing that person while two people are talking
    history = [msg("h1", 0, "Maya Chen", "pushed the fix", mentions=empty)]
    d = decide(msg("d", 30, "Tom", "@Maya did you push the second one", mentions=empty), ROOM, history)
    assert d.decided_by == "rule 5"
    # the quote hand-over still reads "@helper": the quote of Analyst's message does not settle it
    history = [msg("q1", 0, "Tom", "total?", mentions=Mentions(ai=("Analyst",))),
               msg("q2", 5, "Analyst", "The total is 40.", ai=True, mentions=empty)]
    handed = decide(msg("e", 900, "Tom", "@helper tighten this", quote_of="q2", mentions=empty), ROOM, history)
    kept = decide(msg("f", 900, "Tom", "tighten this", quote_of="q2", mentions=empty), ROOM, history)
    assert handed.decided_by == "needs judge" and handed.signals["quote_handed_on"]
    assert (kept.decided_by, kept.responders) == ("rule 3", ["Analyst"])


# ---------------------------------------------------------------- chat files

def write_chat(folder: Path, stem: str, room: dict, rows: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stem}.room.json").write_text(json.dumps(room), encoding="utf-8")
    (folder / f"{stem}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


ROOM_FILE = {"people": ["Dara", "Eli"],
             "ai_members": [{"name": "Scribe", "handle": "scribe", "description": "notes", "default": True,
                             "ref": "901"}]}
ROWS = [{"id": "1", "ts": "2026-03-02T09:00:00", "sender": "Dara", "text": "notes please",
         "mentions": {"ai": ["901"], "people": [], "everyone": False}},
        {"id": "2", "ts": "2026-03-02T09:00:30", "sender": "Scribe", "sender_is_ai": True, "text": "Here."},
        {"id": "3", "ts": "2026-03-02T09:30:00", "sender": "Eli", "text": "lunch?",
         "mentions": {"ai": [], "people": [], "everyone": False}}]
NO_AI_ROOM = {"people": ["Dara", "Eli"], "ai_members": []}
NO_AI_ROWS = [{"id": "1", "ts": "2026-03-02T09:00:00", "sender": "Dara", "text": "hello"}]


def test_a_ref_in_the_room_file_makes_a_ref_mention_work_from_files(tmp_path):
    write_chat(tmp_path, "c", ROOM_FILE, ROWS)
    (_, room, messages), = scoring.load_chats(tmp_path)
    assert room.ai_members[0].ref == "901"
    assert decide(messages[0], room, []).decided_by == "rule 1"
    profile = profile_chats(scoring.load_chats(tmp_path))
    assert profile["signals"]["structured_ai_entry_unmatched"]["n"] == 0
    assert not any("matches no AI member" in w for w in profile["warnings"])


def test_profile_counts_and_warns_about_ai_mentions_that_match_nobody(tmp_path):
    room = {**ROOM_FILE, "ai_members": [{k: v for k, v in ROOM_FILE["ai_members"][0].items() if k != "ref"}]}
    write_chat(tmp_path, "c", room, ROWS)
    chats = scoring.load_chats(tmp_path)
    assert decide(chats[0][2][0], chats[0][1], []).decided_by != "rule 1"       # the mention is lost, silently
    profile = profile_chats(chats)
    assert profile["signals"]["structured_mentions"]["n"] == 2                  # this alone looks healthy
    assert profile["signals"]["mentions_ai_member"]["n"] == 0
    assert profile["signals"]["structured_ai_entry_unmatched"] == {"n": 1, "share": 0.5}
    [warning] = [w for w in profile["warnings"] if "matches no AI member" in w]
    assert warning.startswith("1 messages carry a structured mention")
    text = render(profile)
    assert "of those, an AI entry matches no AI member" in text
    for private in ("Dara", "Scribe", "901", "notes please"):
        assert private not in text and private not in json.dumps(profile)


def test_check_accepts_a_mentions_field_and_checks_its_shape():
    room = {"people": ["Dara", "Eli"],
            "ai_members": [{"name": "Scribe", "handle": "scribe", "description": "notes", "default": True}]}
    errs, people = check_chat(room, ROWS, "c")
    assert errs == [] and people == ["1", "3"]
    bad = [{**ROWS[0], "mentions": {"ai": "Scribe"}}, {**ROWS[2], "mentions": {"who": []}}]
    errs, _ = check_chat(room, bad, "c")
    assert len(errs) == 2 and '"mentions"."ai" must be a list of strings' in errs[0] and "unknown key" in errs[1]
    errs, _ = check_chat(room, [{**ROWS[0], "answer": "Scribe"}], "c")
    assert len(errs) == 1 and "unknown fields ['answer']" in errs[0]


def test_replay_reads_a_chat_whose_name_holds_a_dot(tmp_path, capsys):
    write_chat(tmp_path, "proj.alpha", ROOM_FILE, ROWS)
    assert replay.chat_files(tmp_path / "proj.alpha") == (tmp_path / "proj.alpha.room.json",
                                                         tmp_path / "proj.alpha.jsonl")
    assert replay.main([str(tmp_path)]) == 0
    assert replay.main([str(tmp_path / "proj.alpha")]) == 0
    captured = capsys.readouterr()
    assert captured.err == "" and "Scribe" in captured.out
    assert replay.main([str(tmp_path / "proj.beta")]) == 2
    assert "proj.beta.room.json not found" in capsys.readouterr().err


def test_replay_table_fits_a_long_sender_name(tmp_path, capsys):
    room = {"people": ["Bartholomew Halvorsen", "Eli"], "ai_members": ROOM_FILE["ai_members"]}
    rows = [{"id": "1", "ts": "2026-03-02T09:00:00", "sender": "Bartholomew Halvorsen", "text": "@scribe notes please",
             "expect": ["Scribe"], "expect_rule": "rule 1"},
            {"id": "2", "ts": "2026-03-02T09:00:30", "sender": "Scribe", "sender_is_ai": True, "text": "Here."},
            {"id": "3", "ts": "2026-03-02T09:30:00", "sender": "Eli", "text": "@Bartholomew lunch?",
             "expect": [], "expect_rule": "rule 2"}]
    write_chat(tmp_path, "c", room, rows)
    assert replay.main([str(tmp_path / "c")]) == 0
    header, first, second = capsys.readouterr().out.splitlines()[:3]
    assert header.index("decision") == first.index("Scribe") == second.index("nobody")
    assert header.index("rule") == first.index("rule 1") == second.index("rule 2")


def test_replay_says_so_when_no_message_has_an_expected_answer(tmp_path, capsys):
    write_chat(tmp_path, "c", ROOM_FILE, ROWS)
    assert replay.main([str(tmp_path / "c")]) == 0
    out = capsys.readouterr().out
    assert "0/0" not in out
    assert out.rstrip().endswith("2 messages routed. None carries an expected answer (`expect`), "
                                 "so nothing was checked.")


# ---------------------------------------------------------------- a chat with no AI member

@pytest.fixture
def with_no_ai_chat(tmp_path):
    folder = tmp_path / "chats"
    write_chat(folder, "c", ROOM_FILE, ROWS)
    write_chat(folder, "people-only", NO_AI_ROOM, NO_AI_ROWS)
    labels = tmp_path / "labels.jsonl"
    labels.write_text("".join(json.dumps({"chat": c, "id": i, "answer": {"kind": "nobody", "members": []}}) + "\n"
                              for c, i in (("c", "1"), ("c", "3"), ("people-only", "1"))), encoding="utf-8")
    return folder, labels


def test_replay_names_the_chat_with_no_ai_member(with_no_ai_chat, capsys):
    folder, _ = with_no_ai_chat
    assert replay.main([str(folder)]) == 2
    captured = capsys.readouterr()
    assert "people-only.room.json: the room has no AI members" in captured.err
    assert captured.out == ""                                    # checked before any chat is replayed


def test_page_and_run_name_the_chat_with_no_ai_member(with_no_ai_chat, tmp_path, capsys):
    folder, labels = with_no_ai_chat
    page = tmp_path / "label.html"
    assert main(["page", str(page), "--chats", str(folder), "--lang", "en"]) == 2
    assert "people-only.room.json: the room has no AI members" in capsys.readouterr().err
    assert not page.exists()                                     # nobody is asked to label those messages
    assert main(["run", "--chats", str(folder), "--labels", str(labels)]) == 2
    out = capsys.readouterr().out
    assert "people-only.room.json: the room has no AI members" in out and "| Router |" not in out
    # without that chat, the same labels file still scores: its extra label is counted, not fatal
    (folder / "people-only.room.json").unlink()
    (folder / "people-only.jsonl").unlink()
    assert main(["run", "--chats", str(folder), "--labels", str(labels)]) == 0
    out = capsys.readouterr().out
    assert "\n2 scored messages.\n" in out
    assert "- 1 of the 3 labels name a message that is not in the chats" in out


# ---------------------------------------------------------------- labels that do not belong to the chats

def _labels(tmp_path, change) -> Path:
    rows = [json.loads(line) for line in PRACTICE_LABELS.read_text(encoding="utf-8").split("\n") if line.strip()]
    out = tmp_path / "labels.jsonl"
    out.write_text("".join(json.dumps(change(n, row), ensure_ascii=False) + "\n" for n, row in enumerate(rows)),
                   encoding="utf-8")
    return out


def test_run_refuses_labels_that_match_no_message(tmp_path, capsys):
    renamed = _labels(tmp_path, lambda n, row: {**row, "chat": "c-" + row["chat"]})
    assert main(["run", "--chats", str(CHATS), "--labels", str(renamed)]) == 2
    out = capsys.readouterr().out
    assert "none of the" in out and "names a message a person wrote" in out
    assert "| Router |" not in out and "0%" not in out


def test_run_refuses_labels_whose_ids_are_of_another_type(tmp_path, capsys):
    numeric = tmp_path / "chats"
    rows = [{**row, "id": n} for n, row in enumerate(ROWS, 1)]
    write_chat(numeric, "c", ROOM_FILE, [{k: v for k, v in r.items() if k != "mentions"} for r in rows])
    labels = tmp_path / "l.jsonl"
    labels.write_text("".join(json.dumps({"chat": "c", "id": i, "answer": {"kind": "nobody", "members": []}}) + "\n"
                              for i in ("1", "3")), encoding="utf-8")
    assert main(["run", "--chats", str(numeric), "--labels", str(labels)]) == 2
    assert "are different ids" in capsys.readouterr().out


def test_run_scores_only_the_labels_that_match_and_says_how_many_did_not(tmp_path, capsys):
    total = len(scoring.load_labels(PRACTICE_LABELS))
    some = _labels(tmp_path, lambda n, row: {**row, "id": "zz-" + str(row["id"])} if n < 3 else row)
    assert main(["run", "--chats", str(CHATS), "--labels", str(some), "--out", str(tmp_path / "out")]) == 0
    out = capsys.readouterr().out
    assert f"\n{total - 3} scored messages.\n" in out
    unlabelled = sum(not m.sender_is_ai for _, _, msgs in scoring.load_chats(CHATS) for m in msgs) - (total - 3)
    assert (f"- 3 of the {total} labels name a message that is not in the chats (another chat name or id?) and are "
            f"not scored; {unlabelled} messages written by people have no scored label.") in out
    assert "- 3 of the" in (tmp_path / "out" / "results.md").read_text(encoding="utf-8")
    silent = next(x for x in out.splitlines() if x.startswith("- always silent is right on"))
    assert silent.endswith(f"of {total - 3} messages.")
    # the unchanged labels file prints neither line
    assert main(["run", "--chats", str(CHATS), "--labels", str(PRACTICE_LABELS)]) == 0
    out = capsys.readouterr().out
    assert f"\n{total} scored messages.\n" in out and "name a message that is not in the chats" not in out


# ---------------------------------------------------------------- a model key that is not set, and other errors

RUN = ["run", "--chats", str(CHATS), "--labels", str(PRACTICE_LABELS), "--no-baselines", "--runs", "1"]


@pytest.mark.parametrize("option, spec, env", [
    ("--plain", "openai:some-model", "OPENAI_API_KEY"),
    ("--judge", "openai:some-model", "OPENAI_API_KEY"),
    ("--judge", "siliconflow", "SILICONFLOW_API_KEY"),
    ("--plain", "anthropic:some-model", "ANTHROPIC_API_KEY"),
    ("--judge", "decision:some-model", "OPENROUTER_API_KEY"),
])
def test_run_refuses_to_start_without_the_model_key(option, spec, env, monkeypatch, capsys):
    monkeypatch.delenv(env, raising=False)
    monkeypatch.setattr(llm, "_post", lambda *a, **k: pytest.fail("a request was sent"))
    assert main([*RUN, option, spec]) == 2
    out = capsys.readouterr().out
    assert f"{option} {spec}: the environment variable {env} is not set" in out
    assert "| Router |" not in out


def test_a_call_to_a_local_server_needs_no_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert llm.decision_call_from_spec("decision:m@http://localhost:1/v1").requires_env is None
    assert llm.decision_call_from_spec("decision:m").requires_env == "OPENROUTER_API_KEY"
    assert llm.side_call_from_spec("openai:m").requires_env == "OPENAI_API_KEY"
    assert llm.openai_side_call("m", base_url="http://localhost:1/v1", api_key_env=None).requires_env is None
    assert llm.anthropic_side_call(client=object()).requires_env is None


def test_run_lists_error_reasons_under_the_table_and_in_the_saved_files(tmp_path, monkeypatch, capsys):
    async def failing(prompt, *, max_tokens, purpose, module, tier, timeout):
        return None, "http_401"

    monkeypatch.setattr(llm, "side_call_from_spec", lambda spec: failing)
    out_dir, saved = tmp_path / "out", tmp_path / "r.json"
    assert main([*RUN, "--runs", "2", "--plain", "openai:m", "--out", str(out_dir), "--save", str(saved)]) == 0
    n = len(scoring.load_labels(PRACTICE_LABELS))
    line = (f"- plain prompt (openai:m): {2 * n} of {2 * n} decisions were errors, by reason: "
            f"plain:http_401 ×{2 * n}. An error is not a decision and is never counted as right.")
    assert line in capsys.readouterr().out
    assert line in (out_dir / "results.md").read_text(encoding="utf-8")
    rows = [json.loads(x) for x in (out_dir / "details.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows and all(row["errors"] == ["error:plain:http_401"] * 2 for row in rows)
    [loaded] = scoring.load_results(saved)
    assert loaded.error_reasons() == {"plain:http_401": 2 * n}
    assert line in scoring.report([loaded], scoring.load_labels(PRACTICE_LABELS), "t")


def test_a_router_without_errors_adds_no_error_line_and_no_errors_key(tmp_path):
    chats, labels = scoring.load_chats(CHATS), scoring.load_labels(PRACTICE_LABELS)
    results = asyncio.run(scoring.run_routers(chats, labels, routers.fixed_routers(), 1))
    assert "decisions were errors" not in scoring.report(results, labels, "t")
    assert all("errors" not in row for row in scoring.details(results, labels))
    scoring.save_results(results, tmp_path / "r.json")
    assert all("errors" not in row for row in json.loads((tmp_path / "r.json").read_text(encoding="utf-8")))


def test_the_practice_chats_copy_runs_from_a_folder_with_a_dotted_name(tmp_path):
    folder = tmp_path / "chats.v2"
    shutil.copytree(CHATS, folder)
    assert replay.main([str(folder)]) == 0
