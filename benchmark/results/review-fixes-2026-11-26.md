# Fixes after two outside code reviews, 26 November 2026

Two reviews of the router's code were checked claim by claim: each claim was reproduced with code, a fix was
written and tested, and a second reader then tried to break that fix. This write-up covers the
fixes that need no decision about the host interface. Three larger ones (stable member ids from end to end, what
"continue the task" means for a message to a member with work in progress, and letting the judge name a second
member) are not in here.

## What changed

1. **Mention parsing.** An `@` inside a fenced code block or a link is not a call (a fenced block holding
   inline code used to expose it; `…/search?q=@analyst` used to wake the member). An `@` written straight after
   Chinese text is one (`请@assistant 看一下` was not), and so is the full-width `＠`. `@here`, `@channel`,
   `@全体成员` and `@全员` address everyone. An inch mark no longer opens a quote that swallows a later `@`.
2. **People by first name.** `@Maya` reaches "Maya Chen". It used to match no person, so the message went on to
   the judge with no sign that a person was being called.
3. **Follow-ups.** Rule 6 fires only when the person the AI just answered writes again. Before, whoever wrote
   first after an AI reply was treated as following it up, and the judge was shown only that member's and the new
   sender's lines. Someone else writing now goes to rule 7 or 8, where the judge sees the recent lines unfiltered.
4. **Only members that are in the room.** A quote of, a follow-up to, or open work by a member that has left or
   was renamed no longer names it as the responder.
5. **The judge sees what a labeller sees.** The message a person quotes (author and one capped line) and the
   names of attached files are in the prompt. A message with neither gets the prompt it got before.
6. **The semicolon is not a question mark.** The Greek question mark in the source had been normalised to `;`,
   so "got it; pushing now" counted as a question.
7. **A history that already holds the new message** no longer makes the message its own predecessor.

## What it changes on the chats we have

