"""The labelling page: it carries rooms and messages only, and its output is checked before it is accepted."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import re

import pytest

from participation_router import benchmark, scoring
from participation_router.label_page import (
    _PAGE,
    STRINGS,
    export_label_page,
    import_page_labels,
    page_data,
    page_html,
)

SHEETS = Path(__file__).resolve().parent.parent / "benchmark" / "labels" / "sheets"


def _chats(tmp_path):
    d = tmp_path / "chats"
    d.mkdir()
    (d / "c1.room.json").write_text(json.dumps({
        "people": ["Maya", "Tom"],
        "ai_members": [{"name": "Assistant", "handle": "assistant", "description": "general help", "default": True},
                       {"name": "Analyst", "handle": "analyst", "description": "numbers"}]}), encoding="utf-8")
    rows = [
        {"id": "m1", "ts": "2026-11-12T09:00:00", "sender": "Maya", "text": "revenue for October?",
         "attachments": ["oct.xlsx"], "expect": {"responders": ["Analyst"]}, "situation": "WHI"},
        {"id": "m2", "ts": "2026-11-12T09:00:20", "sender": "Analyst", "sender_is_ai": True, "text": "1.2M."},
        {"id": "m3", "ts": "2026-11-12T09:01:00", "sender": "Tom", "text": "thanks", "quote_of": "m2",
         "open_runs": ["Analyst"]},
    ]
    (d / "c1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return d


def test_page_data_carries_no_answers(tmp_path):
    data = page_data(_chats(tmp_path))
    text = json.dumps(data)
    assert "expect" not in text and "situation" not in text and "WHI" not in text
    m1, m2, m3 = data["chats"][0]["messages"]
    assert (m1["attachments"], m2["ai"], m3["quote"], m3["open_runs"]) == (
        ["oct.xlsx"], True, {"sender": "Analyst", "text": "1.2M."}, ["Analyst"])


def test_export_embeds_the_same_data_and_counts_person_messages(tmp_path):
    chats, out = _chats(tmp_path), tmp_path / "label.html"
    assert export_label_page(chats, out) == 2
    html = out.read_text(encoding="utf-8")
    blob = re.search(r'atob\("([A-Za-z0-9+/=]+)"\)', html).group(1)
    assert json.loads(base64.b64decode(blob).decode("utf-8")) == page_data(chats)
    assert "revenue for October" not in html      # the chat is not readable in the file as it stands
    assert "__DATA__" not in html


def test_import_accepts_complete_labels_and_rejects_the_rest(tmp_path):
    chats, out = _chats(tmp_path), tmp_path / "labels" / "labeller-a.jsonl"
    good = [{"chat": "c1", "id": "m1", "answer": {"kind": "one_of", "members": ["Analyst"]}, "note": ""},
            {"chat": "c1", "id": "m3", "answer": {"kind": "nobody", "members": []}, "note": "thanks only"}]
    src = tmp_path / "labeller-a.jsonl"
    src.write_text("".join(json.dumps(r) + "\n" for r in good), encoding="utf-8")
    assert import_page_labels(chats, src, out) == []
    assert [json.loads(line)["id"] for line in out.read_text(encoding="utf-8").splitlines()] == ["m1", "m3"]

    bad = [{"chat": "c1", "id": "m1", "answer": {"kind": "one_of", "members": ["Ghost"]}},
           {"chat": "c1", "id": "m2", "answer": {"kind": "nobody", "members": []}},        # an AI message
           {"chat": "c1", "id": "m1", "answer": {"kind": "all_of", "members": ["Analyst"]}}]
    src.write_text("".join(json.dumps(r) + "\n" for r in bad) + "not json\n", encoding="utf-8")
    out2 = tmp_path / "labels" / "bad.jsonl"
    errs = import_page_labels(chats, src, out2)
    assert not out2.exists()
    assert any("Ghost" in e for e in errs) and any("no such person message" in e for e in errs)
    assert any("answered twice" in e for e in errs) and any("not a label row" in e for e in errs)
    assert any(e == "c1/m3: no answer" for e in errs)


def test_a_note_with_a_unicode_line_separator_survives_import(tmp_path):
    """U+2028 and U+2029 are legal raw inside a JSON string, and a note pasted from another app can hold one.
    `str.splitlines` cuts there, which used to make import refuse the whole file."""
    chats, out = _chats(tmp_path), tmp_path / "labels" / "labeller-a.jsonl"
    note = "first line\u2028second line\u2029third, with a comma, a \"quote\" and 中文"
    rows = [{"chat": "c1", "id": "m1", "answer": {"kind": "one_of", "members": ["Analyst"]}, "note": note},
            {"chat": "c1", "id": "m3", "answer": {"kind": "nobody", "members": []}, "note": ""}]
    src = tmp_path / "export.jsonl"
    # written raw, as a browser writes it
    src.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    assert "\u2028" in src.read_text(encoding="utf-8")
    assert import_page_labels(chats, src, out) == []
    written = out.read_text(encoding="utf-8")
    assert "\u2028" not in written and "\u2029" not in written          # escaped on the way out
    assert len(written.splitlines()) == 2
    assert benchmark._load_jsonl(out)[0]["note"] == note               # and every reader gets the note back whole
    assert scoring.load_labels(out)[("c1", "m1")]["note"] == note
    assert scoring.load_labels(src)[("c1", "m1")]["note"] == note      # a raw file reads too


def test_the_page_escapes_line_separators_and_warns_when_progress_cannot_be_kept():
    assert '.replace(/\\u2028/g, "\\\\u2028").replace(/\\u2029/g, "\\\\u2029")' in _PAGE
    assert "probeStorage()" in _PAGE and "T.warnHead" in _PAGE
    assert "这个浏览器现在存不了进度" in STRINGS["zh"]["warnHead"]
    assert 'addEventListener("storage"' in _PAGE and "T.lockTitle" in _PAGE
    assert STRINGS["zh"]["lockTitle"] == "这个窗口落后了"
    assert "window.__label" not in _PAGE


def _plain(text: str) -> str:
    """A rule without its markup, and with the two wordings that differ on purpose made the same: the sheet is
    filled in by typing `nobody` and calls the general member `default`; the page has buttons for both."""
    text = re.sub(r"</?(b|code|li)>|\*\*|`", "", text).strip()
    text = text.replace("填 nobody", "选「没有 AI 应该回」").replace("default 助手", "标着「通用助手」的那个")
    return re.sub(r"\s+", "", text)


def test_the_page_gives_the_same_six_rules_as_the_instruction_sheet():
    if not (SHEETS / "标注说明.md").is_file():
        pytest.skip("the instruction sheet is in the repository, not in the source distribution")
    sheet = (SHEETS / "标注说明.md").read_text(encoding="utf-8")
    section = sheet.split("## 判断标准")[1].split("\n## ")[0]
    sheet_lead = _plain(next(x for x in section.splitlines() if x.strip()))
    sheet_rules = [_plain(m) for m in re.findall(r"^\d\. (.+)$", section, flags=re.M)]
    guide = STRINGS["zh"]["guide"]
    page_lead = _plain(re.search(r"<p>(.+?)</p>", guide).group(1))
    page_rules = [_plain(m) for m in re.findall(r"<li>(.+?)</li>", guide)]
    assert len(sheet_rules) == 6
    assert page_rules == sheet_rules
    assert page_lead == sheet_lead


def test_import_command_reads_the_page_export_whatever_its_extension(tmp_path, capsys):
    root = tmp_path / "bench"
    (root / "labels").mkdir(parents=True)
    chats = _chats(tmp_path)
    rows = [{"chat": "c1", "id": "m1", "answer": {"kind": "one_of", "members": ["Analyst"]}, "note": ""},
            {"chat": "c1", "id": "m3", "answer": {"kind": "nobody", "members": []}, "note": ""}]
    src = tmp_path / "labeller-a.jsonl.txt"                              # a browser added an extension
    src.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    sheet = tmp_path / "sheet.csv"
    sheet.write_text('\ufeff"chat","id"\n', encoding="utf-8")
    assert benchmark._is_page_export(src) and not benchmark._is_page_export(sheet)
    args = ["import", str(src), "labeller-a", "--root", str(root), "--chats", str(chats)]
    assert benchmark.main(args) == 0
    assert len((root / "labels" / "labeller-a.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    assert benchmark.main(["import", str(src), "gold", "--root", str(root), "--chats", str(chats)]) == 2
    assert not (root / "labels" / "gold.jsonl").exists()
    assert "not a labeller's name" in capsys.readouterr().out


def test_import_refuses_a_name_that_is_not_a_labellers(tmp_path, capsys):
    """The name becomes labels/<name>.jsonl. Some file systems ignore case, and a name may not be a path."""
    root, chats = tmp_path / "bench", _chats(tmp_path)
    (root / "labels").mkdir(parents=True)
    (root / "labels" / "gold.jsonl").write_text("kept\n", encoding="utf-8")
    src = tmp_path / "x.jsonl"
    src.write_text("", encoding="utf-8")
    for name in ("Gold", "GOLD", "situations", "../gold", "sub/gold", "a b", ""):
        assert benchmark.main(["import", str(src), name, "--root", str(root), "--chats", str(chats)]) == 2, name
    assert (root / "labels" / "gold.jsonl").read_text(encoding="utf-8") == "kept\n"
    assert sorted(p.name for p in (root / "labels").iterdir()) == ["gold.jsonl"]
    assert "not a labeller's name" in capsys.readouterr().out


def test_import_takes_a_bom_a_lone_surrogate_and_never_leaves_half_a_file(tmp_path, capsys):
    root, chats = tmp_path / "bench", _chats(tmp_path)
    (root / "labels").mkdir(parents=True)
    rows = [{"chat": "c1", "id": "m1", "answer": {"kind": "one_of", "members": ["Analyst"]}, "note": "x\ud83d y"},
            {"chat": "c1", "id": "m3", "answer": {"kind": "nobody", "members": []}, "note": "m1 was wrong\x85sorry"}]
    src = tmp_path / "export.json"
    src.write_bytes(b"\xef\xbb\xbf" + "".join(json.dumps(r) + "\r\n" for r in rows).encode("utf-8"))   # BOM, CRLF
    assert benchmark.main(["import", str(src), "labeller-a", "--root", str(root), "--chats", str(chats)]) == 0
    out = root / "labels" / "labeller-a.jsonl"
    assert [r["note"] for r in benchmark._load_jsonl(out)] == ["x\ufffd y", "m1 was wrong\x85sorry"]
    assert len(out.read_text(encoding="utf-8").splitlines()) == 2 and not list((root / "labels").glob("*.tmp"))
    printed = capsys.readouterr().out
    assert "2 answers carry a note" in printed and "c1/m3: m1 was wrong" in printed
    # the chats the page was made for are not there: say that, not "no such person message" for every line
    assert benchmark.main(["import", str(src), "labeller-b", "--root", str(root)]) == 2
    err = capsys.readouterr().err
    assert f"folder {root / 'scored'} not found" in err and "--chats <folder>" in err
    assert not (root / "labels" / "labeller-b.jsonl").exists()
    (root / "scored").mkdir()
    assert benchmark.main(["import", str(src), "labeller-b", "--root", str(root)]) == 2
    assert f"no *.room.json in {root / 'scored'}" in capsys.readouterr().err
    # an empty download (made before the first answer) under another extension is still the page's export
    empty = tmp_path / "labeller-c.jsonl.txt"
    empty.write_text("\n", encoding="utf-8")
    assert benchmark.main(["import", str(empty), "labeller-c", "--root", str(root), "--chats", str(chats)]) == 1
    assert not (root / "labels" / "labeller-c.jsonl").exists()


def _slots(text: str) -> list[str]:
    return sorted(re.findall(r"\{(\w+)\}", text))


def test_both_languages_have_the_same_words_to_fill_and_the_page_uses_every_one():
    zh, en = STRINGS["zh"], STRINGS["en"]
    assert list(zh) == list(en)
    assert [k for k in zh if _slots(zh[k]) != _slots(en[k])] == []
    used = set(re.findall(r"\bT\.(\w+)", _PAGE))
    assert used == set(zh)                                  # nothing unused, nothing missing
    for words in (zh, en):                                  # the same markup in both: bold, code and list items
        assert len(re.findall(r"<li>", words["guide"])) == 6
    assert [k for k in zh if re.findall(r"</?\w+>", zh[k]) != re.findall(r"</?\w+>", en[k])] == []


def test_the_english_page_has_no_chinese_of_its_own_and_carries_the_same_chats(tmp_path):
    chats = _chats(tmp_path)
    zh, en = tmp_path / "zh.html", tmp_path / "en.html"
    assert export_label_page(chats, zh) == export_label_page(chats, en, "en") == 2
    zh_html, en_html = zh.read_text(encoding="utf-8"), en.read_text(encoding="utf-8")
    assert not re.search(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]", en_html)
    assert '<html lang="en">' in en_html and '<html lang="zh">' in zh_html
    blob = r'atob\("([A-Za-z0-9+/=]+)"\)'
    assert re.search(blob, zh_html).group(1) == re.search(blob, en_html).group(1)   # same chats, same progress key
    for html in (zh_html, en_html):
        assert not re.search(r"__[A-Z]+__", html)
        script = html.split("<script>")[1]
        assert script.count("</script>") == 1 and "<!--" not in script
    assert zh_html == page_html(page_data(chats)) and en_html == page_html(page_data(chats), "en")
    with pytest.raises(ValueError):
        page_html(page_data(chats), "fr")


def test_import_reads_the_answers_the_english_page_writes_in_its_csv():
    """The English page joins member names with " and " and " or " in the CSV it offers."""
    names = ["Analyst", "Assistant", "Writer"]
    en = STRINGS["en"]
    assert benchmark.parse_answer("Analyst" + en["or"] + "Assistant", names) == {
        "kind": "one_of", "members": ["Analyst", "Assistant"]}
    assert benchmark.parse_answer("Analyst" + en["and"] + "Writer", names) == {
        "kind": "all_of", "members": ["Analyst", "Writer"]}


def test_the_english_page_gives_the_same_six_rules_as_the_english_instructions():
    path = SHEETS / "labelling-instructions.md"
    if not path.is_file():
        pytest.skip("the instruction sheet is in the repository, not in the source distribution")
    section = path.read_text(encoding="utf-8").split("## How to decide")[1].split("\n## ")[0]

    def plain(text: str) -> str:
        return re.sub(r"\s+", " ", re.sub(r"</?(b|code|li)>|\*\*|`", "", text)).strip()

    sheet_rules = [plain(m) for m in re.findall(r"^\d\. (.+)$", section, flags=re.M)]
    guide = STRINGS["en"]["guide"]
    assert len(sheet_rules) == 6
    assert [plain(m) for m in re.findall(r"<li>(.+?)</li>", guide)] == sheet_rules
    lead = next(x for x in section.splitlines() if x.strip())
    assert plain(re.search(r"<p>(.+?)</p>", guide).group(1)) == plain(lead)


def test_page_command_takes_a_language(tmp_path, capsys):
    chats, out = _chats(tmp_path), tmp_path / "en.html"
    assert benchmark.main(["page", str(out), "--chats", str(chats), "--lang", "en"]) == 0
    assert "2 messages to label" in capsys.readouterr().out
    assert STRINGS["en"]["panelTitle"] in out.read_text(encoding="utf-8")
