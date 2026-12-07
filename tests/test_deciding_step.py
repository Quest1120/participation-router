"""Results by deciding step: which rule, or the judge, decided each scored message, and how those went."""

from __future__ import annotations

import asyncio
import json

import pytest

from participation_router import routers, scoring
from participation_router.benchmark import main

ROOM = {"people": ["Ana", "Ben"], "ai_members": [
    {"name": "Planner", "handle": "planner", "description": "plans the week", "default": True},
    {"name": "Coder", "handle": "coder", "description": "writes code"}]}
MESSAGES = [
    {"id": "m1", "ts": "2026-11-02T09:00:00", "sender": "Ana", "text": "@Planner what is next?"},
    {"id": "m2", "ts": "2026-11-02T09:00:20", "sender": "Planner", "sender_is_ai": True, "text": "The release notes."},
    {"id": "m3", "ts": "2026-11-02T09:01:00", "sender": "Ana", "text": "@Ben are you free at noon?"},
    {"id": "m4", "ts": "2026-11-02T09:30:00", "sender": "Ana", "text": "@Coder never mind, Ben has it"},
    {"id": "m5", "ts": "2026-11-02T10:30:00", "sender": "Ben", "text": "leave out March", "open_runs": ["Coder"]},
    {"id": "m6", "ts": "2026-11-02T12:00:00", "sender": "Ben", "text": "can someone summarise the thread?"},
    {"id": "m7", "ts": "2026-11-02T14:00:00", "sender": "Ana", "text": "what should we ship first?"},
]
#: id → the right answer. m4 and m5 are labelled against the rule that decides them, on purpose.
ANSWERS = {"m1": ("one_of", ["Planner"]), "m3": ("nobody", []), "m4": ("nobody", []), "m5": ("nobody", []),
           "m6": ("one_of", ["Planner"]), "m7": ("nobody", [])}
RULE_STEPS = {"m1": "rule 1", "m3": "rule 2", "m4": "rule 1", "m5": "rule 4"}
HEADER = "| Deciding step | n | Right | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error |"
READING_AID = ("- A rule's row shows how often that rule was right when it decided, so a rule with many unwanted or "
               "missed replies is the one to look at.")


