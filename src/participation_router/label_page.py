"""A labelling page that shows a chat one message at a time.

The CSV sheet (`room-benchmark sheet`) lists every message in order, AI replies included. The chats are
written with an AI reply wherever the author's answer says one is due, so the row under a message often
gives its answer away: on our development chats "whichever AI members speak before the next person
message" reproduces 119 of 126 answers. This page is the same sheet with the rest of the chat hidden: the
labeller sees a chat up to the message to label, answers, and only then sees what followed. An answer
cannot be changed once the next part is shown.

One self-contained HTML file: no server, no network, nothing leaves the labeller's computer. Progress is
kept in the browser's localStorage, keyed by the content of the chats: a page regenerated after a chat
changed starts every labeller from the first message again. At the end the page offers `<labeller>.jsonl`.
Pass it through `room-benchmark import`, which checks it before it goes into `<root>/labels/`; the page
also offers the filled sheet as CSV.

The page comes in Chinese (the default) and English. Only the page's own words differ: the chats, the key
progress is stored under and the exported answers are the same, so both pages can be given out for one set of
chats and their exports are compared like any two.

    room-benchmark page label.html                       # the scored chats under benchmark/
    room-benchmark page label.html --lang en             # the same page with English instructions
    room-benchmark page label.html --chats some/chats    # any folder of <chat>.room.json + <chat>.jsonl
"""
# ruff: noqa: E501  (the page template below is HTML and JavaScript, kept as written)

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

QUOTE_CHARS = 60   # the same excerpt length as the CSV sheet


def _lines(text: str) -> list[str]:
    """The lines of a JSONL text. Only a line feed ends a line: `str.splitlines` would also cut at U+2028,
    U+2029 and a few control characters, which JSON allows raw inside a string (a pasted note can hold one)."""
    return text.split("\n")


def _dump(row: dict) -> str:
    """One JSONL line. The characters `str.splitlines` would cut at (U+2028, U+2029, U+0085) are written
    escaped, so that a reader which splits that way still gets whole lines."""
    text = json.dumps(row, ensure_ascii=False)
    for ch in ("\u2028", "\u2029", "\x85"):
        text = text.replace(ch, f"\\u{ord(ch):04x}")
    return text


def _load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in _lines(path.read_text(encoding="utf-8-sig")) if line.strip()]


def _whole(text: str) -> str:
    """`text` with any lone surrogate replaced by U+FFFD. A browser can export one; it cannot be written as UTF-8."""
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def page_data(chats_dir: Path) -> dict:
    """What the page embeds: rooms and messages only. No answers, no situation tags."""
    chats = []
    for room_path in sorted(chats_dir.glob("*.room.json")):
        chat = room_path.name.removesuffix(".room.json")
        room = json.loads(room_path.read_text(encoding="utf-8"))
        rows = _load_jsonl(chats_dir / f"{chat}.jsonl")
        by_id = {r["id"]: r for r in rows}
        messages = []
        for r in rows:
            quoted = by_id.get(r.get("quote_of"))
            messages.append({
                "id": r["id"], "time": r["ts"].replace("T", " "), "sender": r["sender"],
                "ai": bool(r.get("sender_is_ai")), "text": r.get("text", ""),
                "quote": {"sender": quoted["sender"], "text": quoted.get("text", "")[:QUOTE_CHARS]} if quoted else None,
                "attachments": list(r.get("attachments") or []), "open_runs": list(r.get("open_runs") or []),
            })
        chats.append({
            "chat": chat, "people": list(room["people"]),
            "ai": [{"name": m["name"], "handle": m.get("handle", ""), "description": m.get("description", ""),
                    "default": bool(m.get("default"))} for m in room["ai_members"]],
            "messages": messages,
        })
    body = json.dumps(chats, ensure_ascii=False, sort_keys=True)
    return {"id": hashlib.sha256(body.encode("utf-8")).hexdigest()[:12], "chats": chats}


