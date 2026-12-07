"""Room Benchmark: two labellers → disagreements → gold.jsonl → FROZEN.sha256, and `run`'s guard on the exam.

Everything runs on a tiny benchmark in tmp_path; no router runs and the real benchmark/ is never touched."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from participation_router.benchmark import FROZEN, main, render_answer, verify_frozen

ROOM = {"people": ["Maya", "Tom"], "ai_members": [
    {"name": "Assistant", "handle": "assistant", "description": "general", "default": True},
    {"name": "Analyst", "handle": "analyst", "description": "numbers"}]}
MSGS = [{"id": "m01", "ts": "2026-11-18T09:00:00", "sender": "Maya", "text": "@analyst chart it"},
        {"id": "m02", "ts": "2026-11-18T09:00:30", "sender": "Analyst", "sender_is_ai": True, "text": "[chart]"},
        {"id": "m03", "ts": "2026-11-18T09:01:00", "sender": "Tom", "text": "use Q3", "open_runs": ["Analyst"]},
        {"id": "m04", "ts": "2026-11-18T09:02:00", "sender": "Maya", "text": "lol"},
        {"id": "m05", "ts": "2026-11-18T09:03:00", "sender": "Tom", "text": "someone summarise + chart?"}]
ONE = {"kind": "one_of", "members": ["Analyst"]}
NOBODY = {"kind": "nobody", "members": []}
A = {"m01": ONE, "m03": ONE, "m04": NOBODY, "m05": {"kind": "one_of", "members": ["Assistant", "Analyst"]}}
B = {"m01": ONE, "m03": NOBODY, "m04": NOBODY, "m05": {"kind": "all_of", "members": ["Assistant", "Analyst"]}}


def _jsonl(path: Path, rows: list[dict]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return path


def _bench(tmp_path: Path) -> Path:
    root = tmp_path / "benchmark"
    (root / "scored").mkdir(parents=True)
    (root / "scored" / "x1.room.json").write_text(json.dumps(ROOM), encoding="utf-8")
    _jsonl(root / "scored" / "x1.jsonl", MSGS)
    (root / "coverage.csv").write_text("chat,lang,ADR,NOC,PER,TLK,ABT,FUP,OPN,WHI,WIP,COR,NOI\n"
                                       "x1,en,1,0,0,0,0,0,1,0,1,0,1\n", encoding="utf-8")
    _jsonl(root / "labels" / "situations.jsonl",
           [{"chat": "x1", "id": i, "situation": s} for i, s in (("m01", "ADR"), ("m03", "WIP"), ("m04", "NOI"),
                                                                 ("m05", "OPN"))])
    return root


def _labels(root: Path, name: str, answers: dict) -> Path:
    return _jsonl(root / "labels" / f"{name}.jsonl",
                  [{"chat": "x1", "id": i, "answer": a, "note": ""} for i, a in answers.items()])


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _gold(path: Path) -> dict[str, dict]:
    return {x["id"]: x for x in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def test_render_answer():
    assert render_answer(NOBODY) == "nobody"
    assert render_answer(ONE) == "Analyst"
    assert render_answer({"kind": "one_of", "members": ["A", "B"]}) == "A 或 B"
    assert render_answer({"kind": "all_of", "members": ["A", "B"]}) == "A 和 B"


def test_gold_without_resolutions_writes_disagreements_and_open_gold(tmp_path, capsys):
    root = _bench(tmp_path)
    a, b = _labels(root, "alice", A), _labels(root, "bob", B)
    dis, out = tmp_path / "dis.csv", root / "labels" / "gold.jsonl"
    assert main(["gold", str(a), str(b), "--root", str(root), "--disagreements", str(dis), "--out", str(out)]) == 0
    printed = capsys.readouterr().out
    assert "agreement 50.0% (2/4 agree, 2 differ)" in printed and "open" in printed

    assert dis.read_bytes().startswith(b"\xef\xbb\xbf")                    # utf-8-sig, opens in Excel
    rows = _rows(dis)
    assert list(rows[0]) == ["chat", "id", "time", "sender", "message", "context", "answer_a", "answer_b",
                             "resolution", "note"]
    assert [r["id"] for r in rows] == ["m03", "m05"]                       # only where a and b differ
    m03, m05 = rows
    assert m03["time"] == "2026-11-18 09:01:00" and m03["sender"] == "Tom" and m03["message"] == "use Q3"
    assert m03["context"] == "Maya: @analyst chart it / Analyst: [chart]"
    assert m05["context"] == "Analyst: [chart] / Tom: use Q3 / Maya: lol"  # the 3 previous messages
    assert (m03["answer_a"], m03["answer_b"]) == ("Analyst", "nobody")
    assert (m05["answer_a"], m05["answer_b"]) == ("Assistant 或 Analyst", "Assistant 和 Analyst")
    assert m03["resolution"] == m05["resolution"] == ""

    gold = _gold(out)
    assert list(gold) == ["m01", "m03", "m04", "m05"]                      # every person message, no AI message
    assert gold["m01"] == {"chat": "x1", "id": "m01", "answer": ONE, "source": "agreed"}
    assert gold["m03"]["source"] == gold["m05"]["source"] == "open"
    assert gold["m03"]["answer"] == {"kind": "open", "members": []}


def test_gold_with_resolutions(tmp_path, capsys):
    root = _bench(tmp_path)
    a, b = _labels(root, "alice", A), _labels(root, "bob", B)
    dis = root / "labels" / "disagreements.csv"
    assert main(["gold", str(a), str(b), "--root", str(root)]) == 0        # default paths under <root>/labels
    rows = _rows(dis)
    rows[0]["resolution"], rows[0]["note"] = "analyst", "open_runs → Analyst"
    rows[1]["resolution"] = "open"
    with dis.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    assert main(["gold", str(a), str(b), "--root", str(root), "--resolutions", str(dis)]) == 0
    assert "gold: 2 agreed · 1 resolved · 1 open" in capsys.readouterr().out
    gold = _gold(root / "labels" / "gold.jsonl")
    assert {i: x["source"] for i, x in gold.items()} == {"m01": "agreed", "m03": "resolved", "m04": "agreed",
                                                         "m05": "open"}
    assert gold["m03"]["answer"] == ONE and gold["m04"]["answer"] == NOBODY
    assert gold["m05"]["answer"] == {"kind": "open", "members": []}
    kept = _rows(dis)                                                       # rewriting keeps the resolutions
    assert (kept[0]["resolution"], kept[0]["note"], kept[1]["resolution"]) == ("analyst", "open_runs → Analyst",
                                                                             "open")
    main(["check", str(root)])                                              # gold.jsonl reads as an answer file
    printed = capsys.readouterr().out
    assert "gold.jsonl" not in printed and "x1:" not in printed            # only the too-small totals fail


def test_gold_rerun_without_resolutions_keeps_the_filled_sheet(tmp_path, capsys):
    root = _bench(tmp_path)
    a, b = _labels(root, "alice", A), _labels(root, "bob", B)
    dis = root / "labels" / "disagreements.csv"
    assert main(["gold", str(a), str(b), "--root", str(root)]) == 0
    rows = _rows(dis)
    rows[0]["resolution"], rows[0]["note"] = "analyst", "kept"
    with dis.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    assert main(["gold", str(a), str(b), "--root", str(root)]) == 0        # no --resolutions: recheck only
    assert (_rows(dis)[0]["resolution"], _rows(dis)[0]["note"]) == ("analyst", "kept")


def test_gold_stale_resolution_is_an_error(tmp_path, capsys):
    root = _bench(tmp_path)
    a, b = _labels(root, "alice", A), _labels(root, "bob", B)
    res = tmp_path / "res.csv"
    with res.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["chat", "id", "resolution", "note"])
        w.writeheader()
        w.writerow({"chat": "x1", "id": "m01", "resolution": "nobody", "note": ""})   # m01: they agree
    out = root / "labels" / "gold.jsonl"
    assert main(["gold", str(a), str(b), "--root", str(root), "--resolutions", str(res)]) != 0
    assert "do not disagree" in capsys.readouterr().out + capsys.readouterr().err
    assert not out.exists()


def test_gold_all_of_resolution_and_bad_resolution(tmp_path, capsys):
    root = _bench(tmp_path)
    a, b = _labels(root, "alice", A), _labels(root, "bob", B)
    res = tmp_path / "res.csv"
    with res.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["chat", "id", "resolution"])
        w.writeheader()
        w.writerow({"chat": "x1", "id": "m05", "resolution": "Assistant 和 Analyst"})
    out = tmp_path / "gold.jsonl"
    assert main(["gold", str(a), str(b), "--root", str(root), "--resolutions", str(res), "--out", str(out),
                 "--disagreements", str(tmp_path / "d.csv")]) == 0
    gold = _gold(out)
    assert gold["m05"]["answer"] == {"kind": "all_of", "members": ["Assistant", "Analyst"]}
    assert gold["m03"]["source"] == "open"                                  # not in the sheet → still open

    with res.open("w", newline="", encoding="utf-8-sig") as f:
        f.write("chat,id,resolution\nx1,m05,Writer\n")
    out2 = tmp_path / "gold2.jsonl"
    assert main(["gold", str(a), str(b), "--root", str(root), "--resolutions", str(res), "--out", str(out2),
                 "--disagreements", str(tmp_path / "d2.csv")]) == 1
    assert "x1/m05" in capsys.readouterr().out and not out2.exists()


def test_gold_missing_messages_fail(tmp_path, capsys):
    root = _bench(tmp_path)
    a = _labels(root, "alice", A)
    b = _labels(root, "bob", {k: v for k, v in B.items() if k != "m04"})
    out = tmp_path / "gold.jsonl"
    code = main(["gold", str(a), str(b), "--root", str(root), "--out", str(out),
                 "--disagreements", str(tmp_path / "d.csv")])
    assert code != 0
    assert "x1/m04: no answer in b" in capsys.readouterr().out
    assert not out.exists()


def _freeze(tmp_path: Path) -> Path:
    root = _bench(tmp_path)
    _labels(root, "gold", A)
    assert main(["freeze", "--root", str(root)]) == 0
    return root


def test_freeze_needs_gold(tmp_path, capsys):
    root = _bench(tmp_path)
    assert main(["freeze", "--root", str(root)]) == 1
    assert "gold.jsonl" in capsys.readouterr().out and not (root / FROZEN).exists()


def test_freeze_writes_stable_sorted_hashes(tmp_path):
    root = _freeze(tmp_path)
    first = (root / FROZEN).read_text(encoding="utf-8").splitlines()
    assert first[0].startswith("# frozen ") and "UTC" in first[0]
    paths = [line.split("  ", 1)[1] for line in first[1:]]
    assert paths == sorted(paths) == ["coverage.csv", "labels/gold.jsonl", "labels/situations.jsonl",
                                      "scored/x1.jsonl", "scored/x1.room.json"]
    assert all(len(line.split("  ", 1)[0]) == 64 for line in first[1:])
    assert main(["freeze", "--root", str(root)]) == 0
    assert (root / FROZEN).read_text(encoding="utf-8").splitlines()[1:] == first[1:]   # same files → same hashes
    assert verify_frozen(root) == []


def test_check_frozen_detects_changes(tmp_path, capsys):
    root = _freeze(tmp_path)
    capsys.readouterr()
    main(["check", "--frozen", str(root)])                                  # tiny benchmark: totals fail, hashes not
    printed = capsys.readouterr().out
    assert FROZEN not in printed and "frozen" not in printed

    chat = root / "scored" / "x1.jsonl"
    chat.write_text(chat.read_text(encoding="utf-8").replace("use Q3", "use Q4"), encoding="utf-8")
    assert main(["check", "--frozen", str(root)]) == 1
    assert "scored/x1.jsonl: changed since it was frozen" in capsys.readouterr().out

    chat.unlink()
    assert any("scored/x1.jsonl: missing" in e for e in verify_frozen(root))
    _jsonl(root / "scored" / "x2.jsonl", MSGS)
    assert any("scored/x2.jsonl: not in" in e for e in verify_frozen(root))


def _run_scored(root: Path, labels: Path, *extra: str) -> int:
    return main(["run", "--chats", str(root / "scored"), "--labels", str(labels), "--no-baselines", *extra])


def test_run_on_scored_needs_a_valid_freeze_even_with_gold(tmp_path, capsys):
    root = _bench(tmp_path)
    gold = _labels(root, "gold", A)
    assert _run_scored(root, gold) == 2                                     # gold.jsonl but no FROZEN.sha256
    assert FROZEN in capsys.readouterr().out

    assert main(["freeze", "--root", str(root)]) == 0
    _jsonl(gold, [{"chat": "x1", "id": "m01", "answer": NOBODY}])          # gold edited after the freeze
    capsys.readouterr()
    assert _run_scored(root, gold) == 2
    assert "labels/gold.jsonl: changed since it was frozen" in capsys.readouterr().out

    other = _jsonl(tmp_path / "elsewhere" / "gold.jsonl", [])               # a gold.jsonl that was not frozen
    assert _run_scored(root, other) == 2


def test_run_on_scored_existing_guard_still_works(tmp_path, capsys):
    root = _freeze(tmp_path)
    alice = _labels(root, "alice", A)                                       # frozen exam, but not gold labels
    assert _run_scored(root, alice) == 2
    printed = capsys.readouterr().out
    assert "gold.jsonl" in printed and "--provisional" in printed


def test_run_on_scored_passes_guard_when_frozen(tmp_path, capsys):
    root = _freeze(tmp_path)
    # Only the guard is under test: with no routers selected nothing runs, on a tmp_path chat.
    assert _run_scored(root, root / "labels" / "gold.jsonl") == 0
    assert "PROVISIONAL" not in capsys.readouterr().out
    assert _run_scored(root, _labels(root, "alice", A), "--provisional") == 0
    assert "PROVISIONAL" in capsys.readouterr().out
