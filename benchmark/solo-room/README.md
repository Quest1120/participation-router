# One-person-room cases

76 scored messages in three chats where **one person** works with several AI members. Written on 26 November 2026
after the side checks ([`../results/side-checks-2026-11-26.md`](../results/side-checks-2026-11-26.md)) showed the
router leaving a lone person unanswered, and that no room in our other test sets has exactly one person.

These are **development cases, not an exam**. The chats are invented, with invented names.

| Chat | Language | Room | What it covers |
|---|---|---|---|
| `solo_new` | English | 1 person, 4 AI members | Day one of a new workspace: greetings, vague openers, a first task, a file with no words, learning to @-mention, a sign-off |
| `solo_work` | English | 1 person, 4 AI members | A long working day: switching between specialists, quick and late follow-ups, notes to self, "ok", "stop", requests no specialist covers |
| `solo_zh` | Chinese | 1 person, 4 AI members | 一个人的工作区用一整天：交代任务、追问、换人、自言自语、贴备忘、让它停、收工 |

The format is the one in [`../README.md`](../README.md).

## How the answers were made

Two sets of answers exist, and they are not the same thing.

1. `labels/gold.jsonl`: one model session per chat wrote the chat and its own answers (`labels/author.jsonl`)
   without reading the router's code; three more sessions labelled each chat (`labeller1` to `labeller3`); gold is
   the majority (73 unanimous, 3 by two of three). These labellers were given the whole chat.
2. `labels/gold-sequential.jsonl`: three more sessions per chat, a different model (Claude Sonnet 5.5), labelled
   through [`../tools/reveal.py`](../tools/reveal.py), which shows a chat only up to the message being labelled
   (`sequential1` to `sequential3`; 69 unanimous, 7 by two of three).

The second set exists because the chats are written with an AI reply wherever the author's answer says one is due,
so a labeller who can read ahead can read the answer off the next line: "whichever AI members speak before the next
person message" reproduces 73 of the 76 answers in `gold.jsonl`.

The two sets agree on 67 messages. On 5 they differ only in which members are acceptable. On 4 they differ in
whether anyone should reply, and these are not noise, they are two open questions about the product:

| Message | Whole chat seen | One message at a time | The question |
|---|---|---|---|
| `solo_work` m32 "can anyone book me a table at Osteria Lupo for friday 7pm" | Assistant | nobody | In a one-person room, does the general assistant answer a request for something only a person can do? |
| `solo_work` m39 "what's my VAT number again" | Assistant | nobody | ... or a question only the person could know the answer to? |
| `solo_work` m29 "stop" (while Researcher is working) | Researcher | nobody | Is handing a stop word to the member that is working a "reply"? |
| `solo_new` m39 "actually never mind ... forget it" (while Analyst is working) | Analyst | nobody | The same. |

The labelling rules in [`../README.md`](../README.md) were written for rooms with several people ("something only a
person can do: nobody"). They do not say what a room with nobody else in it should do, and the sequential
labellers applied them as written. Until that is decided, results are reported against both sets.

**Read the numbers with this in mind:** every author, labeller and one of the two judges is a Claude model.

One more thing about the files: the default member was called something else when the chats were written, labelled
and run. It was renamed to `Assistant` afterwards, in the chats, in every label file and in the saved runs, so the
judge saw the old name. Three person messages address it by name (`solo_new` m34, `solo_work` m20, `solo_zh` m14).

The label files have no field that marks a message as arguable; many notes name a second acceptable answer. Messages
on which the three labellers of a set did not all agree: whole chat seen (`labeller1` to `labeller3`), `solo_new`
m39, m40 · `solo_zh` m37; one message at a time (`sequential1` to `sequential3`), `solo_new` m12, m29, m39 ·
`solo_zh` m07, m16, m35, m37.

## Results

In [`../results/solo-room-rule.md`](../results/solo-room-rule.md), with the saved runs in
[`../runs/solo-room-2026-11-26/`](../runs/solo-room-2026-11-26/).

## Run it

```
room-benchmark run --chats benchmark/solo-room/chats \
  --labels benchmark/solo-room/labels/gold.jsonl --judge siliconflow --runs 3
```
