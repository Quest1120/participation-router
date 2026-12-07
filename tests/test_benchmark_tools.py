"""Room Benchmark tooling: answer parsing and the sheet → labels → agreement round trip (no router involved)."""

from __future__ import annotations

import csv
import json

import pytest

from participation_router.benchmark import agreement, export_sheet, import_sheet, parse_answer

MEMBERS = ["Assistant", "Analyst", "数据助理"]


@pytest.mark.parametrize("text, kind, members", [
    ("nobody", "nobody", []),
    ("没人", "nobody", []),
    ("analyst", "one_of", ["Analyst"]),
    ("Analyst 或 Assistant", "one_of", ["Analyst", "Assistant"]),
    ("Analyst|Assistant", "one_of", ["Analyst", "Assistant"]),
    ("Analyst 和 数据助理", "all_of", ["Analyst", "数据助理"]),
    ("Analyst + Assistant", "all_of", ["Analyst", "Assistant"]),
])
def test_parse_answer(text, kind, members):
    assert parse_answer(text, MEMBERS) == {"kind": kind, "members": members}


def test_parse_answer_rejects_unknown_member():
    with pytest.raises(ValueError):
        parse_answer("Writer", MEMBERS)


def test_sheet_round_trip(tmp_path):
    root = tmp_path / "benchmark"
    (root / "scored").mkdir(parents=True)
    room = {"people": ["Maya", "Tom"], "ai_members": [
        {"name": "Assistant", "handle": "assistant", "description": "general", "default": True},
        {"name": "Analyst", "handle": "analyst", "description": "numbers"}]}
    (root / "scored" / "x1.room.json").write_text(json.dumps(room))
    msgs = [{"id": "m01", "ts": "2026-11-18T09:00:00", "sender": "Maya", "text": "@analyst chart it"},
            {"id": "m02", "ts": "2026-11-18T09:00:30", "sender": "Analyst", "sender_is_ai": True, "text": "[chart]"},
            {"id": "m03", "ts": "2026-11-18T09:01:00", "sender": "Tom", "text": "use Q3", "open_runs": ["Analyst"]}]
    (root / "scored" / "x1.jsonl").write_text("\n".join(json.dumps(m) for m in msgs))

    sheet = tmp_path / "sheet.csv"
    assert export_sheet(root, sheet) == 2                      # two person messages to label
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig")))
    assert rows[0]["sender"] == "ROOM" and "Analyst (@analyst)" in rows[0]["message"]
    assert "still working on this person's task: Analyst" in rows[3]["message"]
    assert all("answer" not in m for m in msgs) and {r["answer"] for r in rows} == {"—", ""}

    for r, a in zip([r for r in rows if r["answer"] == ""], ["Analyst", "nobody"], strict=True):
        r["answer"] = a
    with sheet.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    assert import_sheet(root, sheet, "alice") == []
    (root / "labels" / "bob.jsonl").write_text(
        json.dumps({"chat": "x1", "id": "m01", "answer": {"kind": "one_of", "members": ["Analyst"]}}) + "\n"
        + json.dumps({"chat": "x1", "id": "m03", "answer": {"kind": "one_of", "members": ["Analyst"]}}) + "\n")
    share, diff = agreement(root / "labels" / "alice.jsonl", root / "labels" / "bob.jsonl")
    assert share == 0.5 and [d[0] for d in diff] == ["x1/m03"]