Counted by running the code before (b21e7b7) and after (d0d2733) over every person message, with no model (these
codes name versions from before the first public commit, so the count cannot be repeated from this repository: see
[Code versions](../runs/README.md#code-versions)): the
decision where a rule settles the message, the exact judge prompt where it does not. The counts and the ids of the
changed messages are in [`routing-changes.json`](../runs/review-fixes-2026-11-26/routing-changes.json), made by
`routing_changes.py` next to it; that file covers every row below except the scored chats, whose row is from
an earlier count and has no saved file.

| Test set | Messages | Outcome settled by a rule changed | Judge prompt changed |
|---|---|---|---|
| Practice chats | 38 | 0 | 0 |
| Capability-library cases | 126 | 0 | 32 (16 follow-ups from another sender, 16 with attachments) |
| One-person chats | 76 | 0 | 6 (attachments) |
| Scored chats (counted, not scored) | 273 | 1 | 26 |
| Ambient development / held-out | 1,322 / 1,381 | 0 / 0 | 0 / 1 |
| CLINC150 | 500 | 0 | 0 |
| When2Speak (all turns) | 2,955 | 0 | 210 (follow-ups from another sender) |

## Measured

"After" runs are in [`../runs/review-fixes-2026-11-26/`](../runs/review-fixes-2026-11-26/) (`cap-deepseek.json`,
`cap-opus.json`, `solo-deepseek.json`, `solo-opus.json`, `practice-deepseek.json`, `w2s-deepseek.json`), made on
d0d2733; they were committed in 9a4c04e, which changes no code. "Before" runs are earlier saved runs:
capability-library cases from `../runs/capability-library-2026-11-25/ours-deepseek.json` and `ours-opus.json`,
practice chats from `../runs/ambient-rules-5-7-2026-11-23/practice-after.json`, one-person chats from
`../runs/solo-room-2026-11-26/solo-after-deepseek.json` and `solo-after-opus.json`, When2Speak from
`../runs/side-checks-2026-11-26/when2speak-deepseek.json`. The one-person runs were made on b21e7b7, the
one-person-room change. The other three were made before that change, with the router and judge code of 9d65b98
(which 8a0ef85 and 21ed7ea carry unchanged). On the capability-library and practice chats the one-person-room
change alters no rule decision and no judge prompt (`routing-changes.json`), so those pairs differ only by these
fixes and by the judge answering differently from run to run; on When2Speak it does alter prompts (see below).
DeepSeek-V4.1-Flash three runs (When2Speak one), Claude Opus 5.5 one run.

| | Before | After |
|---|---|---|
| Capability-library cases, DeepSeek judge | 89.7% (339 / 378) | 89.9% (340 / 378; 3 errors) |
| ... the 32 messages whose prompt changed | 91 / 96 | 92 / 96 (1 error) |
| Capability-library cases, Opus judge | 96.0% (121 / 126) | 94.4% (119 / 126) |
| ... the 32 messages whose prompt changed | 32 / 32 | 32 / 32 |
| One-person chats, DeepSeek judge | 89.0% (203 / 228) | 90.4% (206 / 228) |
| ... the 6 messages whose prompt changed | 13 / 18 | 18 / 18 |
| One-person chats, Opus judge | 85.5% (65 / 76) | 89.5% (68 / 76) |
| Practice chats, DeepSeek judge | 87 / 87 | 86 / 87 (no prompt changed; one call failed) |

The 32 and the 6 messages are the ones `routing-changes.json` lists as changed. The before runs in this table hold
no errors; the after runs hold four, each a failed judge call, counted as an error and not as right: `cap_mixed`
m36 and m37 (first run) and `cap_zh` m01 (third run) on the capability-library cases, `chat_b` B5 (second run) on
the practice chats. The run files record that the call failed, not why.

How to read it:

- **Attachments are the visible gain.** A file sent with no text, after a member asked for it, was an empty
  message to the judge and went unanswered in most runs; it is now answered in every run (`solo_new` m08,
  `solo_work` m43, `cap_sales` m23). The cost is one bare photo that a labeller would leave alone and the Opus
  judge now replies to (`solo_new` m29).
- **The follow-up change moves nothing on these chats.** Sixteen capability-library prompts changed and the
  decisions did not, apart from one failed call (`cap_mixed` m36, first DeepSeek run).
- **The Opus drop on the capability-library cases is not from this change.** Both messages that went from right to
  not right (`cap_agents` m28 to the wrong member, `cap_humans` m34 to an unwanted reply) have byte-identical prompts before and after (neither changes from
  9d65b98 to b21e7b7 to d0d2733 in `routing-changes.json`); the judge answered differently on a second asking.
  Against the sequential answers the count is 121 both times.
- **The Opus gain on the one-person chats is mostly not from this change either.** Of the net +3 (65 to 68), the
  six messages whose prompt changed give +1 (`solo_new` m08 and `solo_work` m43 now right, `solo_new` m29 now an
  unwanted reply). The other +2 are `solo_new` m12 and `solo_zh` m35, whose prompts did not change: with one run
  each, that is the judge answering differently when asked again. With DeepSeek the six go from 13 to 18 of 18 and
  the other 70 messages from 190 to 188 of 210.
- One capability-library message got worse with the DeepSeek judge (`cap_agents` m33): it opens by naming the
  general assistant and asks it to check another member's numbers, with a CSV attached. It now goes to the data
  member in all three runs (two of three before); the file name pulls it there. A member addressed by name at
  the start of a message, without an @, is still left to the judge.

**When2Speak** (500 decision points, DeepSeek judge, one run) was run again because 210 of its prompts change
(45 of them on the 500 decision points):

| Rows | Right before | Right after |
|---|---|---|
| Follow-up from another sender (45) | 38 | 38 |
| One-person windows (34) | 24 | 3 |
| The rest (421) | 356 | 359 |

Overall, right goes from 418 to 400, unwanted replies from 37 to 58 and errors from 6 to 3; missed replies stay at
39. The before run was made before the one-person-room change too (router and judge code of 9d65b98), so this pair
spans both changes, and no saved run has the one-person-room change alone. What the prompt comparison in
`routing-changes.json` adds: of the 500 rows, these fixes change the prompts of the 45 follow-up rows only, and
those stay at 38 right (before: 6 unwanted replies and 1 error; after: 5 unwanted replies and 2 missed); the
one-person-room change is the only change to the prompts of the 34 one-person windows; the other 421 rows get the
same prompt in both runs, so their move from 356 to 359 is the judge answering differently in a single run. The drop
on the one-person windows lines up with the one-person-room change, and it is the artefact that change's write-up
warns about: those rows are the opening line of a conversation among several people, cut to one turn, so the room
looks as if one person were alone in it, and the judge, told so, answers. A host must pass the room's members, not
the people who happened to speak in the window.

## Limits

- The Opus figures and the When2Speak figures are single runs. The capability-library Opus drop above shows a
  single run moving by two messages with no prompt changed.
- The Opus rows are a ceiling for reference, not the default judge.
- The capability-library cases and the one-person chats, their labels and the Opus judge all come from one model
  family. Those labels were written by models and were not checked by a person.
- The practice chats were written by the people who wrote the rules.
- A failed judge call is counted as an error, its own outcome, and never as right.

## Not in this change

- Refusing a message written by an AI member, case-insensitive handles, and mixed time-zone timestamps.
- A rule that settles "quotes another person, asks nothing" as silence: in the three test sets no message the
  judge is asked about carries a quote, and "quote a task, say 'do this one'" is a request.
- Stripping links and code before looking for a question mark in rule 5: it only saves a model call, and a first
  version turned real questions ("is it https://…/pull/12?") into rule-settled silence.
