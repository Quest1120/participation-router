# Labelling sheets

**Not published yet:** `room-benchmark-blank.csv`, `room-benchmark-label.html` and `room-benchmark-label.en.html`,
the three files this page describes that are generated from the scored chats. They hold the chats' text, so they
are held back with the chats until the labels are frozen (see
[`../../README.md`](../../README.md#not-published-yet)). The two instruction sheets are here. Every command below
that reads the scored chats is for once the scored chats are published; to make a page for your own chats, use
`room-benchmark page <file>.html --chats <folder>`.

`room-benchmark-blank.csv` is the blank sheet for labelling the scored chats, exported on 19 November after the
chats' last edit (`room-benchmark sheet`). Each labeller fills in their own copy and does not look at
anyone else's. For the scored chats two people shared the work, one person per message (see
[`../../README.md`](../../README.md#gold-labels-and-the-freeze)). `标注说明.md` is the instruction sheet (in Chinese; the same text as
[`../../LABELLING.zh.md`](../../LABELLING.zh.md)). [`labelling-instructions.md`](labelling-instructions.md) is the
instruction sheet in English, written for the English labelling page below. The benchmark's own description of the
rules is in [`../../README.md`](../../README.md#how-to-decide-the-right-answer); do not give that to a labeller in
place of an instruction sheet.

What the sheet shows a labeller: every message of every chat in order, AI members' messages included. A labeller
therefore sees whether an AI member replied after the message they are labelling. See "What the chat files reveal"
in [`../../README.md`](../../README.md#what-the-chat-files-reveal).

When two people label the same chats, for example your own (the file and labeller names here are examples):

```bash
room-benchmark import labeller-a.csv labeller-a      # → benchmark/labels/labeller-a.jsonl
room-benchmark import labeller-b.csv labeller-b      # → benchmark/labels/labeller-b.jsonl
room-benchmark agree benchmark/labels/labeller-a.jsonl benchmark/labels/labeller-b.jsonl
```

Do not commit a filled-in sheet before the other labeller has finished.

## The labelling page (use this one)

`room-benchmark-label.html` is the same sheet as a page that shows each chat **one message at a time**
(`room-benchmark page`). Open it in a browser; it needs no network and sends nothing anywhere. The labeller sees a
chat up to the message to label, answers, and only then sees what followed; an answer cannot be changed after that.
Progress is kept in that browser, so the page can be closed and reopened. The page warns at the top when the
browser refuses to store it. It cannot tell a private window, which stores and then forgets on closing, so the
page and the instruction sheet ask for an ordinary window. A second copy of the page open for the same labeller
stops rather than overwrite the answers of the copy that is further along. At the end it gives `<name>.jsonl`:

```bash
room-benchmark import labeller-a.jsonl labeller-a   # checks every message is answered, then writes benchmark/labels/labeller-a.jsonl
```

The page's own words are in Chinese. `room-benchmark-label.en.html` is the same page in English
(`room-benchmark page --lang en`), with [`labelling-instructions.md`](labelling-instructions.md) as its
instruction sheet. Only the instructions are translated: the chats are shown as written, and many are in Chinese.
The two pages hold the same chats and export the same file, so one labeller may get the Chinese page and the other
the English one. A labeller keeps to one of them: whether a browser shares stored progress between two local files
differs from browser to browser.

The import prints every answer that carries a note. **Read them before building gold.** An answer cannot be
changed on the page, so a labeller who clicked wrong says so in the note of the next message (for the last message,
in a box on the finish screen, exported as "结束时补充：…" in that message's note, or "Added at the end: …"
from the English page). `agree` and `gold` compare
answers only, so a correction left in a note has to be applied to the answer by hand in the labels file.

A file downloaded part-way cannot be imported (every missing message is reported) and the page cannot resume
from it. It is a record of what was answered if the browser loses the progress; the labeller then starts again.

Why not the CSV: it lists every message in order, AI replies included, and the chats are written with an AI reply
wherever the author's answer says one is due. On our development chats, answering "whichever AI members speak before
the next person message" without reading the message reproduces 119 of 126 answers. A labeller working down the
sheet has the answer one row below the question. When those 126 were labelled again with what follows hidden,
121 answers stayed the same, so the effect may be small, but nothing in the CSV prevents it.

Regenerate both pages whenever a scored chat changes: `room-benchmark page benchmark/labels/sheets/room-benchmark-label.html`,
and the same with `room-benchmark-label.en.html --lang en`.
**Not once labelling has started.** Progress is stored under a hash of the chats, so a page regenerated after a
chat changed starts every labeller from the first message again, and it cannot read answers given to the earlier
page. Send each labeller one page file and keep to it. Two labellers should not share a browser profile: whoever types the same name
sees the other's answers.

What the page hides, it hides in normal use only. The chats sit in the file base64-encoded, so that opening it in
an editor or searching it does not show them; anyone who decodes the file can read them.
