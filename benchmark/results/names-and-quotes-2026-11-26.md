# A quote handed to someone else, and messages that name several members, 26 November 2026

The cases are in [`../names-and-quotes/`](../names-and-quotes/): 117 messages in five new chats. 51 of them name
two or more AI members (49 in the `mm_*` chats, four of those with an `@` on one of the members) and 36 quote an
earlier message. How they were written and labelled, and in which order relative to the change below, is in that
folder's README. Every author and labeller is one model, so read the percentages as "how the router does on cases
that model finds clear".

## What changed

**Rule 3** sends a message that quotes an AI member's message to that member. It now gives way when the text hands
the quoted message to someone else:

- it speaks to another AI member by name: the name or handle opens the message ("Writer, can you tighten what
  Analyst wrote here?", "文案 把这段改短一点"), closes it after a comma ("what would this cost, Analyst"), or
  carries an `@`;
- or it addresses a person by name ("Jonas, did you see this?", "is this what you meant, Maren?").

The quote then settles nothing and the later rules run as they would without it. If the message reaches the
judge, the judge is shown the quoted message (as it has been since the review fixes).

Rule 3 answers as before for a bare quote; for a quote whose text speaks to the quoted member itself, whoever else
is named ("Analyst, break this down; Writer can polish it after"); and for a quote in which another member's or a
person's name merely appears ("Writer needs the split for the budget text", "can you copy this into the deck" in
a room with a member whose handle is `copy`, "这个数据能放进文案里吗"). Where one member's name contains another's
("Analyst" and "Data Analyst"), the longer name is taken as the one written.

On the practice chats, the capability-library cases and the one-person chats no rule outcome changes (240 person
messages, four of them quoting; the rules of `9a4c04e` and `e8b6336` run without a model, counts in
[`rule-outcomes-other-sets.json`](../runs/names-and-quotes-2026-11-26/rule-outcomes-other-sets.json)). The public
side-check sets contain no quotes.

## Measured

