# A person alone with the AI members, 26 November 2026

## What was wrong

On 500 single requests from one person in a room with a general assistant and eight specialists (CLINC150, see
[`side-checks-2026-11-26.md`](side-checks-2026-11-26.md)) the router missed 68 replies with the DeepSeek judge, and
2 more requests got no reply because the judge failed (errors); with Opus it missed 57, with no errors. The
judge's stated reasons: "likely directed at people", "only the people here know", "no teammate covers this". Its
prompt speaks of "a shared team chat", says "nobody" is common, and never says how many people are in the room. Its
picks below the 0.6 confidence threshold were turned into silence as well.

None of our own test chats had a room with one person, so no earlier result could show this.

## What changed

When the room's only person writes and nobody else wrote moments ago (`signals["solo_person"]`):

- the judge is told there is one person and nobody else to talk to; that a question, a request or a greeting is
  then meant for an AI member even if it names none, is about the person's own matters or fits no description (the
  default member takes those); and that "nobody" is for a message that wants no reply at all: an acknowledgement, a
  thank-you or sign-off, a note to self, thinking aloud, "don't reply". This line replaces the people-talking and
  new-team lines;
- if the judge still answers "a person", or is below the confidence threshold, the default member takes the
  message. A confident "nobody" stays silent, and so does every failure: a judge outage still makes nobody speak.

Rooms with two or more people behave exactly as before. Of 5,822 person messages in the practice chats, the
capability-library cases, both Ambient samples and When2Speak, no rule decision changes and the judge prompt changes
for 38, all in one-person rooms (35 messages in 34 When2Speak windows, and 3 turns of one Ambient development
scenario); for the practice chats, the capability-library cases and the Ambient held-out sample every rule decision
(rule, responders, mode) is the same and every judge prompt is byte-identical. Counted without a model, comparing
`eca212a` with `b21e7b7`: [`routing-changes.json`](../runs/solo-room-2026-11-26/routing-changes.json), made by
`routing_changes.py` in the same folder.

**A first version was thrown away.** It never stayed silent in a one-person room. Three reviewers and the new
test chats agreed it was wrong: about a third of what a person types to their own workspace wants no reply.

## Results

Code: `eca212a` before the change, `b21e7b7` after it. (Both sets of runs were made from earlier versions whose
router, judge and scoring code is identical to these two; over `src`, they differ only in the data
converters. These codes name versions from before the first public commit, so neither the runs nor the
comparison in `routing_changes.py` can be repeated from this repository: see
[Code versions](../runs/README.md#code-versions).) DeepSeek-V4.1-Flash three runs on the one-person chats and one on CLINC150; Claude Opus 5.5 one run
each. Judge settings (`src/participation_router/llm.py` and `judge.py`): DeepSeek on SiliconFlow with thinking off,
temperature 0, at most 200 output tokens, 3 s timeout; Opus with effort low, at most 4,000 tokens including
thinking, no sampling parameters, no fallback model, 60 s timeout. The Opus rows are a ceiling for reference; the
default judge is DeepSeek.

**One-person chats** ([`../solo-room/`](../solo-room/), 76 messages), against both sets of answers:

| | Whole-chat answers (`gold.jsonl`) | One-at-a-time answers (`gold-sequential.jsonl`) |
|---|---|---|
| DeepSeek judge, before | 77.6% | 77.2% |
| DeepSeek judge, after | 89.0% | 83.8% |
| Opus judge, before | 78.9% | 78.9% |
| Opus judge, after | 85.5% | 82.9% |

The saved runs were scored against `gold.jsonl` only. The one-at-a-time column is the same saved choices scored
again against `gold-sequential.jsonl`, errors kept as errors:
[`rescore.json`](../runs/solo-room-2026-11-26/rescore.json), made by `rescore.py` in the same folder.

| DeepSeek judge, per 228 decisions | Right | Missed replies | Unwanted replies | Wrong member | Error |
|---|---|---|---|---|---|
| Before, whole-chat answers | 177 | 38 | 0 | 12 | 1 |
| After, whole-chat answers | 203 | 5 | 8 | 12 | 0 |
| Before, one-at-a-time answers | 176 | 33 | 6 | 12 | 1 |
| After, one-at-a-time answers | 191 | 5 | 20 | 12 | 0 |

No pile-ons. The error is one judge failure (`solo_work` m39, second run; the saved run does not record whether it
was a timeout, a refusal or an unreadable reply); it is not counted as right.

After the change the gap between the two columns is four messages, the same in all three DeepSeek runs (12
decisions). The default member answers two of them: "can anyone book me a table ..." (`solo_work` m32) and "what's
my VAT number again" (`solo_work` m39). The other two are stop words while a member is working (`solo_work` m29,
`solo_new` m39), which rule 4 gives to that member before and after the change. The one-at-a-time answers say nobody
for all four. Before the change m32 and m39 were missed, which those answers count as right; that offsets the six
stop-word decisions except for the one error, so the gap was one decision. For Opus after the change the same four
count against the one-at-a-time answers, offset by two messages where the two sets accept different members
(`solo_new` m12, `solo_zh` m35). Whether these four should get a reply is what the two open questions in
[`../solo-room/README.md`](../solo-room/README.md) ask. The rule was written on the view that the first two should:
there is nobody else in the room to ask.

**CLINC150** (500 requests, one person, nine AI members):

| | Before | After |
|---|---|---|
| DeepSeek judge, all 500 | 74.6% | 83.0% |
| DeepSeek judge, missed replies | 68 | 13 |
| DeepSeek judge, errors (no reply either) | 2 | 1 |
| DeepSeek judge: eight task domains / about the assistant / out of scope | 292 / 50 / 31 | 292 / 62 / 61 |
| Opus judge, all 500 | 83.4% | 92.0% |
| Opus judge, missed replies | 57 | 10 |
| Opus judge, errors | 0 | 0 |
| Opus judge: eight task domains / about the assistant / out of scope | 314 / 53 / 50 | 315 / 68 / 77 |

An earlier estimate made by re-scoring saved decisions (86.4% and 94.0%) assumed every silence would go to the
default member. The measured figures are lower because a confident "nobody" now stays silent, and some
out-of-scope requests go to a specialist.

## What it costs

The extra line adds about 110 input tokens to a judge call in a one-person room (DeepSeek: 525 to 637 per call on
these chats). Nothing changes elsewhere.

## What is still wrong in these chats

- **A file with no text** (`solo_new` m08, `solo_work` m43): the judge is not shown attachment names, so an upload
  the member just asked for looks like an empty message.
- **A request for two members at once** (4 messages): `solo_new` m24 @-mentions both and is right in every saved
  run. The other three are right in no saved run: the judge can name one member only (`solo_work` m22, `solo_zh`
  m29), and rule 4 gives `solo_zh` m37 to the member that is working.
- **"so i just type @writer and then the thing?"** (`solo_new` m20): the @ in an example is read as a call.
- **Notes and thinking aloud** (`solo_work` m34, `solo_zh` m25 and m39): the judge now replies to some of these.
  This is the price of the change: 8 unwanted replies in 228 decisions where there were none.
- **Stop words while a member is working** go to that member by rule 4, before and after.

## Limits

- Three chats written and labelled by Claude models, the family of the Opus judge. No person has labelled a
  one-person room or checked these labels.
- The CLINC150 mapping to nine members is ours; its out-of-scope and small-talk rows are arguable
  (see the side-checks write-up).
- The rule reads `room.people`. A host must pass the people who are members of the room, not the people who
  happened to speak recently: When2Speak's one-turn windows look like one-person rooms for that reason, and the
  rule would make the judge more willing to answer them.
