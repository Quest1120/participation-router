# Names-and-quotes cases

117 scored messages in five chats, written on 26 November 2026 to cover two things the other development sets
hardly contain:

- a message that **names two or more AI members**, nearly always without an `@` (49 messages in the `mm_*` chats,
  four of which carry an `@` on one of the members);
- a message that **quotes an earlier one** (36 messages, 32 of them in the `mq_*` chats). The capability-library
  cases, the one-person chats and the practice chats hold four quoting messages between them.

These are **development cases, not an exam**. The chats are invented, with invented names.

| Chat | Language | Room | Scored | What it is |
|---|---|---|---|---|
| `mm_agency` | English | 3 people, 4 AI members | 23 | A marketing agency's client channel in a crunch week |
| `mm_store` | English | 2 people, 5 AI members | 22 | Two founders of an online store; members with two-word names and short handles (`analyst`, `copy`, `support`) |
| `mm_zh` | Chinese | 3 people, 5 AI members | 24 | 小公司准备促销；成员名字就是普通名词（文案、设计师、客服），打字不加 @ |
| `mq_studio` | English | 3 people, 5 AI members | 24 | A product studio writing a proposal; people reply to specific messages with the quote feature |
| `mq_zh` | Chinese | 3 people, 5 AI members | 24 | 小团队赶投标方案，经常引用某一条消息来回 |

The format is the one in [`../README.md`](../README.md). In these label files `situation` holds this set's own
category, not a code from that README:

| Category | n | What the person does | Answer |
|---|---|---|---|
| A | 15 | Names two or three members and gives each its own piece of work to start now | all of them |
| G | 3 | Names three members; two get a task, the third is only mentioned | the two |
| B | 6 | "X or Y, whoever is free" | either one, not both |
| C | 7 | An order: X first, Y only once X is done | X |
| D | 7 | Asks one member to check, use or continue another member's work (3 of these quote that work) | the one asked |
| E | 9 | Only talks about members: praise, a complaint, a status remark to a colleague | nobody (7), or the one member asked (2) |
| F | 5 | A member's name used as an ordinary word ("the client's assistant", "i can support you on the call") | nobody |
| Q1 | 6 | Quotes a member's message and asks about it, naming nobody | the quoted member |
| Q2 | 8 | Quotes member X's message and asks member Y, by name, to do something with it | Y |
| Q3 | 4 | Quotes X's message, mentions Y in passing, the request is still for X | X |
| Q4 | 4 | Quotes a member's message and addresses a person by name about it | nobody |
| Q5 | 4 | Quotes a person's message and asks a member by name to act on it | that member |
| Q6 | 4 | Quotes a member's message only to approve or close the topic ("perfect, thanks") | nobody |
| Q7 | 2 | Quotes a member's message and gives two other members a task each | both |
| other | 33 | The ordinary messages around them | nobody (19), one member (14) |

Six messages in the whole set use an `@`; in three of them (`mm_agency` m50, `mm_store` m41, `mm_zh` m17) one
member carries an `@` and a second, named without one, gets a task of its own.

## How the answers were made

One model session per chat (Claude Sonnet 5.5) wrote the chat and its own answers (`labels/author.jsonl`) from a
brief listing the categories above, without reading the router's code or any results. Three more sessions per chat
labelled it through [`../tools/reveal.py`](../tools/reveal.py), which shows a chat only up to the message being
labelled (`labels/sequential1.jsonl` to `sequential3.jsonl`). `labels/gold.jsonl` is their majority: 116 messages
unanimous, 1 by two of three (`mm_zh` m41). The authors' own answers match gold on 116; on `mq_zh` m08 the author
said nobody and all three labellers said 文案.

**Read the numbers with this in mind:** every author and labeller here is the same model. Agreement this high says
the cases are clear to that model, not that people would label them the same way.

Order of events, since it matters for what the results show. The `mm_*` chats were written first, to see what
happens when a message names several members. Three of their messages quote one member's work while asking another
to act on it, and rule 3 sent all three to the quoted member. A first version of the change to rule 3 was written
next. The `mq_*` chats were written and labelled after that, by sessions that saw neither the change nor any
result. The first version was run on all five chats, then reviewed, and its test for "another member is named" was
narrowed from a name anywhere in the text to a name that opens or closes it. So the final change was settled
after these cases had been read: the "after" run is not a blind test of it, and the write-up gives the first
version's numbers beside it.

After labelling, real names in the texts were replaced with invented ones: a client name in `mm_agency`, and three
platform names in `mm_zh` m08 and its reply m09. The saved runs were made on the final text.

Messages judged arguable. How this list was made was not recorded, and it is not derived from the label files, which
hold only each labeller's free-text `note`: 45 of these 46 messages have a note from at least one of the three
labellers (all but `mm_store` m28), and 13 have a note with "arguable" or "arguably". The messages: `mm_agency`
m07, m12, m16, m19, m26, m32, m36, m38, m42 · `mm_store` m06, m09, m23, m24, m28, m31, m33, m38, m41 · `mm_zh`
m10, m14, m20, m25, m28, m29, m31, m36, m41 · `mq_studio` m13, m15, m17, m19, m20, m21, m27, m35, m37, m39 ·
`mq_zh` m08, m23, m25, m26, m29, m33, m35, m38, m40.

## Results

In [`../results/names-and-quotes-2026-11-26.md`](../results/names-and-quotes-2026-11-26.md), with the saved runs in
[`../runs/names-and-quotes-2026-11-26/`](../runs/names-and-quotes-2026-11-26/).

## Run it

```
room-benchmark run --chats benchmark/names-and-quotes/chats \
  --labels benchmark/names-and-quotes/labels/gold.jsonl --judge siliconflow --runs 3
```