DeepSeek-V4.1-Flash judge, three runs each, saved in
[`../runs/names-and-quotes-2026-11-26/`](../runs/names-and-quotes-2026-11-26/). "Before" is the code at `9a4c04e`,
"after" the code at `e8b6336`, the rule 3 change (`46d96b6`, which adds these cases and runs, changes no code).
These codes name versions from before the first public commit: see
[Code versions](../runs/README.md#code-versions).
In the before and after runs, every decision fits that commit's rules run again without a model: the rule-settled
ones pick the same members, and the decisions whose recorded time shows a model call are exactly those the rules
send to the judge
([`counts-from-saved-runs.json`](../runs/names-and-quotes-2026-11-26/counts-from-saved-runs.json)).

| | Before | After |
|---|---|---|
| All 117 messages | 60.1% (211 / 351) | 70.1% (246 / 351) |
| The 36 that quote | 41.7% (45 / 108) | 75.0% (81 / 108) |
| The 81 that do not quote (same prompts in both; the difference is run-to-run) | 68.3% (166 / 243) | 67.9% (165 / 243) |
| Model calls per 100 messages | 66 | 78 |

By category (right decisions out of three runs per message):

| Category | n | Before | After |
|---|---|---|---|
| Q2: quotes member X, asks member Y by name | 8 | 0 / 24 | 18 / 24 |
| D: asks one member to check or continue another's work (3 of the 7 quote it) | 7 | 12 / 21 | 21 / 21 |
| Q4: quotes a member, addresses a person by name | 4 | 0 / 12 | 9 / 12 |
| Q1: quotes a member and asks about it, no name | 6 | 18 / 18 | 18 / 18 |
| Q3: quotes X, mentions Y in passing, still for X | 4 | 12 / 12 | 12 / 12 |
| Q5: quotes a person, asks a member by name | 4 | 12 / 12 | 12 / 12 |
| Q6: quotes a member only to approve or close | 4 | 0 / 12 | 0 / 12 |
| Q7: quotes a member, gives two others a task each | 2 | 0 / 6 | 0 / 6 |
| A: each of two or three named members gets a task | 15 | 0 / 45 | 0 / 45 |
| G: three named, two get a task | 3 | 0 / 9 | 0 / 9 |
| B: "X or Y, whoever is free" | 6 | 18 / 18 | 16 / 18 |
| C: X first, Y afterwards | 7 | 18 / 21 | 19 / 21 |
| E: members only talked about | 9 | 25 / 27 | 24 / 27 |
| F: a member's name as an ordinary word | 5 | 14 / 15 | 12 / 15 |
| other | 33 | 82 / 99 | 85 / 99 |

How to read it:

- **Handing a quote to another member was always wrong before** (Q2 and the three quoting D messages: 0 of 33),
  because the rule answered before the judge could read the name. Fourteen quoting messages are handed on now, and
  wherever the hand-over is to one member the judge picks that member every time (27 of 27).
- **Two hand-overs are still missed** (6 of the 33): "can Writer turn these three into one paragraph…" and
  "这个结论文案你写成一段放进报价说明里". The name stands in the middle of the sentence, and a name there is not
  told apart from one that is only talked about.
- **A quote put to a person** is right in 9 of 12. The one that fails is `mq_zh` m32, "周岚你看这几个案例行不行":
  the name opens the message with no comma after it, and the test for "addresses a person" needs the comma.
- **What rule 3 had right stays right, and stays with the rule** (Q1 and Q3: 30 of 30 both times, no model call).
- The categories that do not quote move by up to three decisions between runs with identical prompts.

What the change costs: a handed-on quote now depends on the judge. If the judge is unsure or the call fails,
nobody replies, where rule 3 used to answer (with the wrong member, in these cases).

## What this set shows that is not fixed

1. **Two or more members each get a task: 0 of 60** (A, G and Q7). The judge answers with one choice, so "Writer,
   redo the headline, and Analyst, re-check the price table" gets one of them at best. After the change it gets
   nobody in 10 of the 54 decisions on A and G (4, 3 and 3 in the three runs); the before run, which sends the
   judge the same prompts for the 15 of these messages that reach it, has 17 (6, 5 and 6) and one error, so the
   spread is between runs, not code versions
   ([`counts-from-saved-runs.json`](../runs/names-and-quotes-2026-11-26/counts-from-saved-runs.json)). Asked for one choice when several members are addressed, the judge answers under the
   confidence threshold (0.55 where 0.6 is needed) or answers "a person" (verdicts read on five of these
   messages, in a separate asking of the judge whose answers were not saved, so no file backs the 0.55). Three of the 15 A messages carry
   an `@` on one member only ("@Writer draft the blurb now and analyst pull last year's numbers"); rule 1
   settles those with the @-mentioned member alone. Whether and how a decision can name several members from
   the judge is an open design question, not addressed here.
2. **A quote that only approves or closes** ("perfect, thanks", "好 补上 谢了 这块就这样") still goes to the quoted
   member under rule 3: 0 of 12, each an unwanted reply.
3. **Unwanted replies to announcements and remarks** are most of the errors in "other" (11 of 14 after the
   change), for instance a morning status line answered by a member whose area it mentions.

## Two alternatives that were measured and not taken

Both score higher on the 36 quoting messages. Neither was committed: both runs were made on code that is in no
commit, so their numbers cannot be tied to a code version (each differs from both `9a4c04e` and `e8b6336` in
which messages its rules settle).

| On the 36 quoting messages | After (`e8b6336`) | A name anywhere hands the quote on | Every quote goes to the judge |
|---|---|---|---|
| Right | 75.0% (81 / 108) | 80.6% (87 / 108) | 86.1% (93 / 108) |
| Q2: handed to another member | 18 / 24 | 24 / 24 | 24 / 24 |
| Q3: another member mentioned in passing | 12 / 12, by the rule | 12 / 12, by the judge | 12 / 12 |
| Q1: asks the quoted member, no name | 18 / 18 | 18 / 18 | 12 / 18 |
| A plain reply to a member's question (`mm_store` m33) | 3 / 3 | 3 / 3 | 0 / 3 |
| Q4: put to a person | 9 / 12 | 9 / 12 | 12 / 12 |
| Q6: approve or close | 0 / 12 | 0 / 12 | 12 / 12 |
| Model calls per 100 quoting messages | 50 | 67 | 97 |

Saved runs: [`names-anywhere-deepseek.md`](../runs/names-and-quotes-2026-11-26/names-anywhere-deepseek.md) (all 117
messages) and [`quotes-never-settle-deepseek.md`](../runs/names-and-quotes-2026-11-26/quotes-never-settle-deepseek.md)
(the 36: it was given only the lines of `gold.jsonl` for the person messages that have a `quote_of`), three runs
each. Of the model calls per 100 quoting messages, 97 is read from a saved table. 50 and 67 are counted in the
run files as the decisions on the quoting messages whose recorded time shows a model call (54 and 72 of 108):
such a decision took 0.89 s or more and every other under 4 ms, and counted over all messages this gives each
run's `model_calls` as saved in its .json
([`counts-from-saved-runs.json`](../runs/names-and-quotes-2026-11-26/counts-from-saved-runs.json)).

- **A name anywhere** was the first version of this change: any appearance of another member's name or handle in
  the text handed the quote on. It catches the two mid-sentence hand-overs. A review then showed what it gives
  away, on cases this set does not contain: a handle or name that is an ordinary word ("can you copy this into
  the deck", "is this the same number the assistant gave yesterday", "这个数据能放进文案里吗"), the quoted member
  addressed while another is named in passing, and one member's name inside another's. Each of those was rule 3's
  and became the judge's, with a model call and the chance of a wrong pick or no reply. Members named after
  everyday nouns are common in the Chinese rooms, so the narrower test was kept.
- **Every quote to the judge** removes the unwanted "you're welcome" replies and the missed person, and loses nine
  decisions where a person asked the quoted member something and now gets the wrong member or nobody
  (`mq_studio` m37, `mq_zh` m14, `mm_store` m33). An unanswered question costs more than an unneeded
  acknowledgement, so the rule stays, and gives way only on evidence in the text.

Choosing between these by their score on this set would be fitting to it: the cases have been read, and the
ordinary-word cases that separate the first two are not in it. A line in the judge's prompt saying what a quote
usually means might get the best of all three; it was not tried, for the same reason.
