# Two side checks on public data, 26 November 2026

We looked for a public benchmark that tests our decision: several people and several named AI members in a work
chat, should any AI reply, and which. Of 71 candidates found and 17 checked at their source, none does (both
counts come from a search whose notes were not saved; no file backs them). Two were cheap enough to run as side
checks, one for each half of the decision. Neither is a headline number.

Code `139b31c`: its `src/` and `adapters/` are those of `21ed7ea` plus the two converters, which were first
committed in `139b31c`. The runs were made from earlier working versions with the same code; the only
difference is line wrapping in the CLINC150 converter. (These codes name versions from before the first public
commit: see [Code versions](../runs/README.md#code-versions).) One run each. The open-source routers ran later the same day
at the versions `adapters/` pins: semantic-router 1.1.2; agent-framework-core 1.26.0 with
agent-framework-orchestrations 1.4.2 and agent-framework-openai 1.18.2; @elizaos/core 1.7.2 with
@elizaos/plugin-bootstrap 1.7.2. The Opus rows are a ceiling for reference, not the default judge. Files:
[`../runs/side-checks-2026-11-26/`](../runs/side-checks-2026-11-26/); in that folder,
[`recount.md`](../runs/side-checks-2026-11-26/recount.md) recounts the outcome counts quoted below from the saved
runs.

## Which member: CLINC150

500 single requests from one person in a room with a general assistant and eight specialists
([`../external/clinc150/`](../external/clinc150/)). No rule settles any of them, so this tests the judge alone.

| | Eight task domains (320) | small talk + about the assistant (80) | Out of scope (100) | All (500) |
|---|---|---|---|---|
| Router + DeepSeek-V4.1-Flash judge | 91.3% (292) | 62.5% (50) | 31% | 74.6% |
| Router + Claude Opus 5.5 judge | 98.1% (314) | 66.3% (53) | 50% | 83.4% |
| Microsoft Agent Framework group chat, as shipped | 85.6% (274) | 73.8% (59) | 38% | 74.2% |
| Microsoft Agent Framework group chat + nobody seat | 82.5% (264) | 60.0% (48) | 34% | 69.2% |
| Aurelio Semantic Router, as shipped | 70.3% (225) | 66.3% (53) | 21% | 59.8% |
| Aurelio Semantic Router + nobody seat | 69.7% (223) | 61.3% (49) | 18% | 58.0% |
| elizaOS shouldRespond | 11.9% (38) | 8.8% (7) | 18% | 12.6% |
| Rules only | 0% | 0% | 0% | 0% |
| Always the default member | 0% | 100% | 100% | 36.0% |

- **Read the first column.** The intent labels are crowd workers' and the domain-to-member mapping is close to
  unambiguous there. A reviewer reading the 320 found about 29 where a second member is a fair answer (a travel
  notice to the bank, a time zone, an exchange rate), so the ceiling is below 100%. That count is an estimate from
  one reading; the list was not saved, so no file backs it.
- **The other two columns measure our mapping more than the router.** Each judge left 25 of the 80 small-talk and
  "about the assistant" requests with no reply (20 by both, 30 by at least one); most are lines such as "later",
  "stop" and "that's right" that answer an assistant turn the chat does not contain. "Out of scope" means outside
  CLINC's 150 intents, not outside the eight topics: about a fifth would be better served by a specialist, and
  both judges sent some there. "About a fifth" is an estimate from reading them, not saved; no file backs it.
- **One thing to look at:** on out-of-scope requests the DeepSeek judge left 34 of 100 with no reply, although a
  general assistant is in the room and one person is asking it. Opus did the same on 28. With one person and no
  one else to talk to, silence is rarely right.
- DeepSeek on the task domains: 17 wrong member, 9 no reply, 2 errors. Opus: 2 wrong member, 4 no reply.
- **Against the open-source routers** (all on DeepSeek-V4.1-Flash except Aurelio, which uses embeddings): on the
  task domains ours is 6 points above Microsoft Agent Framework and 21 above Aurelio. Over all 500 it is level
  with Microsoft as shipped (74.6% and 74.2%), which does better on the two columns our mapping makes arguable.
  Microsoft and ours both make one model call per request; this is a like-for-like comparison of two prompts.
  Microsoft errored on 17 requests as shipped and 21 with the nobody seat; errors never count as right.
- **elizaOS is not built for this.** Each of the nine members decides for itself whether to answer, with nine
  model calls per request, and on 273 of the 320 task requests more than one answered: 268 are scored as a
  pile-on (the right member and others), an outcome of its own, and 5 as wrong. Neither counts as right.
- Aurelio makes two embedding calls per request here because each request is its own chat, so the routes are
  embedded again every time; in a real room it would be one.

## Whether to reply: When2Speak

500 decision points, several people and one AI ([`../external/when2speak/`](../external/when2speak/)).
74 are labelled "speak" (14.8%).

| | Right | Macro F1 | Replied when it should not (FIR) | Stayed silent when it should speak (MIR) |
|---|---|---|---|---|
| Router + DeepSeek-V4.1-Flash judge | 83.6% (6 errors) | 0.682 | 10.1% | 52.7% |
| Router + Claude Opus 5.5 judge | 81.6% | 0.671 | 13.1% | 48.6% |
| elizaOS shouldRespond (DeepSeek-V4.1-Flash) | 72.4% | 0.581 | 23.2% | 52.7% |
| Rules only (never replies here) | 85.2% | 0.460 | 0% | 100% |

The dataset's paper ("When2Speak: A Dataset for Temporal Participation and Turn-Taking in Multi-Party Conversations
for Large Language Models", NeurIPS 2026 Evaluations and Datasets Track, as the dataset card names it) reports
zero-shot macro F1 of 0.567 for GPT-4o and 0.33 to 0.47 for three open models, and 0.747 for its best fine-tuned
model, on the full test set. These figures are as we read them in the paper; the card neither repeats them nor links
the paper, and they were not checked again for this write-up. Ours is a 500-row sample, so compare loosely.

- **Never replying scores highest on accuracy**, as on Ambient: 85% of the labels are "silent".
- **The labels are not a person's judgement.** A model wrote each conversation and the label is whether the
  scripted agent spoke next. Of the 32 sampled messages that name the agent, 16 are "speak" and 16 "silent" with
  near-identical wording on both sides. 57 of the 74 "speak" labels are on messages where nobody invited the agent:
  the dataset rewards stepping in unasked, which our router is built not to do.
- **Two artefacts of the conversion** push the router toward replying: the 8-turn window often starts
  mid-conversation, so 292 rows look like a room where no AI has spoken yet; and the one-minute spacing between
  turns is ours, so 47 rows look like a follow-up to the agent within two minutes.
- elizaOS misses as many "speak" labels as our DeepSeek judge and replies unasked on 99 "silent" rows to its 37
  (43 counting its 6 errors).
  Microsoft Agent Framework and Aurelio were not run here: with one AI member they have nothing to choose between.
- 6 DeepSeek calls errored, all on rows labelled "silent". Errors never count as right: in every column an error
  counts as the wrong answer for its row, here a reply, so FIR is 43 of 426 (37 replies and 6 errors) and macro F1
  is lower than if the errors were dropped. The Opus, elizaOS and rules-only rows have no errors.

## Cost of the judge

Token counts are the providers' own, summed over each run of 500 decisions.

| | Input tokens | Output tokens | Cost for 500 decisions | Per 1,000 decisions |
|---|---|---|---|---|
| Opus 5.5, CLINC150 | 524,596 | 32,512 | $2.75 | $5.50 |
| Opus 5.5, When2Speak | 405,463 | 33,817 | $2.30 | $4.60 |
| DeepSeek-V4.1-Flash, CLINC150 | 348,189 | 18,844 | about $0.06 | about $0.13 |
| DeepSeek-V4.1-Flash, When2Speak | 277,782 | 21,571 | about $0.05 | about $0.11 |

Opus 5.5 at $4 and $20 per million input and output tokens (Anthropic list price; its thinking tokens are billed
as output). DeepSeek at about $0.15 and $0.60, the SiliconFlow rate third-party trackers list; we did not read it
off SiliconFlow's own price page. Opus costs roughly 40 times as much per decision. No prompt caching was used.

Decision time, median / 95th percentile: Opus 1.0 s / 2.1 s; DeepSeek 1.6 s / 2.2 s, through the loopback
forwarder described in [`../capability-library/README.md`](../capability-library/README.md), so an upper bound.

## What this adds

- On clean "which specialist" requests the cheap judge picks the right member about 9 times in 10 and Opus nearly
  always. That is the half no earlier test covered with outside labels.
- On "whether to reply" this repeats the Ambient picture and adds little: the judge replies rarely, and a dataset
  that wants unasked interventions marks that down.
- Neither dataset has several people and several AI members in one chat. That gap is still only covered by our own
  cases and the human labels on the scored chats, once they exist. Our own cases are weaker evidence than they
  look: the practice chats were written by us, and on the capability-library cases the chats, every label and the
  Opus judge all come from one model family, with no label checked by a person.

## Follow-up: why a lone person got no reply

On CLINC150 the router left 68 of 500 requests unanswered with the DeepSeek judge (2 more got no reply because the
judge failed) and 57 with Opus, although the room holds one person and a general assistant. We re-ran the 85
requests either judge had left unanswered and read the judge's stated reason (the re-run differs a little from the
saved run; the judge is not deterministic). The 85 can be recounted from the saved runs; the re-run cannot. Its
decisions, reasons and confidence values were not saved, and the saved runs record none of them, so the table and
the three points under it rest on no saved file and could only be redone by calling the model again.

| What the judge said | DeepSeek | Opus |
|---|---|---|
| "nobody": no listed member covers this, or it is chatter between people | 40 | 15 |
| "nobody" by our rule: it picked a member but below the 0.6 confidence threshold | 10 | 28 |
| "a person": only the people here would know | 8 | 4 |
| timed out | 1 | 0 |

- **The judge is never told how many people are in the room.** Its prompt speaks of "a shared team chat" and says
  "nobody" is common and valid. So for one person alone with the AI members it still reasons "likely directed at
  people" or "only the people here know", when there is nobody else to ask.
- **It reads the specialists' descriptions as the limit of what the room can do** and overlooks the general
  assistant ("no teammate covers local concert listings").
- **The confidence threshold drops correct picks.** Many "unsure" reasons name the right member ("falls to the
  general assistant", "falls under HR's meetings scope"). Opus reports low confidence far more often than DeepSeek.

A fix we estimated from the saved runs, without changing the router: in a room with exactly one person, when the
judge returns nobody, a person or unsure, hand the message to the default member. Recounted in
[`recount.md`](../runs/side-checks-2026-11-26/recount.md).

| | Eight task domains | small talk + about the assistant | Out of scope | All |
|---|---|---|---|---|
| DeepSeek judge, as run | 292 / 320 | 50 / 80 | 31 / 100 | 74.6% |
| DeepSeek judge, with the fallback | 292 / 320 | 75 / 80 | 65 / 100 | 86.4% |
| Opus judge, as run | 314 / 320 | 53 / 80 | 50 / 100 | 83.4% |
| Opus judge, with the fallback | 314 / 320 | 78 / 80 | 78 / 100 | 94.0% |

Also dropping the threshold in such rooms gains 3 task requests for each judge and loses a few out-of-scope ones
to specialists, so it is not clearly better. That count used the confidence values of the unsaved re-run above;
no file backs it. The fallback barely touches our other test sets: no room in
the practice chats or the capability-library cases has exactly one person, and one of the 100 Ambient development
scenarios does. That is also the gap: nothing we wrote tests a person alone with the AI members, which is how a new
workspace starts. When2Speak has 34 one-person rows, but they are windows cut from larger conversations.

Not done: the rule itself is not written, and the estimate re-scores saved decisions rather than re-running. (The
rule was written later the same day in `b21e7b7`; see [`solo-room-rule.md`](solo-room-rule.md).)

## The Ambient held-out sample is no longer held out

On 26 November the 29 wrong replies and 6 missed replies of the 23 November held-out run were read one by one, to
see what kind of message the judge gets wrong there. Most of the wrong replies are questions put to the whole room
that an AI member can answer ("does anyone know how tall the eiffel tower is"), asked before the turn the dataset
marks as the one to answer; the same kind of message is labelled RESPOND in some scenarios and SILENT in others,
depending on where it falls in the script. Having been read, that sample is development data from now on. A later
check on Ambient needs a fresh sample drawn from the 1,012 scenarios neither sample contains.