def page_html(data: dict, lang: str = "zh") -> str:
    """The page for `data` (from `page_data`) with its own words in `lang`."""
    if lang not in STRINGS:
        raise ValueError(f"no labelling page in {lang!r}: choose one of {sorted(STRINGS)}")
    blob = base64.b64encode(json.dumps(data, ensure_ascii=False).encode("utf-8")).decode("ascii")
    # "</" and "<!--" inside a script element can end it or switch the parser's mode; neither is needed raw
    words = json.dumps(STRINGS[lang], ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    return _PAGE.replace("__LANG__", lang).replace("__TITLE__", STRINGS[lang]["title"]) \
                .replace("__STRINGS__", words).replace("__DATA__", blob)


def export_label_page(chats_dir: Path, out: Path, lang: str = "zh") -> int:
    """Write the page for the chats in `chats_dir`. Returns the number of messages to label."""
    data = page_data(chats_dir)
    if not data["chats"]:
        raise FileNotFoundError(f"no *.room.json in {chats_dir}")
    out.write_text(page_html(data, lang), encoding="utf-8")
    return sum(1 for c in data["chats"] for m in c["messages"] if not m["ai"])


KINDS = ("nobody", "one_of", "all_of")


def import_page_labels(chats_dir: Path, labels_path: Path, out: Path) -> list[str]:
    """Check the `<labeller>.jsonl` the page produced against the chats and write it to `out`.

    Returns the problems found (empty = written). Nothing is written when there is a problem: a file
    with a missing or malformed answer should go back to the labeller, not into the labels folder."""
    data = page_data(chats_dir)
    if not data["chats"]:
        return [f"no *.room.json in {chats_dir}: the chats the page was made for are not there (wrong --root or --chats?)"]
    members = {c["chat"]: [m["name"] for m in c["ai"]] for c in data["chats"]}
    wanted = [(c["chat"], m["id"]) for c in data["chats"] for m in c["messages"] if not m["ai"]]
    errs, seen, rows = [], set(), []
    for n, line in enumerate(_lines(labels_path.read_text(encoding="utf-8-sig")), 1):
        if not line.strip():
            continue
        try:
            x = json.loads(line)
            key, ans = (x["chat"], x["id"]), x["answer"]
            kind, who = ans["kind"], list(ans["members"])
        except (ValueError, KeyError, TypeError):
            errs.append(f"line {n}: not a label row")
            continue
        where = f"{key[0]}/{key[1]}"
        if key not in set(wanted):
            errs.append(f"{where}: no such person message")
        elif key in seen:
            errs.append(f"{where}: answered twice")
        elif kind not in KINDS:
            errs.append(f"{where}: unknown kind {kind!r}")
        elif [m for m in who if m not in members[key[0]]]:
            errs.append(f"{where}: not AI members of this room: {[m for m in who if m not in members[key[0]]]}")
        elif (kind == "nobody" and who) or (kind == "one_of" and not who) or (kind == "all_of" and len(who) < 2):
            errs.append(f"{where}: {kind} with {len(who)} member(s)")
        else:
            rows.append({"chat": key[0], "id": key[1], "answer": {"kind": kind, "members": who},
                         "note": _whole(str(x.get("note", "")))})
        seen.add(key)
    errs += [f"{c}/{i}: no answer" for c, i in wanted if (c, i) not in seen]
    if not errs:
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")      # written whole or not at all: a failure must not leave half a file
        tmp.write_text("".join(_dump(r) + "\n" for r in rows), encoding="utf-8")
        os.replace(tmp, out)
    return errs


# The page's own words, one table per language. Both tables have the same keys and the same {slots}; a slot is
# filled by `fmt` in the page. Values are HTML: everything taken from a chat is escaped before it goes in.
# `and` and `or` join member names in the answer shown back and in the CSV the page offers; `room-benchmark
# import` reads both pairs. `endNotePrefix` ends up in the exported note of the last message.
STRINGS: dict[str, dict[str, str]] = {
    "zh": {
        "title": "Room Benchmark 标注",
        "warnHead": "这个浏览器现在存不了进度。",
        "warnRunning": "刷新或关掉这个页面，已经标的答案就没了。请先不要继续，也不要关闭这个窗口：点页面底部的「下载目前的结果」，把文件发给把这个页面发给你的人，问一下怎么办。",
        "warnBefore": "请先不要开始：换一个浏览器，或者检查浏览器是不是禁止了网站保存数据，然后重新打开这个页面。",
        "lockTitle": "这个窗口落后了",
        "lockWhy": "同一个名字在另一个窗口或标签页里已经标到更后面了。为了不覆盖那边的答案，这个窗口不能接着标。",
        "lockWhat": "请关掉这个窗口，回到另一个窗口继续。如果另一个窗口已经关了，点下面的按钮，从保存的进度接着标。",
        "lockButton": "从保存的进度继续",
        "and": " 和 ",
        "or": " 或 ",
        "comma": "、",
        "guideTitle": "判断标准",
        "guide": """<p>站在一个<b>正常的团队成员</b>的角度：你希望群里的 AI 怎么表现？</p>
<ul>
<li><b>大部分消息不需要 AI 回。</b>闲聊、人和人之间的对话、通知、「收到」「lol」「👍」，AI 都不该插嘴。</li>
<li><b>该由人回的，选「没有 AI 应该回」。</b>比如「谁有空 3 点去开会」「@Tom 你看下」。</li>
<li><b>要结合上下文。</b>刚刚谁问了什么、哪个 AI 刚回答过、这个人是不是在接着问同一件事、是不是隔了很久话题已经变了。</li>
<li><b>选职责最对口的那个 AI。</b>查资料交给研究类的，算数据交给分析类的，写东西交给写作类的。没有明显对口的，交给标着「通用助手」的那个。</li>
<li><b>提到 AI 不等于在叫它。</b>「Analyst 刚才那个图挺好」是在聊它，不是在叫它；「<code>@assistant</code> 这样用」「发邮件到 a@example.com」里的 @ 也不算叫。</li>
<li><b>纠正和叫停要尊重。</b>「不是问你」「别回了」「算了不用了」，都选「没有 AI 应该回」。</li>
</ul>""",
        "introCount": "你会看到 {chats} 段群聊，一共 {items} 条需要你判断的消息。每条只回答一个问题：",
        "question": "这条消息发出来的时候，应该由哪个 AI 来回？还是哪个 AI 都不该回？",
        "introHow": "对话是<b>一条一条显示</b>的：你只能看到这条消息之前发生的事，选好答案之后才会看到后面的内容。这是有意的，请按当时能看到的信息判断。<b>答案确认后不能修改</b>；点错了就在下一条的备注里说一声。",
        "introRules": "请独立完成，不要和别人商量。进度保存在这台电脑的这个浏览器里，中途关掉再打开可以接着标。请用普通窗口打开，不要用无痕或隐私窗口：那种窗口一关，进度就全没了，而且页面发现不了。同一时间只开一个窗口，也不要和别人共用同一个浏览器。不需要考虑任何系统是怎么实现的，按你的直觉判断就行。",
        "nameLabel": "<b>你的名字或代号</b>（只用英文字母、数字和连字符，会成为结果文件名）",
        "namePlaceholder": "例如 labeller-a",
        "start": "开始",
        "resume": "找到上次的进度：已标 {n} 条，会接着标。",
        "nameBad": "名字里要有英文字母或数字，例如 labeller-a。",
        "quote": "引用了 {who} 的消息：“{text}”",
        "attached": "附件：{list}",
        "openRun": "{list} 正在处理这个人之前交给它的任务，还没做完",
        "aiTag": "（AI）",
        "noText": "（没有文字）",
        "given": "你的答案：{answer}",
        "bar": "第 {chat} 段 / 共 {chats} 段 · 本段第 {nth} 条 / 共 {inChat} 条 · 总进度 {pos} / {items}",
        "roomTitle": "这个群",
        "people": "群里的人：{list}",
        "aiMembers": "AI 成员：",
        "member": "<b>{name}</b>（@{handle}{general}）{desc}",
        "general": "，通用助手",
        "desc": "：{text}",
        "panelTitle": "黄色那条消息，应该由谁来回？",
        "optNobody": "没有 AI 应该回（包括该由人来回的）",
        "optOne": "应该由<b>一个</b> AI 回（下面勾选所有你认为可以的；勾了几个表示任意一个回都行）",
        "optAll": "这几个 AI <b>都</b>应该回（只在消息明确要好几个 AI 一起做事时选）",
        "notePlaceholder": "备注（可不填）：拿不准的原因，或者上一条点错了",
        "ok": "确定",
        "needKind": "先选一种情况",
        "needNoMembers": "选了「没有 AI 应该回」就不要勾选成员",
        "needOne": "勾选至少一个 AI",
        "needTwo": "勾选至少两个 AI",
        "confirm": "再点一次确认：{answer}",
        "confirmHint": "确认后不能修改",
        "partial": "下载目前的结果",
        "endNotePrefix": "结束时补充：",
        "doneTitle": "标完了，谢谢！",
        "endNoteLabel": "最后一条如果点错了，或者还有想补充的，写在这里（可不填）：",
        "doneCount": "一共 {n} 条。请把下面这个文件发回给把这个页面发给你的人：",
        "download": "下载结果（{file}）",
        "downloadCsv": "另存一份表格（CSV）",
        "doneKeep": "在另一位标注人完成之前，请不要把你的答案给别人看。",
    },
    "en": {
        "title": "Room Benchmark labelling",
        "warnHead": "This browser cannot keep your progress right now. ",
        "warnRunning": "If you refresh or close this page, the answers you have given are lost. Please do not go on, and do not close this window: click “Download what I have so far” at the bottom of the page, send the file to the person who sent you this page, and ask what to do.",
        "warnBefore": "Please do not start yet: use another browser, or check whether this browser is set to stop sites from saving data, then open this page again.",
        "lockTitle": "This window is behind",
        "lockWhy": "Another window or tab has gone further under the same name. This window cannot go on, so that it does not overwrite the answers given there.",
        "lockWhat": "Please close this window and go on in the other one. If the other one is already closed, click the button below to go on from the saved progress.",
        "lockButton": "Go on from the saved progress",
        "and": " and ",
        "or": " or ",
        "comma": ", ",
        "guideTitle": "How to decide",
        "guide": """<p>Think like a <b>normal member of the team</b>: how would you want the AIs in this group to behave?</p>
<ul>
<li><b>Most messages need no AI reply.</b> Small talk, people talking to each other, announcements, “got it”, “lol”, “👍”: the AIs should not jump in.</li>
<li><b>If a person should answer, choose “No AI should reply”.</b> For example “Who is free for the 3pm meeting?” or “@Tom can you take a look?”</li>
<li><b>Use the context.</b> Who just asked what, which AI just answered, whether this person is following up on the same thing, and whether so much time has passed that the topic has changed.</li>
<li><b>Pick the AI whose job fits best.</b> Looking things up goes to the research one, working out numbers to the analysis one, writing to the writing one. If none clearly fits, pick the one marked “general assistant”.</li>
<li><b>Mentioning an AI is not calling it.</b> “Analyst's chart earlier was nice” is talking about it, not calling it. The @ in “use it like <code>@assistant</code>” or “send the email to a@example.com” does not count as calling either.</li>
<li><b>Respect corrections and requests to stop.</b> “I wasn't asking you”, “stop replying”, “never mind, no need”: choose “No AI should reply” for all of these.</li>
</ul>""",
        "introCount": "You will see {chats} group chats, with {items} messages for you to judge in all. For each one you answer a single question:",
        "question": "When this message was sent, which AI should reply? Or should no AI reply?",
        "introHow": "The chat is shown <b>one message at a time</b>: you see only what happened before this message, and what comes after it appears once you have chosen your answer. This is on purpose. Please judge from what could be seen at that moment. <b>An answer cannot be changed once it is confirmed</b>; if you clicked wrong, say so in the note of the next message.",
        "introRules": "Please work on your own and do not discuss it with anyone. Your progress is kept in this browser on this computer, so you can close the page part-way and open it again to go on. Please use an ordinary window, not a private or incognito one: closing that kind of window loses all your progress, and the page cannot tell. Keep only one window open at a time, and do not share a browser with anyone else. You do not need to think about how any system works. Go with your own judgement.",
        "nameLabel": "<b>Your name or a code name</b> (English letters, digits and hyphens only; it becomes the name of the results file)",
        "namePlaceholder": "for example labeller-a",
        "start": "Start",
        "resume": "Found your earlier progress: {n} answered so far. You will go on from there.",
        "nameBad": "The name needs English letters or digits, for example labeller-a.",
        "quote": "quotes {who}'s message: “{text}”",
        "attached": "attached: {list}",
        "openRun": "{list}: still working on a task this person gave earlier, not finished yet",
        "aiTag": " (AI)",
        "noText": "(no text)",
        "given": "Your answer: {answer}",
        "bar": "Chat {chat} of {chats} · message {nth} of {inChat} in this chat · {pos} of {items} done in all",
        "roomTitle": "This group",
        "people": "People in the group: {list}",
        "aiMembers": "AI members:",
        "member": "<b>{name}</b> (@{handle}{general}){desc}",
        "general": ", general assistant",
        "desc": ": {text}",
        "panelTitle": "Who should reply to the message in yellow?",
        "optNobody": "No AI should reply (this includes messages a person should answer)",
        "optOne": "<b>One</b> AI should reply (tick every AI you would accept below; ticking several means any one of them may reply)",
        "optAll": "<b>All</b> of these AIs should reply (only when the message clearly asks several AIs to do something together)",
        "notePlaceholder": "Note (optional): why you were unsure, or that you clicked wrong on the message before",
        "ok": "Confirm",
        "needKind": "Choose one of the three first",
        "needNoMembers": "With “No AI should reply”, do not tick any AI",
        "needOne": "Tick at least one AI",
        "needTwo": "Tick at least two AIs",
        "confirm": "Click again to confirm: {answer}",
        "confirmHint": "It cannot be changed once confirmed",
        "partial": "Download what I have so far",
        "endNotePrefix": "Added at the end: ",
        "doneTitle": "All done, thank you!",
        "endNoteLabel": "If you clicked wrong on the last message, or want to add anything, write it here (optional):",
        "doneCount": "{n} answers in all. Please send the file below back to the person who sent you this page:",
        "download": "Download the results ({file})",
        "downloadCsv": "Also save a sheet (CSV)",
        "doneKeep": "Please do not show your answers to anyone until the other labeller has finished.",
    },
}


# The chat data rides base64-encoded so that opening the file in an editor does not show the chats.
# That is a courtesy to the labeller, not a protection.
_PAGE = r"""<!doctype html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root { --bg:#f6f6f3; --card:#fff; --ink:#1c1c1a; --mute:#6b6b66; --line:#deded8; --ai:#eef3fb; --now:#fff6d6;
          --accent:#2f5fd0; --ok:#1d7a46; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#161615; --card:#222220; --ink:#ecece6; --mute:#a3a39c; --line:#3a3a36; --ai:#1f2a3d; --now:#3d3516;
            --accent:#8fb0ff; --ok:#6fd39a; } }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--ink);
         font:16px/1.55 -apple-system,"PingFang SC","Microsoft YaHei","Segoe UI",sans-serif; }
  main { max-width: 820px; margin: 0 auto; padding: 16px 16px 120px; }
  h1 { font-size: 20px; margin: 8px 0 12px; } h2 { font-size: 16px; margin: 0 0 8px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; margin:12px 0; }
  .mute { color:var(--mute); font-size:14px; }
  .bar { position: sticky; top: 0; background:var(--bg); padding:8px 0; z-index: 2; border-bottom:1px solid var(--line); }
  .msg { padding:8px 10px; border-radius:8px; margin:6px 0; border:1px solid transparent; overflow-wrap:anywhere; }
  .msg .text { white-space:pre-wrap; }
  .msg.ai { background:var(--ai); } .msg.now { background:var(--now); border-color:#d6b23a; }
  .who { font-weight:600; } .when { color:var(--mute); font-size:13px; margin-left:6px; }
  .extra { color:var(--mute); font-size:14px; } .given { color:var(--ok); font-size:13px; margin-top:2px; }
  label.opt { display:block; padding:6px 8px; border-radius:6px; cursor:pointer; }
  label.opt:hover { background:var(--bg); }
  button { font:inherit; padding:9px 16px; border-radius:8px; border:1px solid var(--accent); background:var(--accent);
           color:#fff; cursor:pointer; } button.plain { background:transparent; color:var(--accent); }
  button:disabled { opacity:.45; cursor:not-allowed; }
  input[type=text], textarea { font:inherit; width:100%; padding:8px; border-radius:8px; border:1px solid var(--line);
           background:var(--card); color:var(--ink); }
  ul { margin:6px 0; padding-left: 20px; } li { margin:3px 0; }
  .members { margin: 6px 0 6px 18px; }
  .warn { border-color:#c9862b; background:var(--now); }
</style>
</head>
<body>
<main id="app"></main>
<script>
"use strict";
const DATA = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob("__DATA__"), c => c.charCodeAt(0))));
const T = __STRINGS__;   // the page's own words, in one language
const ITEMS = [];
DATA.chats.forEach((c, ci) => c.messages.forEach((m, mi) => { if (!m.ai) ITEMS.push({ c: ci, m: mi }); }));
const app = document.getElementById("app");
let state = null;        // { labeller, pos, answers: { "chat\tid": {kind, members, note} } }
let armed = false;       // the confirm button was pressed once for the current choice
let armedAt = 0;         // when; a second press within half a second is a double-click, not a confirmation
let storageOk = true;    // false once this browser has refused to keep progress

const esc = s => String(s).replace(/[&<>"]/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[ch]));
// T's text with its {slots} filled. One pass: a value that itself holds "{...}" is left as it is.
const fmt = (s, v) => s.replace(/\{(\w+)\}/g, (_, k) => v[k]);
const storeKey = name => "room-benchmark-label:" + DATA.id + ":" + name;
const keyOf = (ci, mi) => DATA.chats[ci].chat + "\t" + DATA.chats[ci].messages[mi].id;
function load(name) { try { return JSON.parse(localStorage.getItem(storeKey(name)) || "null"); } catch (e) { return null; } }
function save() {
  const text = JSON.stringify(state);
  try { localStorage.setItem(storeKey(state.labeller), text); storageOk = localStorage.getItem(storeKey(state.labeller)) === text; }
  catch (e) { storageOk = false; }
}
function probeStorage() {
  try {
    const k = "room-benchmark-label:probe";
    localStorage.setItem(k, "1");
    const ok = localStorage.getItem(k) === "1";
    localStorage.removeItem(k);
    return ok;
  } catch (e) { return false; }
}
// Another copy of this page (a second tab or window) has gone further for the same labeller.
function behind() { const other = load(state.labeller); return !!other && other.pos > state.pos; }
function storageWarning() {
  if (storageOk) return "";
  return `<div class="card warn" id="warn"><b>${T.warnHead}</b>${state ? T.warnRunning : T.warnBefore}</div>`;
}
function showStorageWarning() {   // for screens that are not redrawn after a save
  if (!storageOk && !document.getElementById("warn")) app.insertAdjacentHTML("afterbegin", storageWarning());
}
function lock() {
  app.innerHTML = `
    <h1>${T.lockTitle}</h1>
    <div class="card warn">
      <p>${T.lockWhy}</p>
      <p>${T.lockWhat}</p>
      <p><button id="reload">${T.lockButton}</button></p>
    </div>`;
  document.getElementById("reload").addEventListener("click", () => {
    const name = state.labeller;
    state = load(name) || state; render();
  });
}

function answerText(a) {
  if (a.kind === "nobody") return "nobody";
  return a.members.join(a.kind === "all_of" ? T.and : T.or);
}

function intro() {
  app.innerHTML = `
    <h1>${T.title}</h1>
    ${storageWarning()}
    <div class="card">
      <p>${fmt(T.introCount, { chats: DATA.chats.length, items: ITEMS.length })}</p>
      <p><b>${T.question}</b></p>
      <p>${T.introHow}</p>
      <p class="mute">${T.introRules}</p>
    </div>
    <div class="card"><h2>${T.guideTitle}</h2>${T.guide}</div>
    <div class="card">
      <label for="who">${T.nameLabel}</label>
      <p><input type="text" id="who" autocomplete="off" placeholder="${T.namePlaceholder}"></p>
      <p><button id="go">${T.start}</button> <span class="mute" id="resume"></span></p>
    </div>`;
  const who = document.getElementById("who"), resume = document.getElementById("resume");
  const clean = () => who.value.trim().toLowerCase().replace(/[^a-z0-9_-]/g, "");
  who.addEventListener("input", () => {
    const old = clean() && load(clean());
    resume.textContent = old ? fmt(T.resume, { n: old.pos }) : "";
  });
  document.getElementById("go").addEventListener("click", () => {
    const name = clean();
    if (!name) { resume.textContent = T.nameBad; who.focus(); return; }
    state = load(name) || { labeller: name, pos: 0, answers: {} };
    save(); render();
  });
}

function messageHtml(ci, mi, isNow) {
  const m = DATA.chats[ci].messages[mi];
  const extra = [];
  if (m.quote) extra.push(fmt(T.quote, { who: esc(m.quote.sender), text: esc(m.quote.text) }));
  if (m.attachments.length) extra.push(fmt(T.attached, { list: esc(m.attachments.join(T.comma)) }));
  if (m.open_runs.length) extra.push(fmt(T.openRun, { list: esc(m.open_runs.join(T.comma)) }));
  const given = !m.ai && !isNow && state.answers[keyOf(ci, mi)];
  const day = m.time.slice(0, 10), dayBefore = mi > 0 ? DATA.chats[ci].messages[mi - 1].time.slice(0, 10) : "";
  const when = (day !== dayBefore ? day.slice(5) + " " : "") + m.time.slice(11, 16);   // the date, when the day changes
  return `<div class="msg ${m.ai ? "ai" : ""} ${isNow ? "now" : ""}" ${isNow ? 'id="now"' : ""}>
    <span class="who">${esc(m.sender)}${m.ai ? T.aiTag : ""}</span><span class="when">${esc(when)}</span>
    ${extra.map(e => `<div class="extra">[${e}]</div>`).join("")}
    <div class="text">${esc(m.text) || `<span class="mute">${T.noText}</span>`}</div>
    ${given ? `<div class="given">${fmt(T.given, { answer: esc(answerText(given)) })}</div>` : ""}</div>`;
}

function render() {
  armed = false;
  if (state.pos >= ITEMS.length) { finish(); return; }
  const { c: ci, m: mi } = ITEMS[state.pos];
  const chat = DATA.chats[ci];
  const inChat = ITEMS.filter(x => x.c === ci);
  const nth = inChat.findIndex(x => x.m === mi) + 1;
  let transcript = "";
  for (let i = 0; i <= mi; i++) transcript += messageHtml(ci, i, i === mi);
  app.innerHTML = `
    ${storageWarning()}
    <div class="bar mute">${fmt(T.bar, { chat: ci + 1, chats: DATA.chats.length, nth, inChat: inChat.length,
                                         pos: state.pos, items: ITEMS.length })}</div>
    <div class="card">
      <h2>${T.roomTitle}</h2>
      <div>${fmt(T.people, { list: esc(chat.people.join(T.comma)) })}</div>
      <div>${T.aiMembers}</div>
      <ul>${chat.ai.map(a => "<li>" + fmt(T.member, { name: esc(a.name), handle: esc(a.handle),
        general: a.default ? T.general : "", desc: a.description ? fmt(T.desc, { text: esc(a.description) }) : "" }) + "</li>").join("")}</ul>
      <details><summary class="mute">${T.guideTitle}</summary>${T.guide}</details>
    </div>
    <div class="card">${transcript}</div>
    <div class="card" id="panel">
      <h2>${T.panelTitle}</h2>
      <label class="opt"><input type="radio" name="kind" value="nobody"> ${T.optNobody}</label>
      <label class="opt"><input type="radio" name="kind" value="one_of"> ${T.optOne}</label>
      <label class="opt"><input type="radio" name="kind" value="all_of"> ${T.optAll}</label>
      <div class="members">${chat.ai.map((a, i) => `<label class="opt"><input type="checkbox" name="member" value="${i}"> ${esc(a.name)}</label>`).join("")}</div>
      <p><textarea id="note" rows="2" placeholder="${T.notePlaceholder}"></textarea></p>
      <p><button id="ok" disabled>${T.ok}</button> <span class="mute" id="hint"></span></p>
    </div>
    <p class="mute"><button class="plain" id="partial">${T.partial}</button></p>`;
  const kinds = [...document.querySelectorAll('input[name="kind"]')];
  const boxes = [...document.querySelectorAll('input[name="member"]')];
  const ok = document.getElementById("ok"), hint = document.getElementById("hint");
  const current = () => {
    const kind = (kinds.find(k => k.checked) || {}).value;
    const members = boxes.filter(b => b.checked).map(b => chat.ai[+b.value].name);
    return { kind, members };
  };
  const problem = a => !a.kind ? T.needKind
    : a.kind === "nobody" ? (a.members.length ? T.needNoMembers : "")
    : a.kind === "one_of" ? (a.members.length ? "" : T.needOne)
    : (a.members.length >= 2 ? "" : T.needTwo);
  const refresh = () => {
    armed = false;
    const a = current(), p = problem(a);
    boxes.forEach(b => { b.disabled = a.kind === "nobody"; if (b.disabled) b.checked = false; });
    ok.disabled = !!p; ok.textContent = T.ok; hint.textContent = p;
  };
  kinds.forEach(k => k.addEventListener("change", refresh));
  boxes.forEach(b => b.addEventListener("change", () => {
    if (!kinds.some(k => k.checked)) kinds.find(k => k.value === "one_of").checked = true;
    refresh();
  }));
  ok.addEventListener("click", () => {
    const a = current();
    if (problem(a)) return;
    if (behind()) { lock(); return; }
    if (!armed) {   // first press shows what will be recorded; nothing further is revealed yet
      armed = true; armedAt = Date.now();
      ok.textContent = fmt(T.confirm, { answer: answerText(a) }); hint.textContent = T.confirmHint;
      return;
    }
    if (Date.now() - armedAt < 500) return;   // the second half of a double-click
    state.answers[keyOf(ci, mi)] = { kind: a.kind, members: a.members, note: document.getElementById("note").value.trim() };
    state.pos += 1; save(); render();
  });
  document.getElementById("partial").addEventListener("click", () => download());
  const now = document.getElementById("now");
  if (now) now.scrollIntoView({ block: "center" });
}

// The note of an answer; what was typed on the finish screen goes with the last message's.
function noteOf(a, isLast) {
  return [a.note || "", isLast && state.endNote ? T.endNotePrefix + state.endNote : ""].filter(Boolean).join(" | ");
}

function labelLines() {
  return ITEMS.map(({ c, m }, i) => {
    const chat = DATA.chats[c], msg = chat.messages[m], a = state.answers[keyOf(c, m)];
    if (!a) return null;
    const note = noteOf(a, i === ITEMS.length - 1);
    // JSON.stringify leaves U+2028 and U+2029 raw; escaped, no reader can take them for the end of a line
    return JSON.stringify({ chat: chat.chat, id: msg.id, answer: { kind: a.kind, members: a.members }, note })
      .replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029");
  }).filter(Boolean).join("\n") + "\n";
}

function sheetCsv() {
  const q = s => '"' + String(s).replace(/"/g, '""') + '"';
  const lastItem = ITEMS[ITEMS.length - 1];
  const rows = [["chat", "id", "time", "sender", "message", "answer", "note"]];
  DATA.chats.forEach((chat, ci) => {
    const ai = chat.ai.map(a => `${a.name} (@${a.handle}${a.default ? ", default" : ""}): ${a.description}`).join("; ");
    rows.push([chat.chat, "", "", "ROOM", `People: ${chat.people.join(", ")} · AI members: ${ai}`, "—", ""]);
    chat.messages.forEach((m, mi) => {
      const a = state.answers[keyOf(ci, mi)];
      rows.push([chat.chat, m.id, m.time, m.sender + (m.ai ? " (AI)" : ""), m.text,
                 m.ai ? "—" : (a ? answerText(a) : ""), a ? noteOf(a, ci === lastItem.c && mi === lastItem.m) : ""]);
    });
  });
  return "﻿" + rows.map(r => r.map(q).join(",")).join("\r\n") + "\r\n";
}

function saveFile(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function download() { saveFile(state.labeller + ".jsonl", labelLines(), "application/octet-stream"); }

function finish() {
  app.innerHTML = `
    <h1>${T.doneTitle}</h1>
    ${storageWarning()}
    <div class="card">
      <label for="endnote">${T.endNoteLabel}</label>
      <p><textarea id="endnote" rows="2"></textarea></p>
    </div>
    <div class="card">
      <p>${fmt(T.doneCount, { n: Object.keys(state.answers).length })}</p>
      <p><button id="dl">${fmt(T.download, { file: esc(state.labeller) + ".jsonl" })}</button>
         <button class="plain" id="csv">${T.downloadCsv}</button></p>
      <p class="mute">${T.doneKeep}</p>
    </div>`;
  const endnote = document.getElementById("endnote");
  endnote.value = state.endNote || "";
  endnote.addEventListener("input", () => { state.endNote = endnote.value.trim(); save(); showStorageWarning(); });
  document.getElementById("dl").addEventListener("click", () => download());
  document.getElementById("csv").addEventListener("click",
    () => saveFile("room-benchmark-" + state.labeller + ".csv", sheetCsv(), "text/csv"));
}

window.addEventListener("storage", e => {   // another tab or window saved progress for this labeller
  if (!state || e.key !== storeKey(state.labeller)) return;
  if (behind()) { lock(); return; }
  const other = load(state.labeller), endnote = document.getElementById("endnote");
  if (other && endnote && (other.endNote || "") !== (state.endNote || "")) {   // both on the finish screen
    state.endNote = other.endNote || ""; endnote.value = state.endNote;
  }
});
storageOk = probeStorage();
intro();
</script>
</body>
</html>
"""
