"""Room Benchmark tooling: check the scored chats and their labels against the format and the coverage plan.

This module never runs a router. `check` validates structure only (format, references, one label per
person message, coverage counts), so it can run while the scored chats are being written without anyone
seeing a router's decisions on them.

Run:  room-benchmark check benchmark/

After two people have labelled the scored chats blind:
      room-benchmark gold labels/a.jsonl labels/b.jsonl          (agreement + disagreements.csv to resolve)
      room-benchmark gold ... --resolutions disagreements.csv    (labels/gold.jsonl)
      room-benchmark freeze                                      (FROZEN.sha256; `check --frozen` verifies it)

The scored chats are published once two people have labelled them and the labels are frozen. In a copy of
the repository without them, a command that reads them says so in one line and exits with code 2; `page`,
`import` and `run` take --chats <folder> for your own chats.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

REPO_URL = "https://github.com/Quest1120/participation-router"

SITUATIONS = ("ADR", "NOC", "PER", "TLK", "ABT", "FUP", "OPN", "WHI", "WIP", "COR", "NOI")
KINDS = ("nobody", "one_of", "all_of")
MESSAGE_FIELDS = {"id", "ts", "sender", "sender_is_ai", "text", "quote_of", "attachments", "open_runs", "mentions"}
MIN_MESSAGES = 240
MIN_PER_SITUATION = 20
MIN_NON_ENGLISH_SHARE = 1 / 3
MIN_CHATS_WITH_3_AI = 8


def _load_jsonl(path: Path) -> list[dict]:
    rows = []
    # split on line feeds only: str.splitlines also cuts at U+2028 / U+2029, which JSON allows raw in a string
    for n, line in enumerate(path.read_text(encoding="utf-8-sig").split("\n"), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path.name}:{n}: not JSON ({exc.msg})") from exc
    return rows


def check_chat(room: dict, messages: list[dict], chat: str) -> tuple[list[str], list[str]]:
    """Problems in one chat, and the ids of its person messages (the ones that need a label)."""
    errs: list[str] = []
    people = room.get("people") or []
    ai = room.get("ai_members") or []
    ai_names = [m.get("name") for m in ai]
    if not people or not ai:
        errs.append(f"{chat}: room needs people and ai_members")
    if len(set(people) | set(ai_names)) != len(people) + len(ai_names):
        errs.append(f"{chat}: duplicate names in the room")
    if sum(1 for m in ai if m.get("default")) != 1:
        errs.append(f"{chat}: exactly one AI member must be default")
    handles = [str(m.get("handle", "")) for m in ai]
    for m in ai:
        if not m.get("name") or not m.get("handle") or not m.get("description"):
            errs.append(f"{chat}: AI member needs name, handle and description: {m}")
        elif m["handle"] != m["handle"].lower() or m["handle"].startswith("@"):
            errs.append(f"{chat}: handle must be lowercase, without @: {m['handle']}")
    if len(set(handles)) != len(handles):
        errs.append(f"{chat}: duplicate handles")

    seen: set[str] = set()
    person_ids: list[str] = []
    prev_ts = None
    for row in messages:
        mid = row.get("id", "?")
        where = f"{chat}/{mid}"
        extra = set(row) - MESSAGE_FIELDS
        if extra:
            errs.append(f"{where}: unknown fields {sorted(extra)} (answers belong in labels/, not the chat)")
        if not row.get("id") or mid in seen:
            errs.append(f"{where}: missing or duplicate id")
        if "text" not in row or not isinstance(row["text"], str):
            errs.append(f"{where}: text must be a string")
        try:
            ts = datetime.fromisoformat(row["ts"])
            if prev_ts and ts < prev_ts:
                errs.append(f"{where}: earlier than the message before it")
            prev_ts = ts
        except (KeyError, TypeError, ValueError):
            errs.append(f"{where}: ts missing or not ISO 8601")
        is_ai = bool(row.get("sender_is_ai"))
        sender = row.get("sender")
        if is_ai and sender not in ai_names:
            errs.append(f"{where}: AI sender {sender!r} is not an AI member of the room")
        if not is_ai and sender not in people:
            errs.append(f"{where}: sender {sender!r} is not a person in the room")
        if row.get("quote_of") and row["quote_of"] not in seen:
            errs.append(f"{where}: quote_of {row['quote_of']!r} is not an earlier message")
        for name in row.get("open_runs") or ():
            if name not in ai_names:
                errs.append(f"{where}: open_runs names {name!r}, not an AI member")
        if "mentions" in row:
            from participation_router.replay import to_mentions
            try:
                to_mentions(row["mentions"], chat, str(mid))
            except ValueError as exc:
                errs.append(f"{where}: {exc}")
        if not is_ai:
            person_ids.append(mid)
        seen.add(mid)
    return errs, person_ids


def check(root: Path) -> list[str]:
    """Every problem found in benchmark/ (scored chats, situation tags, any answer files, coverage). Empty = OK.

    Coverage is checked from labels/situations.jsonl (one situation tag per person message, no answers),
    so it runs while the answers are withheld. Every other labels/*.jsonl present is checked as answers."""
    errs: list[str] = []
    plan = {r["chat"]: r for r in csv.DictReader((root / "coverage.csv").open(encoding="utf-8"))}
    scored = root / "scored"
    tags_path = root / "labels" / "situations.jsonl"
    labels = _load_jsonl(tags_path) if tags_path.exists() else []
    by_key: dict[tuple[str, str], list[dict]] = {}
    for lab in labels:
        by_key.setdefault((lab.get("chat"), lab.get("id")), []).append(lab)
    answer_files = sorted(p for p in (root / "labels").glob("*.jsonl") if p.name != "situations.jsonl")
    answers = {p.name: {(x.get("chat"), x.get("id")): x for x in _load_jsonl(p)} for p in answer_files}

    situation_totals: Counter = Counter()
    total = non_english = chats_3ai = 0
    for chat in sorted(plan):
        room_path, msg_path = scored / f"{chat}.room.json", scored / f"{chat}.jsonl"
        if not room_path.exists() or not msg_path.exists():
            errs.append(f"{chat}: not written yet")
            continue
        room = json.loads(room_path.read_text(encoding="utf-8"))
        chat_errs, person_ids = check_chat(room, _load_jsonl(msg_path), chat)
        errs += chat_errs
        ai_names = {m["name"] for m in room.get("ai_members", [])}
        counts: Counter = Counter()
        for mid in person_ids:
            labs = by_key.pop((chat, mid), [])
            if len(labs) != 1:
                errs.append(f"{chat}/{mid}: {len(labs)} situation tags (need exactly 1)")
                continue
            sit = labs[0].get("situation")
            if sit not in SITUATIONS:
                errs.append(f"{chat}/{mid}: unknown situation {sit!r}")
            counts[sit] += 1
            for fname, rows in answers.items():
                lab = rows.pop((chat, mid), None)
                if lab is None:
                    continue
                ans = lab.get("answer") or {}
                kind, members = ans.get("kind"), ans.get("members")
                if kind == "open":
                    continue
                if kind not in KINDS or not isinstance(members, list):
                    errs.append(f"{fname} {chat}/{mid}: answer needs kind in {KINDS} and a members list")
                elif (kind == "nobody") != (members == []):
                    errs.append(f"{fname} {chat}/{mid}: nobody ⇔ empty members")
                elif any(m not in ai_names for m in members):
                    errs.append(f"{fname} {chat}/{mid}: answer names a non-member: {members}")
        planned = {s: int(plan[chat][s]) for s in SITUATIONS}
        if dict(counts) != {s: n for s, n in planned.items() if n}:
            diff = {s: (counts[s], planned[s]) for s in SITUATIONS if counts[s] != planned[s]}
            errs.append(f"{chat}: situations differ from coverage.csv (got, planned): {diff}")
        situation_totals += counts
        total += len(person_ids)
        non_english += len(person_ids) if plan[chat]["lang"] != "en" else 0
        chats_3ai += len(room.get("ai_members", [])) >= 3
    for (chat, mid), _ in by_key.items():
        errs.append(f"{chat}/{mid}: situation tag for a message that does not exist")
    for fname, rows in answers.items():
        for chat, mid in rows:
            errs.append(f"{fname} {chat}/{mid}: answer for a message that does not exist")

    if total < MIN_MESSAGES:
        errs.append(f"total: {total} person messages (need ≥ {MIN_MESSAGES})")
    for s in SITUATIONS:
        if situation_totals[s] < MIN_PER_SITUATION:
            errs.append(f"total: {s} has {situation_totals[s]} (need ≥ {MIN_PER_SITUATION})")
    if total and non_english / total < MIN_NON_ENGLISH_SHARE:
        errs.append(f"total: Chinese/mixed share {non_english / total:.0%} (need ≥ 33%)")
    if chats_3ai < MIN_CHATS_WITH_3_AI:
        errs.append(f"total: {chats_3ai} chats with 3+ AI members (need ≥ {MIN_CHATS_WITH_3_AI})")
    print(f"{total} person messages · {non_english} Chinese/mixed · {chats_3ai} chats with 3+ AI · "
          + " ".join(f"{s}={situation_totals[s]}" for s in SITUATIONS))
    return errs


# ---------------------------------------------------------------- labelling: sheet out, labels in, agreement

SHEET_COLUMNS = ["chat", "id", "time", "sender", "message", "answer", "note"]
_NOBODY_WORDS = {"nobody", "none", "no one", "-", "无", "没人", "都不", "不回"}


def _room_line(room: dict) -> str:
    ai = "; ".join(f"{m['name']} (@{m['handle']}{', default' if m.get('default') else ''}): {m['description']}"
                   for m in room["ai_members"])
    return f"People: {', '.join(room['people'])} · AI members: {ai}"


def export_sheet(root: Path, out: Path) -> int:
    """A blind labelling sheet: every message in order, room header per chat, answer column for people only.

    It carries no answers and no situation tags. AI rows have `answer` = "—" (not labelled)."""
    scored = root / "scored"
    rows = []
    for room_path in sorted(scored.glob("*.room.json")):
        chat = room_path.name.removesuffix(".room.json")
        room = json.loads(room_path.read_text(encoding="utf-8"))
        rows.append({"chat": chat, "id": "", "time": "", "sender": "ROOM", "message": _room_line(room),
                     "answer": "—", "note": ""})
        msgs = _load_jsonl(scored / f"{chat}.jsonl")
        by_id = {m["id"]: m for m in msgs}
        for m in msgs:
            text = m.get("text", "")
            extras = []
            if m.get("quote_of") in by_id:
                q = by_id[m["quote_of"]]
                extras.append(f"[quotes {q['sender']}: “{q['text'][:60]}”]")
            if m.get("attachments"):
                extras.append(f"[attached: {', '.join(m['attachments'])}]")
            if m.get("open_runs"):
                extras.append(f"[still working on this person's task: {', '.join(m['open_runs'])}]")
            sender = m["sender"] + (" (AI)" if m.get("sender_is_ai") else "")
            rows.append({"chat": chat, "id": m["id"], "time": m["ts"].replace("T", " "), "sender": sender,
                         "message": " ".join([*extras, text]).strip(),
                         "answer": "—" if m.get("sender_is_ai") else "", "note": ""})
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return sum(1 for r in rows if r["answer"] == "")


def parse_answer(text: str, members: list[str]) -> dict:
    """'nobody' | 'Analyst' | 'Analyst 或 Assistant' (one_of) | 'Analyst 和 Writer' (all_of) → an answer."""
    t = text.strip()
    if t.lower() in _NOBODY_WORDS:
        return {"kind": "nobody", "members": []}
    by_lower = {m.lower(): m for m in members}
    for kind, seps in (("all_of", (" 和 ", "和", "+", " and ", "&")), ("one_of", (" 或 ", "或", "|", " or ", "/"))):
        for sep in seps:
            if sep in t:
                names = [by_lower.get(x.strip().lower()) for x in t.split(sep)]
                if None in names:
                    raise ValueError(f"unknown member in {text!r}")
                return {"kind": kind, "members": names}
    if t.lower() in by_lower:
        return {"kind": "one_of", "members": [by_lower[t.lower()]]}
    raise ValueError(f"cannot read answer {text!r} (members: {', '.join(members)})")


RESERVED_LABELLERS = ("author", "gold", "situations", "disagreements")
LABELLER_NAME = re.compile(r"[a-z0-9_-]+")   # what the labelling page lets a labeller type


def _bad_labeller(name: str) -> str | None:
    """Why `name` cannot be a labeller's name, or None. The name becomes labels/<name>.jsonl, so it must not be
    one of the files that live there already (whatever the case: some file systems ignore it) or a path."""
    if not LABELLER_NAME.fullmatch(name):
        return f"✗ {name!r} is not a labeller's name: use lower-case letters, digits, '-' and '_' only"
    if name in RESERVED_LABELLERS:
        return f"✗ {name!r} is not a labeller's name: labels/{name}.jsonl is a file of its own"
    return None


def _is_page_export(path: Path) -> bool:
    """Whether `path` is the labelling page's export (JSON lines) and not a CSV sheet. Read from the content:
    a browser may save the download under another extension."""
    if path.suffix == ".jsonl":
        return True
    try:
        with path.open(encoding="utf-8-sig") as f:
            start = f.read(200).lstrip()
            return start.startswith("{") or not start      # empty: a download made before the first answer
    except (OSError, UnicodeDecodeError):
        return False


def import_sheet(root: Path, sheet: Path, labeller: str) -> list[str]:
    """Read a filled sheet back into labels/<labeller>.jsonl. Returns problems (empty = all rows read)."""
    rooms = {p.name.removesuffix(".room.json"): json.loads(p.read_text(encoding="utf-8"))
             for p in (root / "scored").glob("*.room.json")}
    errs, out = [], []
    with sheet.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["answer"] == "—" or not r["id"]:
                continue
            members = [m["name"] for m in rooms[r["chat"]]["ai_members"]]
            try:
                ans = parse_answer(r["answer"], members)
            except ValueError as exc:
                errs.append(f"{r['chat']}/{r['id']}: {exc}")
                continue
            out.append({"chat": r["chat"], "id": r["id"], "answer": ans, "note": r.get("note", "")})
    from participation_router.label_page import _dump
    (root / "labels").mkdir(exist_ok=True)
    (root / "labels" / f"{labeller}.jsonl").write_text("".join(_dump(x) + "\n" for x in out), encoding="utf-8")
    return errs


def _key(ans: dict) -> tuple:
    return (ans["kind"], tuple(sorted(ans["members"])))


def agreement(a_path: Path, b_path: Path) -> tuple[float, list[tuple[str, dict, dict]]]:
    """Share of messages where two label files give the same answer, and the ones they differ on."""
    a = {(x["chat"], x["id"]): x["answer"] for x in _load_jsonl(a_path)}
    b = {(x["chat"], x["id"]): x["answer"] for x in _load_jsonl(b_path)}
    common = sorted(set(a) & set(b))
    diff = [(f"{c}/{i}", a[(c, i)], b[(c, i)]) for c, i in common if _key(a[(c, i)]) != _key(b[(c, i)])]
    return (1 - len(diff) / len(common)) if common else 0.0, diff


# ---------------------------------------------------------------- gold labels: two labellers + resolutions

DISAGREEMENT_COLUMNS = ["chat", "id", "time", "sender", "message", "context", "answer_a", "answer_b",
                        "resolution", "note"]
CONTEXT_MESSAGES = 3


def render_answer(ans: dict) -> str:
    """The sheet spelling of an answer, readable back by parse_answer: nobody | A | A 或 B | A 和 B | open."""
    kind, members = ans.get("kind"), ans.get("members") or []
    if kind in ("nobody", "open"):
        return kind
    return (" 和 " if kind == "all_of" else " 或 ").join(members)


def _scored_person_messages(root: Path) -> list[tuple[str, dict, list[dict], int]]:
    """[(chat, room, messages, index)] for every person message of the scored chats, in order."""
    out = []
    for room_path in sorted((root / "scored").glob("*.room.json")):
        chat = room_path.name.removesuffix(".room.json")
        room = json.loads(room_path.read_text(encoding="utf-8"))
        msgs = _load_jsonl(root / "scored" / f"{chat}.jsonl")
        out += [(chat, room, msgs, n) for n, m in enumerate(msgs) if not m.get("sender_is_ai")]
    return out


def build_gold(root: Path, a_path: Path, b_path: Path, resolutions: Path | None, disagreements: Path,
               out: Path) -> tuple[list[str], dict]:
    """Agreement of two labellers, a disagreements sheet, and gold.jsonl. Returns (problems, counts).

    gold.jsonl has one line per person message of the scored chats: `agreed` (a == b), `resolved` (from the
    resolutions sheet) or `open` (resolution blank or `open`; not scored). The disagreements sheet keeps any
    resolution already filled in, so it can be the same file as `resolutions`. With any problem (a message
    missing from a or b, an unreadable resolution) nothing is written."""
    a = {(x["chat"], x["id"]): x["answer"] for x in _load_jsonl(a_path)}
    b = {(x["chat"], x["id"]): x["answer"] for x in _load_jsonl(b_path)}
    def read_sheet(path: Path) -> dict[tuple[str, str], dict]:
        with path.open(encoding="utf-8-sig") as f:
            return {(r["chat"], r["id"]): r for r in csv.DictReader(f) if r.get("chat") and r.get("id")}

    res: dict[tuple[str, str], dict] = read_sheet(resolutions) if resolutions else {}
    # Hand-filled resolution/note columns of an existing sheet survive a rerun without --resolutions.
    keep: dict[tuple[str, str], dict] = read_sheet(disagreements) if disagreements.is_file() else {}
    differ: set[tuple[str, str]] = set()
    errs: list[str] = []
    gold, sheet = [], []
    counts = {"messages": 0, "agreed": 0, "resolved": 0, "open": 0}
    for chat, room, msgs, n in _scored_person_messages(root):
        m = msgs[n]
        key = (chat, m["id"])
        missing = [name for name, lab in (("a", a), ("b", b)) if key not in lab]
        if missing:
            errs.append(f"{chat}/{m['id']}: no answer in {' or '.join(missing)}")
            continue
        counts["messages"] += 1
        if _key(a[key]) == _key(b[key]):
            source = "open" if a[key].get("kind") == "open" else "agreed"
            counts[source] += 1
            gold.append({"chat": chat, "id": m["id"], "answer": a[key], "source": source})
            continue
        differ.add(key)
        r = res.get(key, {})
        text = (r.get("resolution") or "").strip()
        answer, source = {"kind": "open", "members": []}, "open"
        if text and text.lower() != "open":
            try:
                answer, source = parse_answer(text, [x["name"] for x in room["ai_members"]]), "resolved"
            except ValueError as exc:
                errs.append(f"{chat}/{m['id']}: resolution: {exc}")
        counts[source] += 1
        gold.append({"chat": chat, "id": m["id"], "answer": answer, "source": source})
        context = " / ".join(f"{p['sender']}: {p.get('text', '')}" for p in msgs[max(0, n - CONTEXT_MESSAGES):n])
        sheet.append({"chat": chat, "id": m["id"], "time": m["ts"].replace("T", " "), "sender": m["sender"],
                      "message": m.get("text", ""), "context": context, "answer_a": render_answer(a[key]),
                      "answer_b": render_answer(b[key]),
                      "resolution": r.get("resolution") or keep.get(key, {}).get("resolution", ""),
                      "note": r.get("note") or keep.get(key, {}).get("note", "")})
    stale = sorted(k for k, r in res.items() if (r.get("resolution") or "").strip() and k not in differ)
    errs += [f"{c}/{i}: resolution given but the labellers do not disagree here (stale sheet?)" for c, i in stale]
    if errs:
        return errs, counts
    disagreements.parent.mkdir(parents=True, exist_ok=True)
    with disagreements.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=DISAGREEMENT_COLUMNS)
        w.writeheader()
        w.writerows(sheet)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in gold), encoding="utf-8")
    return [], counts


# ---------------------------------------------------------------- freeze: hashes of the exam before any run

FROZEN = "FROZEN.sha256"


def _frozen_files(root: Path) -> list[str]:
    scored = root / "scored"
    paths = [root / "coverage.csv", *scored.glob("*.jsonl"), *scored.glob("*.room.json"),
             root / "labels" / "situations.jsonl", root / "labels" / "gold.jsonl"]
    return sorted({p.relative_to(root).as_posix() for p in paths})


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(root: Path) -> list[str]:
    """Write FROZEN.sha256: sha256 of the plan, the scored chats, the situation tags and gold.jsonl. Problems."""
    files = _frozen_files(root)
    missing = [p for p in files if not (root / p).is_file()]
    if missing:
        return [f"{p}: missing (freeze needs it; gold.jsonl comes from `room-benchmark gold`)" for p in missing]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [f"# frozen {stamp} (UTC); verify with: room-benchmark check --frozen"]
    lines += [f"{_sha256(root / p)}  {p}" for p in files]
    (root / FROZEN).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return []


def verify_frozen(root: Path) -> list[str]:
    """Every way the exam differs from FROZEN.sha256 (a changed, missing or added file). Empty = unchanged."""
    path = root / FROZEN
    if not path.is_file():
        return [f"{FROZEN}: missing (run `room-benchmark freeze` once gold.jsonl is final)"]
    errs: list[str] = []
    listed: set[str] = set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        digest, sep, rel = line.partition("  ")
        if not sep or len(digest) != 64 or not rel:
            errs.append(f"{FROZEN}:{n}: not a 'sha256  path' line")
            continue
        if rel.startswith("/") or ".." in Path(rel).parts:
            errs.append(f"{FROZEN}:{n}: path {rel!r} leaves the benchmark folder")
            continue
        listed.add(rel)
        if not (root / rel).is_file():
            errs.append(f"{rel}: missing (it was frozen)")
        elif _sha256(root / rel) != digest:
            errs.append(f"{rel}: changed since it was frozen")
    errs += [f"{rel}: not in {FROZEN} (added after the freeze)" for rel in _frozen_files(root)
             if rel not in listed and (root / rel).is_file()]
    if not listed and not errs:
        errs.append(f"{FROZEN}: lists no files")
    return errs


def _scored_guard(args) -> str | None:
    """Why `run` must not score these chats, or None. The scored chats are scored only with the frozen gold."""
    if args.chats.resolve().name != "scored" or args.provisional:
        return None
    if args.labels.name != "gold.jsonl":
        return ("✗ The scored chats are the exam: score them only with labels/gold.jsonl (two human labellers, "
                "agreed). Pass --provisional to run anyway; the results are then not official.")
    root = args.chats.resolve().parent
    if args.labels.resolve() != (root / "labels" / "gold.jsonl").resolve():
        return f"✗ Score the scored chats with the frozen {root / 'labels' / 'gold.jsonl'}, not {args.labels}."
    problems = verify_frozen(root)
    if problems:
        return ("✗ The exam is not frozen, or changed since: " + "; ".join(problems)
                + ". Run `room-benchmark freeze` on the final gold.jsonl first, or pass --provisional.")
    return None


def _json_object(text: str) -> dict:
    """An argparse type: a JSON object, e.g. the routing preferences of --decision-provider."""
    try:
        value = json.loads(text)
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise argparse.ArgumentTypeError("a JSON object")
    return value


_LOOPBACK = ("localhost", "127.0.0.1", "::1")
_ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")


def _env_name(text: str) -> str:
    """An argparse type: the NAME of an environment variable (never its value, which would end up in messages)."""
    if not _ENV_NAME.fullmatch(text):
        raise argparse.ArgumentTypeError("the name of an environment variable, such as MY_DECISION_KEY "
                                         "(letters, digits and _, at most 64), not the key itself")
    return text


def _no_ai_chats(chats_dir: Path) -> str | None:
    """Why these chats cannot be labelled or scored (a room has no AI members), or None. Checked before
    any work: such a room has nobody to route to, so a router raises on its first message."""
    empty = []
    for path in sorted(chats_dir.glob("*.room.json")):
        try:
            room = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue                     # an unreadable room file is reported by the command itself
        if isinstance(room, dict) and not room.get("ai_members"):
            empty.append(path.name)
    if not empty:
        return None
    return (f"✗ {', '.join(empty)}: the room has no AI members, so there is nobody to route to and nothing to "
            f"label. Leave chats without an AI member out of {chats_dir}.")


def _match_labels(chats, labels: dict) -> tuple[dict, int, int]:
    """(the labels that name a message a person wrote in `chats`, how many labels name no such message,
    how many such messages have no label)."""
    written = {(chat, msg.id) for chat, _room, msgs in chats for msg in msgs if not msg.sender_is_ai}
    matched = {key: lab for key, lab in labels.items() if key in written}
    return matched, len(labels) - len(matched), len(written) - len(matched)


def _missing_key(call) -> str | None:
    """The environment variable a model call reads its API key from, when it is not set. A call made
    without it sends no request and fails on every message."""
    env = getattr(call, "requires_env", None)
    return env if env and not os.environ.get(env) else None


_NO_KEY = ("the environment variable {env} is not set, so no request would be sent and every decision would "
           "be an error. Set it to the provider's API key and run again.")


def _run(args) -> int:
    import asyncio

    from participation_router import routers, scoring

    scored = args.chats.resolve().name == "scored"
    refusal = _scored_guard(args) or _no_ai_chats(args.chats)
    if refusal:
        print(refusal)
        return 2
    chats = scoring.load_chats(args.chats)
    all_labels = scoring.load_labels(args.labels)
    labels, orphans, unlabelled = _match_labels(chats, all_labels)
    if not labels:
        print(f"✗ none of the {len(all_labels)} scored labels in {args.labels} names a message a person wrote in "
              f"{args.chats}. A label matches a message when its \"chat\" is the chat file's name and its \"id\" "
              f"is the message's id, of the same type (the number 7 and the string \"7\" are different ids). "
              f"Were the chats exported again under other names or ids after they were labelled?")
        return 2
    notes = []
    if orphans:     # a chat may be labelled in part by design, so messages without a label are counted only here
        notes.append(f"- {orphans} of the {len(all_labels)} labels name a message that is not in the chats "
                     f"(another chat name or id?) and are not scored; {unlabelled} messages written by people "
                     f"have no scored label.")
    rs = [] if args.no_baselines else routers.fixed_routers()
    if args.decision_key_env:
        # The key goes to one address only: the base URL of the decision judge(s) that name one.
        hosts = {spec.partition("@")[2].rstrip("/") for spec in args.judge or []
                 if spec.split(":", 1)[0] == "decision" and spec.partition("@")[2].strip("/")}
        if not hosts:
            print("✗ --decision-key-env is the key for a decision model on a server you name: use it with "
                  "--judge decision:<model>@<base_url>.")
            return 2
        if len(hosts) > 1:
            print("✗ --decision-key-env names one key, and these decision judges name more than one base URL: "
                  "run each one separately, so a key only goes to the server it is for.")
            return 2
        (host,) = hosts
        parsed = urlparse(host)
        if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in _LOOPBACK):
            print("✗ --decision-key-env sends the key only over https (or plain http to this machine: "
                  "localhost, 127.0.0.1, ::1). Use an https base URL.")
            return 2
        if not os.environ.get(args.decision_key_env):
            print("✗ the environment variable named by --decision-key-env is not set, so no request would be sent "
                  "and every decision would be an error. Set it to that server's API key and run again.")
            return 2
    if args.judge:
        from participation_router.llm import decision_call_from_spec, side_call_from_spec
        for i, spec in enumerate(args.judge, 1):
            try:
                if spec.split(":", 1)[0] == "decision":
                    call = decision_call_from_spec(spec, provider=args.decision_provider,
                                                   key_env=args.decision_key_env)
                    router = routers.ParticipationRouter(decision_call=call,
                                                         name=f"participation-router+decision ({spec})")
                else:
                    call = side_call_from_spec(spec)
                    router = routers.ParticipationRouter(side_call=call, name=f"participation-router+judge ({spec})")
            except ValueError as exc:
                print(f"✗ --judge {spec}: {exc}")
                return 2
            if _missing_key(call):
                print(f"✗ --judge {spec}: " + _NO_KEY.format(env=_missing_key(call)))
                return 2
            rs.insert(min(i, len(rs)), router)
    for spec in args.plain or []:
        from participation_router.llm import side_call_from_spec
        try:
            call = side_call_from_spec(spec)
        except ValueError as exc:
            print(f"✗ --plain {spec}: {exc}")
            return 2
        if _missing_key(call):
            print(f"✗ --plain {spec}: " + _NO_KEY.format(env=_missing_key(call)))
            return 2
        rs.append(routers.PlainPrompt(call, name=f"plain prompt ({spec})"))
    for spec in args.oss or []:
        import importlib
        name, _, profile = spec.partition(":")
        if name not in ("aurelio", "maf", "elizaos") or profile not in ("", "siliconflow", "anthropic") or (
                name == "aurelio" and profile):
            print(f"✗ --oss {spec}: use aurelio | maf[:anthropic] | elizaos[:anthropic] (aurelio calls no LLM)")
            return 2
        try:
            mod = importlib.import_module(f"participation_router.adapters.{name}")
            rs += mod.routers(profile=profile) if profile else mod.routers()
        except ImportError as exc:
            print(f"✗ --oss {name}: its pinned dependencies are not installed in this environment ({exc}). "
                  f"See adapters/{name}/.")
            return 2
        except FileNotFoundError as exc:   # the elizaOS Node bridge is in the repository, not in the package
            print(f"✗ --oss {name}: {exc}")
            return 2
    results = asyncio.run(scoring.run_routers(chats, labels, rs, runs_with_model=args.runs))
    title = f"Room Benchmark — chats: {args.chats} · labels: {args.labels}"
    if scored and args.provisional:
        title += " (PROVISIONAL)"
    md = scoring.report(results, labels, title, notes=notes)
    print(md)
    if args.save:
        scoring.save_results(results, args.save)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "results.md").write_text(md, encoding="utf-8")
        rows = scoring.details(results, labels)
        (args.out / "details.jsonl").write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    return 0


_DATA_HINT = (f"room-benchmark reads chats and labels from disk. The benchmark data is in the repository "
              f"({REPO_URL}), not in the installed package: run the command from the root of a checkout, "
              f"or pass the paths.")


HELD_BACK = ("✗ The scored chats are not in this copy of the repository (no chats in {folder}): they are published "
             "once two people have labelled them and the labels are frozen. `room-benchmark page`, `import` and "
             "`run` work on your own chats with --chats <folder>.")


def scored_held_back(root: Path, shown: Path | None = None) -> str | None:
    """The line to print when `root` is this repository's benchmark folder without its scored chats, or None.

    A copy of the repository made before the labels are frozen has the benchmark folder without `scored/`
    and `labels/situations.jsonl`. The repository's benchmark folder is recognised by its `coverage.csv`:
    a folder of your own chats and labels has none, gets None, and the command reports what is missing
    there itself. `shown` is the chats folder as the user wrote it (default `<root>/scored`)."""
    if not (root / "coverage.csv").is_file() or any((root / "scored").glob("*.room.json")):
        return None
    return HELD_BACK.format(folder=shown or root / "scored")


def labels_held_back(labels: Path) -> str | None:
    """The same line for a missing `<root>/labels/gold.jsonl`, the labels of the scored chats, or None."""
    full = labels.resolve()
    if labels.is_file() or full.name != "gold.jsonl" or full.parent.name != "labels":
        return None
    shown = labels.parent.parent / "scored" if len(labels.parts) >= 3 else None   # as the user wrote the path
    return scored_held_back(full.parent.parent, shown)


def _held_back(args) -> str | None:
    """Why the command cannot start in a copy of the repository without the scored chats, or None.
    Checked first, so that every command which reads them gives the same line."""
    cmd = args.cmd
    if cmd in ("check", "sheet", "gold", "freeze") or (cmd in ("page", "import") and not args.chats):
        return scored_held_back(args.root)
    if cmd in ("run", "profile") and args.chats.resolve().name == "scored":
        notice = scored_held_back(args.chats.resolve().parent, args.chats)
        if notice:
            return notice
    if cmd in ("run", "merge"):
        return labels_held_back(args.labels)
    return None


def _missing_input(args) -> str | None:
    """Why the command cannot start (an input path does not exist), or None. Checked before any work,
    so a default path that is absent outside a checkout gives a message instead of a traceback."""
    needs: list[tuple[Path, str, str]] = []   # (path, "file" | "dir" | "chats", how to set it)
    if args.cmd == "profile":   # `profile` checks its own input
        return None
    root = getattr(args, "root", None)
    if args.cmd == "check":
        needs.append((root / "coverage.csv", "file", "pass the benchmark folder: room-benchmark check <folder>"))
    elif root is not None and not (args.cmd == "page" and args.chats):   # `page --chats` reads no benchmark folder
        needs.append((root, "dir", "set the benchmark folder with --root <folder>"))
    if args.cmd == "page":
        needs.append((args.chats or root / "scored", "chats", "set the chats with --chats <folder>"))
    if args.cmd == "run":
        if _scored_guard(args):   # `run` refuses these chats and says why; that message comes first
            return None
        needs.append((args.chats, "chats", "set the chats folder with --chats <folder>"))
    if args.cmd in ("run", "merge"):
        needs.append((args.labels, "file", "set the labels file with --labels <file>"))
    if args.cmd == "merge":
        needs += [(f, "file", "pass files written by `room-benchmark run --save`") for f in args.files]
    if args.cmd == "import":
        needs.append((args.sheet, "file", "pass the filled sheet (CSV) or the .jsonl file the labelling page gives"))
        if args.sheet.is_file() and _is_page_export(args.sheet):   # checked against the chats the page was made for
            needs.append((args.chats or root / "scored", "chats",
                          "pass --chats <folder> for a page made with `page --chats`"))
    if args.cmd in ("agree", "gold"):
        needs += [(f, "file", "pass two label files (JSON lines)") for f in (args.a, args.b)]
    if args.cmd == "gold" and args.resolutions:
        needs.append((args.resolutions, "file", "set it with --resolutions <file>"))
    for path, kind, how in needs:
        if kind == "file" and not path.is_file():
            return f"✗ {path} not found ({how}). {_DATA_HINT}"
        if kind != "file" and not path.is_dir():
            return f"✗ folder {path} not found ({how}). {_DATA_HINT}"
        if kind == "chats" and not any(path.glob("*.room.json")):
            return f"✗ no *.room.json in {path} ({how}). {_DATA_HINT}"
    return None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="validate scored chats + author labels against the format and coverage plan")
    c.add_argument("root", nargs="?", default="benchmark", type=Path)
    c.add_argument("--frozen", action="store_true", help=f"also verify every hash in {FROZEN}")
    s = sub.add_parser("sheet", help="export a blind labelling sheet (CSV, no answers)")
    s.add_argument("out", type=Path)
    s.add_argument("--root", default="benchmark", type=Path)
    pg = sub.add_parser("page", help="export a labelling page (HTML): a chat is shown one message at a time, "
                                     "what follows a message stays hidden until it is answered")
    pg.add_argument("out", type=Path)
    pg.add_argument("--root", default="benchmark", type=Path)
    pg.add_argument("--chats", type=Path, help="label these chats instead of <root>/scored")
    pg.add_argument("--lang", choices=("zh", "en"), default="zh",
                    help="the language of the page's own words (default: zh); the chats are shown as written")
    i = sub.add_parser("import", help="read a filled sheet (CSV), or the .jsonl the labelling page gives, "
                                      "into labels/<labeller>.jsonl")
    i.add_argument("sheet", type=Path)
    i.add_argument("labeller")
    i.add_argument("--root", default="benchmark", type=Path)
    i.add_argument("--chats", type=Path, help="the chats the page was made for, when not <root>/scored "
                                              "(for a page written with `page --chats`)")
    g = sub.add_parser("agree", help="agreement between two label files")
    g.add_argument("a", type=Path)
    g.add_argument("b", type=Path)
    gd = sub.add_parser("gold", help="agreement of two labellers, disagreements.csv, and labels/gold.jsonl")
    gd.add_argument("a", type=Path)
    gd.add_argument("b", type=Path)
    gd.add_argument("--root", default="benchmark", type=Path)
    gd.add_argument("--resolutions", type=Path, help="the disagreements CSV with its resolution column filled")
    gd.add_argument("--disagreements", type=Path, help="CSV to write (default <root>/labels/disagreements.csv)")
    gd.add_argument("--out", type=Path, help="gold labels to write (default <root>/labels/gold.jsonl)")
    fz = sub.add_parser("freeze", help=f"write <root>/{FROZEN}: hashes of the scored chats, plan and gold labels")
    fz.add_argument("--root", default="benchmark", type=Path)
    r = sub.add_parser("run",help="score routers on labelled chats and print the results table")
    r.add_argument("--chats", default=Path("chats"), type=Path, help="folder of *.room.json + *.jsonl")
    r.add_argument("--labels", default=Path("benchmark/practice/labels.jsonl"), type=Path)
    r.add_argument("--judge", action="append",
                   help="also run our router with a judge model: siliconflow[:<model>] | openai:<model>[@base_url] "
                        "| anthropic:<model> | decision:<model>[@base_url] (a decision model, System One API). "
                        "Message text is sent to that provider. The API key is read from the environment: "
                        "SILICONFLOW_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, or OPENROUTER_API_KEY for "
                        "decision:<model> without a base URL (see --decision-key-env for one with a base URL)")
    r.add_argument("--plain", action="append",
                   help="also run a plain prompt with this model, same forms as --judge except decision: one "
                        "call per message asking whether an AI member should reply, with no rules (what you "
                        "would write without this library). Same environment variables as --judge")
    r.add_argument("--decision-provider", type=_json_object, default=None,
                   help='routing preferences sent with every decision call, as a JSON object; without a base URL '
                        'the default is \'{"zdr": true}\' (zero data retention), and \'{}\' sends none')
    r.add_argument("--decision-key-env", type=_env_name, default=None, metavar="VAR",
                   help="the environment variable that holds the key for --judge decision:<model>@<base_url>, "
                        "sent as a Bearer token to that server only (without this option no key is sent to a base "
                        "URL); decision:<model> without a base URL keeps reading OPENROUTER_API_KEY")
    r.add_argument("--runs", type=int, default=3, help="runs for routers that call a model (stability)")
    r.add_argument("--out", type=Path, help="folder to write results.md and details.jsonl")
    r.add_argument("--provisional", action="store_true",
                   help="allow scoring the scored chats with labels other than gold.jsonl (results are not official)")
    r.add_argument("--oss", action="append",
                   help="also run an open-source router: aurelio | maf[:anthropic] | elizaos[:anthropic] "
                        "(needs its pinned deps, adapters/<name>/; ':anthropic' = Claude Opus 5.5 ceiling). "
                        "Each of them sends message text to a model or embedding provider")
    r.add_argument("--no-baselines", action="store_true", help="skip our rules-only router and the five baselines")
    r.add_argument("--save", type=Path, help="write raw results (JSON) for `merge`")
    m = sub.add_parser("merge", help="one table from several `run --save` files (routers run in separate envs)")
    m.add_argument("files", nargs="+", type=Path)
    m.add_argument("--labels", default=Path("benchmark/practice/labels.jsonl"), type=Path)
    m.add_argument("--title", default="Room Benchmark")
    m.add_argument("--out", type=Path, help="write the merged table to this Markdown file")
    from participation_router import profile
    profile.add_subparser(sub)
    args = p.parse_args(argv)

    problem = _held_back(args) or _missing_input(args)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    try:
        return _dispatch(args)
    except FileNotFoundError as exc:   # a file inside an existing benchmark folder is missing
        what = f"{exc.filename} not found" if exc.filename else str(exc)
        print(f"✗ {what}. {_DATA_HINT}", file=sys.stderr)
        return 2


def _dispatch(args) -> int:
    if args.cmd == "run":
        return _run(args)
    if args.cmd == "profile":
        from participation_router import profile
        return profile.run(args)
    if args.cmd == "merge":
        from participation_router import scoring
        labels = scoring.load_labels(args.labels)
        merged = [r for f in args.files for r in scoring.load_results(f)]
        md = scoring.report(merged, labels, args.title)
        print(md)
        if args.out:
            args.out.write_text(md, encoding="utf-8")
        return 0

    if args.cmd == "sheet":
        print(f"{export_sheet(args.root, args.out)} messages to label → {args.out}")
        return 0
    if args.cmd == "page":
        from participation_router.label_page import export_label_page
        problem = _no_ai_chats(args.chats or args.root / "scored")
        if problem:
            print(problem, file=sys.stderr)
            return 2
        n = export_label_page(args.chats or args.root / "scored", args.out, args.lang)
        print(f"{n} messages to label → {args.out}")
        return 0
    if args.cmd == "import":
        bad = _bad_labeller(args.labeller)
        if bad:
            print(bad)
            return 2
        if _is_page_export(args.sheet):   # from the labelling page: already in the labels format
            from participation_router.label_page import import_page_labels
            errs = import_page_labels(args.chats or args.root / "scored", args.sheet,
                                      args.root / "labels" / f"{args.labeller}.jsonl")
        elif args.chats:
            print("✗ --chats goes with the .jsonl file the labelling page gives, not with a CSV sheet")
            return 2
        else:
            errs = import_sheet(args.root, args.sheet, args.labeller)
        for e in errs:
            print("✗", e)
        if not errs:   # a labeller corrects a wrong click in the note of a later message: show the notes
            noted = [x for x in _load_jsonl(args.root / "labels" / f"{args.labeller}.jsonl") if x.get("note")]
            if noted:
                print(f"{len(noted)} answers carry a note. Read them before building gold: a note may correct "
                      "an earlier answer.")
                for x in noted:
                    print(f"  {x['chat']}/{x['id']}: {x['note']}")
        return 1 if errs else 0
    if args.cmd == "agree":
        share, diff = agreement(args.a, args.b)
        for where, x, y in diff:
            print(f"{where}: {x['kind']} {x['members']}  vs  {y['kind']} {y['members']}")
        print(f"agreement {share:.1%} ({len(diff)} differ)")
        return 0
    if args.cmd == "gold":
        disagreements = args.disagreements or args.root / "labels" / "disagreements.csv"
        out = args.out or args.root / "labels" / "gold.jsonl"
        errs, n = build_gold(args.root, args.a, args.b, args.resolutions, disagreements, out)
        for e in errs:
            print("✗", e)
        if errs:
            print(f"{len(errs)} problem(s); nothing written")
            return 1
        differ = n["messages"] - n["agreed"]
        share = n["agreed"] / n["messages"] if n["messages"] else 0.0
        print(f"agreement {share:.1%} ({n['agreed']}/{n['messages']} agree, {differ} differ) → {disagreements}")
        if not args.resolutions and differ:
            print(f"no --resolutions: all {differ} disagreements are open (not scored) in {out}. "
                  f"Fill the resolution column of {disagreements} and rerun with --resolutions.")
        print(f"gold: {n['agreed']} agreed · {n['resolved']} resolved · {n['open']} open → {out}")
        return 0
    if args.cmd == "freeze":
        errs = freeze(args.root)
        for e in errs:
            print("✗", e)
        if errs:
            return 1
        print(f"frozen {len(_frozen_files(args.root))} files → {args.root / FROZEN}")
        return 0
    errs = check(args.root)
    if args.frozen:
        errs += verify_frozen(args.root)
    for e in errs:
        print("✗", e)
    print("OK" if not errs else f"{len(errs)} problem(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