@pytest.fixture
def team(tmp_path):
    chats = tmp_path / "chats"
    chats.mkdir()
    (chats / "team.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    (chats / "team.jsonl").write_text("".join(json.dumps(m) + "\n" for m in MESSAGES), encoding="utf-8")
    labels = tmp_path / "labels.jsonl"
    labels.write_text("".join(
        json.dumps({"chat": "team", "id": i, "situation": "S", "answer": {"kind": kind, "members": members}}) + "\n"
        for i, (kind, members) in ANSWERS.items()), encoding="utf-8")
    return chats, labels


async def _nobody(prompt, **kw):
    return '{"who": "nobody", "confidence": 0.9, "reason": "x"}', None


async def _down(prompt, **kw):
    return None, "timeout"


def _run(team, rs, runs=2):
    chats, labels = scoring.load_chats(team[0]), scoring.load_labels(team[1])
    return asyncio.run(scoring.run_routers(chats, labels, rs, runs)), labels


def _steps(result, run=0):
    return {mid: steps[run] for (_, mid), steps in result.decided_by.items()}


def _section(md, name):
    """The lines of one router's "by deciding step" section."""
    return md.split(f"## By deciding step: {name}\n", 1)[1].split("\n## ", 1)[0].strip().splitlines()


def test_each_message_is_attributed_to_the_rule_that_decided_it(team):
    [res], labels = _run(team, [routers.ParticipationRouter()])
    assert _steps(res) == {**RULE_STEPS, "m6": "needs judge", "m7": "needs judge"}
    assert _section(scoring.report([res], labels, "t"), "participation-router (rules only)") == [
        HEADER,
        "|---|---|---|---|---|---|---|---|",
        "| rule 1 | 2 | 1 (50%) | 1 (50%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |",
        "| rule 2 | 1 | 1 (100%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |",
        "| rule 4 | 1 | 0 (0%) | 1 (100%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |",
        "| left open by the rules (this router has no judge and answers nobody) | 2 | 1 (50%) | 0 (0%) | 1 (50%) "
        "| 0 (0%) | 0 (0%) | 0 (0%) |",
        "",
        READING_AID,
    ]


def test_judged_messages_get_the_judge_row_and_runs_are_counted_by_the_first(team):
    [res], labels = _run(team, [routers.ParticipationRouter(side_call=_nobody)])
    assert all(len(steps) == 2 == len(res.per_message[key]) for key, steps in res.decided_by.items())
    assert _steps(res) == _steps(res, 1) == {**RULE_STEPS, "m6": "judge", "m7": "judge"}
    section = _section(scoring.report([res], labels, "t"), "participation-router+judge")
    assert "| judge | 2 | 1 (50%) | 0 (0%) | 1 (50%) | 0 (0%) | 0 (0%) | 0 (0%) |" in section
    assert section[-1] == ("- Each message is counted once, by the first of the 2 runs: the step that decided it in "
                           "that run and that run's result.")
    # A later run that differs changes nothing in the table: only the first run is counted.
    res.decided_by[("team", "m6")][1] = "rule 6"
    res.per_message[("team", "m6")][1] = (["Planner"], "right")
    assert _section(scoring.report([res], labels, "t"), "participation-router+judge") == section


def test_a_failed_judge_call_is_attributed_to_the_judge_and_counted_as_an_error(team):
    router = routers.ParticipationRouter(side_call=_down)
    [res], labels = _run(team, [router])
    assert res.errors[("team", "m6")] == ["error:judge:timeout"] * 2      # the note is the error ...
    assert _steps(res) == {**RULE_STEPS, "m6": "judge", "m7": "judge"}     # ... and the deciding step is kept
    section = _section(scoring.report([res], labels, "t"), "participation-router+judge")
    assert "| judge | 2 | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) | 2 (100%) |" in section
    assert "| rule 1 | 2 | 1 (50%) | 1 (50%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |" in section


def test_messages_without_a_recorded_step_are_counted_under_the_table(team):
    [res], labels = _run(team, [routers.ParticipationRouter()])
    whole = scoring.report([res], labels, "t")
    assert "no recorded deciding step" not in whole
    del res.decided_by[("team", "m7")]          # as in a results file put together by hand
    section = _section(scoring.report([res], labels, "t"), "participation-router (rules only)")
    assert section[-1] == "- 1 of this router's 6 scored messages has no recorded deciding step and is in no row."
    assert sum(int(line.split(" | ")[1]) for line in section[2:6]) == 5
    del res.decided_by[("team", "m6")]
    section = _section(scoring.report([res], labels, "t"), "participation-router (rules only)")
    assert section[-1] == "- 2 of this router's 6 scored messages have no recorded deciding step and are in no row."


def test_sections_of_rows_with_one_name_are_numbered_and_other_headings_are_not(team, tmp_path):
    [res], labels = _run(team, [routers.ParticipationRouter()])
    name = "participation-router (rules only)"
    alone = scoring.report([res], labels, "t")
    assert f"## By deciding step: {name}\n" in alone and "counted from the top" not in alone
    twice = scoring.report([res, res], labels, "t")
    for i in (1, 2):
        assert _section(twice, f"{name} ({i})")[-1] == (
            f"- The first table has 2 rows named {name}; this section is for number {i} of them, counted from the top.")
    # An older file's row of the same name has no section, and still counts as a row of the first table.
    (tmp_path / "old.json").write_text(json.dumps(OLD_FILE[:1]), encoding="utf-8")
    mixed = scoring.report([*scoring.load_results(tmp_path / "old.json"), res], labels, "t")
    assert mixed.count("## By deciding step: ") == 1 and f"## By deciding step: {name} (2)\n" in mixed


def test_a_router_without_rules_records_no_deciding_step(team):
    async def plain(prompt, **kw):
        return "NOBODY", None

    rs = [*routers.fixed_routers()[1:], routers.PlainPrompt(plain)]
    results, labels = _run(team, rs)
    assert all(r.decided_by == {} for r in results)
    assert "By deciding step" not in scoring.report(results, labels, "t")
    assert all("decided_by" not in row for row in scoring.details(results, labels))
    choice = asyncio.run(routers.MentionOnly().choose(*_first_message(team)))
    assert choice.decided_by is None


def _first_message(team):
    [(_, room, msgs)] = scoring.load_chats(team[0])
    return room, [], msgs[0]


def test_the_deciding_step_is_saved_loaded_and_written_to_the_details(team, tmp_path):
    results, labels = _run(team, [routers.ParticipationRouter(side_call=_down), routers.MentionOnly()])
    scoring.save_results(results, tmp_path / "r.json")
    ours, other = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert ours["decided_by"]["team\tm6"] == ["judge", "judge"] and "decided_by" not in other
    loaded = scoring.load_results(tmp_path / "r.json")
    assert [r.decided_by for r in loaded] == [r.decided_by for r in results]
    assert scoring.report(loaded, labels, "t") == scoring.report(results, labels, "t")
    rows = scoring.details(loaded, labels)
    assert [row["decided_by"] for row in rows if row["router"] == results[0].name] == [
        ["rule 1"] * 2, ["rule 2"] * 2, ["rule 1"] * 2, ["rule 4"] * 2, ["judge"] * 2, ["judge"] * 2]
    assert all(len(row["decided_by"]) == len(row["result"]) for row in rows if "decided_by" in row)
    assert [set(row) for row in rows if row["router"] == "mention only"] == [
        {"router", "chat", "id", "situation", "answer", "chosen", "result"}] * 6


#: A results file as it was written before the deciding step was recorded, and the report printed from it then.
OLD_FILE = [
    {"name": "participation-router (rules only)", "uses_model": False, "runs": 1, "model_calls": 0,
     "times_ms": [0.5, 0.25, 0.25, 1.0, 0.5, 0.5],
     "per_message": {"team\tm1": [[["Planner"], "right"]], "team\tm3": [[[], "right"]],
                     "team\tm4": [[["Coder"], "unwanted"]], "team\tm5": [[["Coder"], "unwanted"]],
                     "team\tm6": [[[], "missed"]], "team\tm7": [[[], "right"]]}},
    {"name": "mention only", "uses_model": False, "runs": 1, "model_calls": 0,
     "times_ms": [0.125, 0.125, 0.125, 0.125, 0.125, 0.125],
     "per_message": {"team\tm1": [[["Planner"], "right"]], "team\tm3": [[[], "right"]],
                     "team\tm4": [[["Coder"], "unwanted"]], "team\tm5": [[[], "right"]],
                     "team\tm6": [[[], "missed"]], "team\tm7": [[[], "right"]]}},
]
OLD_REPORT = """\
# old

6 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs | Right, 95% interval |
|---|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 50% | 50.0% | 33% | 17% | 0% | 0% | 0% | 0 | 0.50 / 1.00 | 100% (1 run) | 19% to 81% |
| mention only | 67% | 66.7% | 17% | 17% | 0% | 0% | 0% | 0 | 0.12 / 0.12 | 100% (1 run) | 30% to 90% |

- always silent is right on 4 of 6 messages.
- With 6 messages, differences of a few points between routers are within noise: read the 95% interval, not the single figure.

## Right decisions by situation

| Situation | n | participation-router (rules only) | mention only |
|---|---|---|---|
| S | 6 | 50% | 67% |

## Where another router beats ours (participation-router (rules only))

- **S**: mention only 67% vs participation-router (rules only) 50%
"""  # noqa: E501 (the report's own long table lines)


def test_a_file_without_the_deciding_step_loads_and_reports_as_before(team, tmp_path):
    (tmp_path / "old.json").write_text(json.dumps(OLD_FILE), encoding="utf-8")
    loaded = scoring.load_results(tmp_path / "old.json")
    assert all(r.decided_by == {} for r in loaded)
    labels = scoring.load_labels(team[1])
    assert scoring.report(loaded, labels, "old") == OLD_REPORT
    assert all("decided_by" not in row for row in scoring.details(loaded, labels))
    scoring.save_results(loaded, tmp_path / "again.json")
    assert json.loads((tmp_path / "again.json").read_text(encoding="utf-8")) == OLD_FILE


def test_run_writes_the_section_and_merge_takes_old_and_new_files(team, tmp_path, capsys):
    chats, labels = team
    out, new = tmp_path / "out", tmp_path / "new.json"
    assert main(["run", "--chats", str(chats), "--labels", str(labels), "--out", str(out), "--save", str(new)]) == 0
    printed = capsys.readouterr().out
    md = (out / "results.md").read_text(encoding="utf-8")
    assert md in printed and md.count("## By deciding step: ") == 1
    assert "| rule 4 | 1 | 0 (0%) | 1 (100%) | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |" in md
    assert md.rstrip().endswith(READING_AID)
    rows = [json.loads(x) for x in (out / "details.jsonl").read_text(encoding="utf-8").splitlines()]
    ours = [row for row in rows if row["router"] == "participation-router (rules only)"]
    assert [row["decided_by"] for row in ours] == [["rule 1"], ["rule 2"], ["rule 1"], ["rule 4"],
                                                   ["needs judge"], ["needs judge"]]
    assert all("decided_by" not in row for row in rows if row not in ours)

    old = tmp_path / "old.json"
    old.write_text(json.dumps([{**OLD_FILE[0], "name": "participation-router (rules only), earlier"}]),
                   encoding="utf-8")
    assert main(["merge", str(old), str(new), "--labels", str(labels), "--out", str(tmp_path / "m.md")]) == 0
    merged = (tmp_path / "m.md").read_text(encoding="utf-8")
    assert "| participation-router (rules only), earlier | 50% |" in merged
    assert "## By deciding step: participation-router (rules only)\n" in merged       # the new file's router ...
    assert merged.count("## By deciding step: ") == 1                                # ... and not the old file's

    from participation_router import summary
    assert summary.main([str(old), str(new), "--labels", str(labels)]) == 0
    assert "participation-router (rules only), earlier" in capsys.readouterr().out
