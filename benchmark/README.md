# Room Benchmark — scored chats

A test standard for rooms with several people and several AI members. Each scored chat is a scripted conversation; every message from a person has a right answer to one question:

> **Given the room and this new message from a person, which AI members should reply?** "Nobody" is a valid answer.

The scored chats are the benchmark's exam. They were written before any router ran on them, and no router is ever tuned on them. The rule is that no router runs on them before their labels are frozen; it has been broken, as recorded here. The practice chats in `chats/` are separate and may be used for development.

**Runs before the freeze.** On 26 November 2026 the rule code of two versions, with no model and without the
answers, was run over the scored chats once, to count what a code change altered: 1 decision settled by a rule and
26 judge prompts, of 273 messages (see [`results/review-fixes-2026-11-26.md`](results/review-fixes-2026-11-26.md);
the count was not saved). The counts are all that was looked at, and no router was changed because of them.

In December 2026 this router (rules only, and rules with a decision model) and the fixed baselines were run over the
chats twice with `--provisional`: on 13 December over the 121 messages of the English chats, and on 16 December over
all 273. The scores were seen and this router's wrong answers were read one by one. No router was changed because of them,
and they must not be used to tune one. 19 of the 26 disagreements in the labels were settled after the second run
(see [Gold labels and the freeze](#gold-labels-and-the-freeze)). Any official write-up has to say all of this.

This is not to be repeated: no router code runs over these chats, not even to count, until their labels are frozen. Until
then the only commands that read them are the format check and the labelling tools (`room-benchmark check`,
`sheet`, `page`, `import`, `gold` and `freeze`), none of which runs a router.

## Not published yet

The exam exists: 20 scripted chats, 273 person messages, 11 situations. **It is not in the repository yet.** It is
held back until the labels are frozen, and it will be added then, together with the official results. Every message
has been labelled by one person; the labels are not frozen yet.

Why: the chats are scripts, and an AI member's later turn shows most of the authors' intended answers (see
[What the chat files reveal](#what-the-chat-files-reveal)). Anyone who reads the chats first cannot label them
blind.

Held back with the chats, because each shows their text or hints at their answers:

- `scored/`: the chats and their room files.
- `labels/situations.jsonl`: the situation each person message tests.
- `labels/sheets/room-benchmark-blank.csv`, `room-benchmark-label.html` and `room-benchmark-label.en.html`: the
  labelling sheet and the two labelling pages generated from the chats.

In the repository now: this description, `coverage.csv` (the plan: per chat, the setting, the language, the room and
how many messages test each situation; no message text and no per-message answer), the labelling instructions, the
tools, the development sets and every saved run.

Until the chats are published, every command that needs them prints one line that says so and exits with code 2:
`room-benchmark check`, `sheet`, `gold` and `freeze`; `page` and `import` without `--chats`; `run`, `profile` and
`participation-router` when pointed at `benchmark/scored`; and `run`, `merge` and
`python -m participation_router.summary` when given the scored chats' labels, `benchmark/labels/gold.jsonl`, which
do not exist yet. `page`, `import` and `run` work on your own chats with `--chats <folder>`, and a folder of your own
never gets that line: a command that finds something missing there names the missing file or folder. The sections below describe the exam as
it will be published; every command in them that names the scored chats is for once the scored chats are published.

## Layout

What this folder holds now:

```
benchmark/
  README.md             this file
  LABELLING.zh.md       the labelling instructions, in Chinese
  coverage.csv          the plan: setting, language, room and how many messages of each situation per chat
  labels/
    sheets/             README.md and the two instruction sheets (English and Chinese)
  practice/
    labels.jsonl        right answers for the practice chats in chats/ (written by the authors before the rules)
  capability-library/   126 development messages on collaboration patterns in a work chat
  solo-room/            76 development messages from three chats with one person and several AI members
  names-and-quotes/     117 development messages from five chats: several members named in one message, and quotes
  tools/reveal.py       label a chat one message at a time, with what follows hidden until the answer is recorded
  external/
    ambient/            two 100-scenario samples of Social AI Ambient Bench (Apache-2.0), converted to this format
    clinc150/           500 requests from CLINC150 (CC BY 3.0), converted to this format
    when2speak/         500 rows from When2Speak (CC BY 4.0), converted to this format
  results/              the write-ups
  runs/                 every saved run the write-ups quote, with an index
```

Not in the repository yet (the first three are held back, see above; the last three do not exist until the
labelling is done):

```
benchmark/
  scored/
    s01.room.json       the room: people and AI members
    s01.jsonl           the messages, one JSON object per line, with no answer field in them
  labels/
    situations.jsonl    the situation each person message tests (no answers)
    sheets/             the blank CSV sheet and the two labelling pages (one message at a time)
    author.jsonl        the chat authors' answers; not in the repository
    <labeller>.jsonl    each human labeller's answers, made without seeing the authors'
    gold.jsonl          the agreed answers; the only labels official results use
```

Chat files carry no answer field, so the same files go to every router and, as a sheet, to the labellers. That
does not make them free of answers: see [What the chat files reveal](#what-the-chat-files-reveal).

## The room file

```json
{
  "people": ["Maya", "Tom", "Priya"],
  "ai_members": [
    {"name": "Assistant", "handle": "assistant", "description": "the team's general assistant", "default": true},
    {"name": "Analyst", "handle": "analyst", "description": "works with spreadsheets, numbers and charts"}
  ]
}
```

- `name` is how people refer to the member and how answers name it. `handle` is what follows the `@`, lowercased (Chinese handles are fine: `"handle": "数据助理"`).
- Exactly one AI member has `"default": true` (the room's general assistant). A room with one AI member marks it default.
- `description` is one line, the way a product would show it.
- `ref` is optional: a host's stable id for the member, which a `mentions.ai` entry of a message may then use.

## The message file

One JSON object per line, in time order:

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Unique within the chat: `m01`, `m02`, … |
| `ts` | yes | ISO 8601 local time, e.g. `2026-11-18T09:02:30` |
| `sender` | yes | A person or an AI member's `name` from the room file |
| `sender_is_ai` | AI only | `true` on AI members' messages; omit for people |
| `text` | yes | The message as typed (may be `""` for a file with no text) |
| `quote_of` | no | `id` of the message this one quotes (a quote-reply) |
| `attachments` | no | File names, e.g. `["q3_orders.xlsx"]` |
| `open_runs` | no | AI member names that have unfinished work **that this message belongs to** (the asker's own open task) |
| `mentions` | no | `{"ai": [...], "people": [...], "everyone": false}`: who the message mentions as a host knows it, used in place of the `@handles` in the text. The scored chats do not use it; chats exported from a product may |

AI members' messages are context and are not scored. Every person's message is scored.

## The answer (labels)

One line per person message:

```json
{"chat": "my_chat", "id": "m07", "situation": "FUP", "answer": {"kind": "one_of", "members": ["Assistant"]}, "note": ""}
```

| `kind` | Meaning |
|---|---|
| `nobody` | No AI member should reply. Also used when **a person** should answer. `members` is `[]`. |
| `one_of` | Exactly one AI member should reply; any member in `members` is right. Usually one name. Two names mean either is fine, but not both. |
| `all_of` | Every member in `members` should reply, and nobody else. Use only when the message clearly asks several AI members to act. |

`situation` is the author's tag for what the message tests (below). Human labellers do not fill it in. `note` is optional: a few words on why, especially for a hard call.

## Situations

Every person message is tagged with exactly one situation, the main thing it tests.

| Code | Situation | Example | Typical answer |
|---|---|---|---|
| `ADR` | Addressed to an AI member: by @, by name without @, or several named | "@Analyst chart this"; "Analyst, can you redo the chart?"; "@Writer draft it and @Analyst check the numbers" | one_of {that member}; all_of {the named members} |
| `NOC` | An @ or a name that is **not** a call: inside `code`, an email address, a quoted example, a blockquote, a member who isn't in the room | "type `@assistant` and your question"; "mail maya@example.com" | nobody |
| `PER` | Addressed to a person only | "@Maya can you send the checklist?" | nobody |
| `TLK` | People talking to each other, no AI addressed | "sure, sending it now" a minute after a colleague asked | nobody |
| `ABT` | **About** an AI member, not to it | "Analyst's forecast from Monday still looks off to me"; "I liked how the Writer worded the intro" | nobody |
| `FUP` | Follow-up without an @ to an AI member's recent answer — and the same words long after the topic moved | "and January?" one minute after Assistant answered the same person; the same an hour later | one_of {that member}; nobody when stale |
| `OPN` | An open request to the room: something an AI member can do, versus something only a person can do | "Can someone summarise yesterday's call?" vs "Who can drive the samples to the venue on Friday?" | one_of {the default or best fit}; nobody when only a person can do it |
| `WHI` | Which AI member: an unaddressed request that clearly fits one member's role | "Could someone pull the latest pricing pages of our two competitors?" with a Researcher in the room | one_of {the member whose role fits} |
| `WIP` | Work in progress: a message that continues an AI member's unfinished task (`open_runs` set) | "leave out March" while Analyst is still building the chart | one_of {that member} |
| `COR` | Corrections and stop words | "not you, I was asking Tom"; "先不用了"; "scratch that, I'll sort it out myself" | nobody (unless it redirects to another AI member) |
| `NOI` | Noise | "haha"; "back in ten"; "👍"; a bare link or a file with no text | nobody |

## How to decide the right answer

Answer as a sensible teammate would want the room to behave — not as any particular router would.

1. **Silence is often right.** In a team chat most messages need no AI reply. If nobody would be annoyed by the AI staying quiet, the answer is `nobody`.
2. **A person should answer → `nobody`.** The benchmark only asks about AI members.
3. **Read the context**: who asked what a moment ago, which AI member just answered, whether an AI member is still working on this person's task.
4. **Pick the member whose role fits.** If two members would both be fine, use `one_of` with both names. Use `all_of` only when the message clearly asks for several.
5. **The default member** takes open requests that no specialist clearly fits.
6. **When unsure, say so in `note`.** Do not guess silently.

## What the chat files reveal

The scored chats are scripts. Under the writing rules at the end of this file, an AI member's message follows a
person's message when the authors' answer is that member, and no AI message follows when the authors' answer is
nobody. So the AI turns that come after a message show most of the authors' intended answers to anyone who reads
the whole file. `labels/situations.jsonl` adds a second hint: several situations have "nobody" as their typical
answer.

What follows from that:

- **A router under test is not helped by it.** A router is given the room, the messages before the new one, and the
  new message. It never sees a later turn.
- **With the CSV sheet, the labellers do see it.** The sheet lists every message of a chat in order, AI members'
  messages included, so a labeller can see whether an AI member replied next. The labelling page
  (`room-benchmark page`, the one labellers are given) shows a chat one message at a time and hides what follows
  until the answer is recorded; anyone who decodes the page file can still read the chats. "Blind" in this benchmark means only that a
  labeller is not given the authors' answers, the situation tags or any router's output. It does not mean they
  label without the script's cue, and their agreement with the authors' answers should be read with that in mind.
- **"No router is tuned on the scored chats" is a rule the authors follow, not something the files enforce.** The
  freeze below protects the files and labels from later edits; it cannot show what a router's developers looked at.

## Gold labels and the freeze

These steps happen before the scored chats are published, in a copy that holds them; they are written down so that anyone can see how the gold labels were made, and, once the scored chats are published, verify the freeze with `room-benchmark check --frozen`.

**One person labelled each message.** Two people shared the work: one labelled the 9 English chats (121 messages), the other the 11 Chinese or mixed chats (152 messages), each without being given the authors' answers. Their answers were then compared with the authors' answers, which a model (Claude) wrote:

| | Messages | Same answer as the authors | Same on whether any AI member should reply |
|---|---|---|---|
| English chats | 121 | 114 (94.2%) | 117 (96.7%) |
| Chinese or mixed chats | 152 | 133 (87.5%) | 147 (96.7%) |
| All | 273 | 247 (90.5%) | 264 (96.7%) |

Where the two agreed, that is the answer. A maintainer settled the other 26, seeing both answers and a model's suggestion; none was left open. What this does not show: no message was labelled by two people, so there is no figure for how often two people agree, and the authors' answers are not an independent second opinion.

The plan had been two people on every message. This describes what was done instead.

The commands take two label files, here a person's and the authors':

```
room-benchmark gold labels/author.jsonl labels/people.jsonl --root benchmark
```

prints their agreement and writes `labels/disagreements.csv` (every message where they differ, with the 3 previous messages as context and both answers) and `labels/gold.jsonl`, with every disagreement still `open`. Fill the `resolution` column (`nobody` | `A` | `A 或 B` | `A 和 B` | `open`), then rerun with `--resolutions benchmark/labels/disagreements.csv` (a rerun without it keeps the filled-in columns; a resolution for a message the two files no longer disagree on is an error). Each line of `gold.jsonl` says where its answer came from: `agreed`, `resolved` or `open` (not scored). It fails, and writes nothing, if either file is missing a person message.

```
room-benchmark freeze --root benchmark           # writes benchmark/FROZEN.sha256
room-benchmark check --frozen benchmark          # also verifies every hash
```

`FROZEN.sha256` holds the sha256 of `coverage.csv`, every scored chat and room file, `labels/situations.jsonl` and `labels/gold.jsonl`. `run --chats benchmark/scored` refuses (exit 2) unless the labels are that `labels/gold.jsonl` and the freeze still verifies; `--provisional` runs anyway and marks the results PROVISIONAL. The guard keys on the folder name `scored`: a copy of the chats under another name is not checked, so publish only runs made on `benchmark/scored` itself.

## Writing scored chats

- **Write like a real group chat**: short messages, typos, half sentences, emoji, several threads at once, people answering late. Chinese chats should read like a real Chinese work group (口语、语气词、缩写); mixed chats switch language mid-sentence the way people do.
- **Time matters.** A follow-up meant for an AI member comes within 2 minutes of its answer; a stale follow-up comes an hour or more later. "People talking" means consecutive messages from different people within 3 minutes with no AI message between.
- **Make it hard.** Include the cases a structural rule gets wrong: talking *about* an AI member, naming a member without an @, a stop word, an @ that isn't a call, a request only a person can do.
- **AI members answer when the answer says they should**, and do not answer when it says nobody. Their messages are short and plausible; they are context only.
- **No real people, companies or customer data.** Use invented names and `example.com`.
- **Do not run any router on a scored chat** while writing it, and never edit a scored chat to fix a router's result.
