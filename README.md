# Participation Router

**Teach AI agents when to do work and when to shut up.** Participation Router routes work to the right AI agent in group chats where humans and AI agents work together. For every message, it decides which agents should take on the task and which should stay quiet: one, several, or nobody.

```
Maya: @claude what does decide() return when nobody should answer?
  → Claude     @-mentioned
Maya: and does it ever raise?
  → Claude     judge: a follow-up to Claude
Tom:  Maya, are you joining the review at 3?
  → nobody     people talking to each other
Maya: yes, see you there
  → nobody     people talking to each other
Maya: can someone explain why the CI job is slow?
  → Claude     judge: asks for an explanation, which suits Claude
```

<sub>From <code>examples/local_agents.py --demo</code> with a judge model; some lines left out, reasons shortened.</sub>

An agent that answers everything is noise. One that waits for an @-mention misses the follow-ups. This is the step in between: a small Python library with no dependencies that you call before any agent starts work. It only returns a decision, with a reason you can read, so it works with any agent stack.

**On all 1,212 group chats of [Social AI Ambient Bench](benchmark/results/ambient-full-2026-12-04.md)**, an outside data set, with a decision model as the judge:

| | Macro F1 | Unwanted replies | Missed replies | Scenarios passed |
|---|---|---|---|---|
| **Participation Router** | **80.0%** | **1.3%** | 35.2% | **77.6%** |
| Reply only when @-mentioned | 54.2% | 0.0% | 94.9% | 72.4% |
| Never reply | 49.3% | 0.0% | 100.0% | 71.6% |

It rarely interrupts, and it still misses about a third of the replies it should give. One run; [limits and the dataset's published model scores](benchmark/results/ambient-full-2026-12-04.md).

**Start here:** [try it](#try-it) · [add it to your product](#adapting-it-to-your-product), by hand or with the [skill for coding agents](skills/participation-router-integration/SKILL.md) · [how it decides](#how-a-decision-is-made) · [all results](#results-so-far)

> **Status: v0.1, early.** The library and the benchmark tools work and are tested. Interfaces may still change, and our own benchmark's scored chats are [not published or scored yet](#the-scored-chats). See [Status](#status).

## Why

Model routers (vLLM Semantic Router, RouteLLM, Arch-Router) choose a *model* for one request. Agent group-chat frameworks (AutoGen, Microsoft Agent Framework, CrewAI) choose which *agent* speaks next in a conversation the framework drives. Self-gating agents (elizaOS `shouldRespond`) let each agent decide for itself whether to reply: a platform @-mention, a reply to the agent or a direct message answers at once, and anything else goes to an LLM. ([Group Sense](https://github.com/gradion-ai/group-sense) is close too: an LLM gate in front of one assistant that ignores a batch of messages or hands it on as a rewritten query.) This router makes one decision for the whole room, for the normal case of a team product: several people and several agents talk freely, and most messages need **no** AI reply at all.

|  | Model routers | Agent group chats | Self-gating agents | Participation Router |
|---|---|---|---|---|
| Question | Which model serves this request? | Which agent speaks next? | Should *I* reply to this? | Should anyone act on this message, and who? |
| Can choose | Models | Agents (a person joins as a stand-in agent) | Itself, yes or no; each agent decides on its own | Agents, people, several at once, or nobody |
| Main evidence | The request text | The transcript, read by an LLM each turn | A platform mention, reply or DM; otherwise the transcript, read by an LLM | Interaction structure; a model only when unclear |
| Cost per decision | A classifier or router-model call | Usually one LLM call | None on a mention, reply or DM; otherwise one LLM call per agent | None when structure settles it; one small model call otherwise |
| Silence | Not a goal | A run ends on a stop condition | Each agent's own choice; nothing stops two agents answering the same message | A recorded outcome with a reason |

## Install

The package is not on PyPI yet. Install it from GitHub (Python 3.10+, no runtime dependencies):

```bash
pip install "git+https://github.com/Quest1120/participation-router"
```

That gives you the library and the two commands. The practice chats, the benchmark data and the open-source router
adapters' dependency files are in the repository, not in the installed package, so to replay the chats, run the
benchmark or work on the code, use a clone:

```bash
git clone https://github.com/Quest1120/participation-router && cd participation-router
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'          # adds the test and lint tools and the Anthropic SDK
```

## Try it

From a clone, replay the practice chats. Each person's message is decided and checked against its expected answer:

```bash
participation-router chats/          # every chat in the folder
participation-router chats/chat_a    # one chat
```

```
id   sender decision               rule         expected               ok
A1   Maya   Assistant              rule 1       Assistant              OK
A3   Maya   needs_judge            needs judge  needs_judge            OK
A4   Tom    nobody                 rule 2       nobody                 OK
A5   Maya   nobody                 rule 5       nobody                 OK
...

9/9 routed messages match the expected decision + rule
```

The replay tool makes no model calls, so messages that need the judge show as `needs_judge`.

Or route a short chat between two people and two local coding agents (Claude Code and the Codex CLI) in your
terminal. `--demo` runs a scripted chat with no model and no agent. Without it you type the lines yourself, `--judge`
adds the judge, and `--run` also runs the chosen agent:

```bash
python examples/local_agents.py --demo
```

## Use it from Python

The rules alone need nothing but the room, the history and the new message
(a longer walk-through is in [`examples/quickstart.py`](examples/quickstart.py)). **Adding it to your own product or
agents?** [`docs/INTEGRATING.md`](docs/INTEGRATING.md) lists every input and output field, how to configure the
judge's API key, and how to wrap local agents such as Claude Code or Codex as AI members.

```python
import asyncio
from datetime import datetime, timedelta

from participation_router.judge import decide_resolved
from participation_router.router import AIMember, Message, Room, decide

room = Room(
    people=("Maya", "Tom"),
    ai_members=(
        AIMember("Assistant", "assistant", "the team's default assistant", default=True),
        AIMember("Analyst", "analyst", "works with spreadsheets, numbers and charts"),
    ),
)
t0 = datetime(2026, 11, 12, 10, 0)
history = [                                          # Message(id, time, sender, sender_is_ai, text)
    Message("m1", t0, "Maya", False, "@analyst chart unit sales by region"),
    Message("m2", t0 + timedelta(minutes=3), "Analyst", True, "Here is the chart. North sold the most."),
]
message = Message("m3", t0 + timedelta(minutes=4), "Maya", False, "and as a share of the total?")

decision = decide(message, room, history)            # rules only: pure, deterministic, no I/O
print(decision.decided_by)                           # "needs judge": a follow-up with no @ (rule 6)
```

### Plug in your own model call

For the messages the rules hand over, `decide_resolved` asks a judge model through an async function you pass in
(`side_call`). It is called with the prompt and five keyword arguments, and must return `(text, None)` on success or
`(None, reason)` on failure, without raising:

```python
async def my_model_call(prompt, *, max_tokens, purpose, module, tier, timeout):
    # Send `prompt` to a small, fast model and return its text. `max_tokens` (200) and `timeout` (3 seconds) are the
    # judge's budget. `purpose`, `module` ("participation_judge") and `tier` ("easy") are labels for your own
    # metering and model choice; ignore them if you have no use for them.
    return '{"who": "Analyst", "confidence": 0.9, "reason": "follows up on the chart Analyst just made"}', None

decision, verdict = asyncio.run(decide_resolved(message, room, history, side_call=my_model_call))
print(decision.responders, decision.decided_by, decision.model_tier)     # ['Analyst'] judge cheap
```

Any failure you report, and any reply the judge cannot parse, ends in nobody acting, with the reason recorded.

### Built-in model adapters

`participation_router.llm` has ready-made `side_call` functions. The OpenAI-compatible ones use only the standard
library; the Anthropic one needs the `anthropic` SDK (the `anthropic` extra of this package, or `pip install anthropic`):

```python
from participation_router.llm import (
    anthropic_side_call, openai_side_call, side_call_from_spec, siliconflow_side_call,
)

side_call = openai_side_call("<model>")                                  # reads OPENAI_API_KEY
side_call = openai_side_call("<model>", base_url="http://localhost:11434/v1", api_key_env=None)  # any OpenAI-compatible server
side_call = siliconflow_side_call()                                      # reads SILICONFLOW_API_KEY; DeepSeek-V4.1-Flash, thinking off
side_call = anthropic_side_call(min_timeout=60)                          # reads ANTHROPIC_API_KEY; Claude Opus 5.5, effort low; slower than the
                                                                         # judge's 3 s budget, so min_timeout raises it
side_call = side_call_from_spec("openai:<model>@http://localhost:11434/v1")   # the form the command line's --judge takes;
                                                                              # it always reads OPENAI_API_KEY, so set it to any
                                                                              # value for a server that needs no key

decision, verdict = asyncio.run(decide_resolved(message, room, history, side_call=side_call))
```

For a decision model as the judge there is one ready-made `decision_call`, also standard library only. "System One" is the name this code uses for the request it sends: one POST to `<base_url>/systemone` with `{"model", "state", "questions"}`, answered with a probability per option ([`docs/JUDGE.md`](docs/JUDGE.md#optional-a-decision-model-as-the-judge) shows the request and the answer):

```python
from participation_router.llm import systemone_decision_call

decision_call = systemone_decision_call("<model>", provider={"zdr": True})   # reads OPENROUTER_API_KEY; POSTs to <base_url>/systemone
decision, verdict = asyncio.run(decide_resolved(message, room, history, decision_call=decision_call, side_call=side_call))
```

OpenRouter is only the default address. A server with the same API, such as the model's own host, takes its address and the environment variable that holds its key:

```python
decision_call = systemone_decision_call("<model>", base_url="https://<host>/v1", api_key_env="MY_DECISION_KEY")
```

A server with a different API needs a `decision_call` of your own: an async function that sends the request the library builds and returns the answers ([`docs/INTEGRATING.md`](docs/INTEGRATING.md#a-decision-model-instead-of-an-llm) gives its shape). The rest of the library does not change.

SiliconFlow, Claude Opus 5.5 and, for the decision model, OpenRouter are simply the providers the saved benchmark runs
used; nothing in the router depends on them. A product that already meters its model calls should pass its own function instead.

## Adapting it to your product

The rules are a first pass, and the judge model decides the hard cases. How much the rules settle depends on how
people in your product address each other, so measure it on your own chats before relying on it. The work that
makes or breaks an integration is the adapter: turning your messages into `Room`, `AIMember` and `Message` with
the signals your product really records.

- [`docs/ADAPTING.md`](docs/ADAPTING.md): the field-by-field mapping and what goes wrong when it is loose,
  structured mentions (`Message.mentions`) and your own time windows (`RouterConfig`), a staged rollout, what the
  router returns when the judge fails, and the pitfalls at this seam.
- [`examples/adapter_template.py`](examples/adapter_template.py): a runnable adapter to copy. It converts an
  invented chat export into chat files; `--demo` prints the decisions.
- [`skills/participation-router-integration/SKILL.md`](skills/participation-router-integration/SKILL.md): the same
  steps as an Agent Skill, for a coding agent working in your code base: write the adapter, profile the export
  (`room-benchmark profile`), have a person label messages, and score the router against simple reference
  policies before anything is switched on.

## How a decision is made

The router reads the *shape* of the conversation first: who was @-mentioned, which message was quoted, who is mid-task, whether two people are talking to each other. Those rules settle the messages whose structure is clear with no model call: 17 of 38 messages (45%) on our own four practice chats (`room-benchmark profile chats` prints the count), and almost none on Social AI Ambient Bench, where people rarely @-mention and never quote (see [Results so far](#results-so-far)). When structure can't decide, it asks a small judge model one multiple-choice question.

Only people's messages are routed; AI members' messages are context. The router collects structural signals from the room and the recent history, then runs eight ordered rules. **The first rule that matches decides.**

| # | Rule | Outcome |
|---|---|---|
| 1 | An AI member is @-mentioned | That member replies (several named → all of them). An `@all` that names no member goes to the judge (an announcement wants no reply; a request does). |
| 2 | Only people are @-mentioned (by full name or by first name: `@Maya` reaches "Maya Chen") | No AI acts |
| 3 | The message quotes a message of an AI member that is still in the room | That member replies. Not when the text hands the quoted message to someone else: it speaks to another AI member by name (the name or handle opens the message, as in `Writer, tighten what Analyst wrote here` or `文案 把这段改短`, or closes it after a comma) or addresses a person by name (`Dana, did you see this?`). The quote then settles nothing and the later rules run; if the message reaches the judge, it is shown the quoted message. A name that merely appears in the text hands nothing on, and neither does anything else once the text speaks to the quoted member itself |
| 4 | An AI member has open work in this exchange | That member continues its task, on the same model |
| 5 | People are trading messages (within 3 min, no AI between) | Aimed at one of them → nobody: it addresses a person by name (`@Tom`, `Tom, …`, `…, Tom?`), or it answers / continues an exchange in which one addressed the other and asks nothing itself. Anything else may be a question put to the room → the judge. A name that merely appears ("Maya said…", "the max size") settles nothing |
| 6 | The person the AI just answered writes again within 120 s of that reply, with nobody else in between | The judge checks whether it is meant for that member. Someone else writing after the reply is not a follow-up: the judge sees the recent lines and decides (rule 7 or 8). An AI message that answered nobody (no person wrote in the 10 minutes before it: a reminder, a report) may be followed up by anyone |
| 7 | The chat has never had an AI reply (a new team) | The judge, told that a question here need not name an AI member. Signals carry `new_team`, so a host can show a tip on how to @-mention |
| 8 | Anything else | The judge |

Mentions are parsed carefully: an `@` inside `` `code` `` or a fenced code block, a blockquote, a link, a quoted example or an email address is not a call; `@all`, `@everyone`, `@here`, `@channel`, `@所有人`, `@全体成员` and `@全员` are recognised (unless a member of the room has that name); a handle ends at any punctuation, so `@Assistant，帮我` works, and so do an `@` written straight after Chinese text (`请@assistant 看一下`) and the full-width `＠`.

Only AI members that are in the room now are chosen: a quote of, a follow-up to, or open work by a member that has left (or was renamed) settles nothing, and the message goes on to the later rules. `history` is the messages before the new one; if a host passes the new message inside it, that copy (same `id`) is ignored, so message ids must be unique within a room.

### The judge

For an `@all`, rule 5 (when not aimed at a person) and rules 6 to 8 the judge gets **one multiple-choice question**: given the room's AI members (name and description), "a person" and "nobody", who should take this message? It answers with JSON — a choice, a confidence and a one-sentence reason.

- Confidence below **0.6** → *unsure* → nobody acts.
- **One person in the room** (the room's only person is writing, and nobody else wrote moments ago): the judge is told so, in place of the rule 5 and rule 7 lines. It may still answer "nobody" (a thank-you, a note to self, "don't reply"). If it answers "a person" or is unsure, the default member takes the message, since there is nobody else to ask. Signals carry `solo_person`, `fallback_member` and, when it happened, `fallback_used`.
- Any failure (timeout, refusal, malformed JSON, an unknown name, an exception) → nobody acts, with the reason recorded. **A judge outage never makes an agent speak.**
- The message and the recent context are fenced as data, so text in the chat that looks like instructions is classified, not followed.
- The judge sees what a person labelling the chat sees: the names of attached files, and the message this one quotes (author and a capped excerpt), even when that message is older than the recent lines.
- The judge never calls a model itself: you pass in your own async model call (`side_call`), so metering, budgets and vendor policy stay yours.

The judge can also be a decision model (`decision_call`): a model asked the same choice, plus a yes/no question per AI member, that answers with probabilities and no written reason. The top option decides, other members whose yes probability reaches 0.975 are added after the pick, and the LLM call becomes the fallback when the decision model gives no answer. See [`docs/JUDGE.md`](docs/JUDGE.md#optional-a-decision-model-as-the-judge).

The rubric and the reasoning behind it are in [`docs/JUDGE.md`](docs/JUDGE.md).

### Model tier

The router does not choose models. Each decision only carries an optional tier hint for whatever model router you already have: `balanced` for addressed replies, `inherit` when an agent continues its own task (switching models mid-task loses context and cache), `cheap` for a judge pick. Richer tier rules (e.g. one tier up for long attachments) are not in v0.1 yet.

## Decision records

Every decision can be turned into a record (`records.build_record`): the signals, the rule or judge that decided, who/how/tier, the reason, timing and cost, and **what a simpler baseline would have done on the same message**. The default baseline, `baselines.mention_followup_baseline`, is the policy most chat assistants ship today: reply when @-mentioned, allow a short follow-up window, otherwise stay silent. Where the baseline would itself need a classifier, the comparison is marked `undetermined` rather than claimed.

Records are plain dataclasses; `record_to_dict(record, workspace_id=..., ...)` adds your own columns before you store them. A record also has a `correction` field (wrong responder, missed reply, unwanted reply, pile-on), empty as built: the library does not detect corrections, so it is for the host to fill in when it sees one. Corrected records are then a ready evaluation set.

## Chat files

A test chat is two files with the same stem:

- `chat_x.room.json` — `{"people": [...], "ai_members": [{"name", "handle", "description", "default"}]}`; an AI member may also carry `ref`, the host's stable id
- `chat_x.jsonl` — one message per line: `id`, `ts` (ISO 8601), `sender`, `sender_is_ai`, `text`, and optionally `quote_of`, `attachments`, `open_runs` (AI members with work in progress in this exchange) and `mentions` (`{"ai": [...], "people": [...], "everyone": false}`: who the message mentions as the host knows it, used in place of the `@handles` in the text). A person's message may carry `expect` (the AI members who should reply; `[]` for none) and `expect_rule`.

| Chat | What it covers |
|---|---|
| `chat_a` | People and one assistant: mentions, a person-only @, people talking, a quote, `@all`, an `@` inside code |
| `chat_b` | Unclear messages with no @ — every one goes to the judge |
| `chat_c` | Three AI members: who takes a message, open work, a follow-up, several members named at once |
| `chat_d` | A tour that fires every rule and hand-over |

These are practice chats: the router may be developed against them. The Room Benchmark's scored chats (below) are kept apart.

## Room Benchmark

A test standard for rooms with several people and several AI members. Every router answers the same question — *given the room, the history and a new message from a person, which AI members reply?* — and every scored message ends in exactly one of five results:

| Result | Meaning |
|---|---|
| Right | The replying members match the right answer |
| Unwanted reply | The right answer is nobody, and an AI member replies |
| Missed reply | An AI member should reply, and none does |
| Wrong responder | AI members reply, but not the right ones |
| Pile-on | The right reply is there, and more AI members reply than should |

There is no blended score: a router that never speaks has no unwanted replies, and one that always speaks never misses one. Tables also give model calls per 100 messages, decision time and stability over repeated runs, per situation, and list every situation where another router beats ours. Each results row of this router then gets a table of its own that counts the results by deciding step: one line for each rule that decided a message, then one for the judge (or, without a judge, for the messages the rules left open), so a rule that is often wrong on your chats shows up by number.

**Routers compared**: this router with rules only and with a judge model, a mention + follow-up baseline, mention only, always the default member, round robin, always silent, and, with `--plain <spec>`, one plain prompt per message asking a model whether an AI member should reply (`src/participation_router/routers.py`); and three open-source routers through short adapters on their pinned public APIs (`src/participation_router/adapters/`): **Aurelio Semantic Router** (embedding similarity), **Microsoft Agent Framework group chat** (an orchestrator picks the next speaker) and **elizaOS shouldRespond** (each agent decides for itself). Routers that cannot stay silent also run with a "nobody" seat. What has been run so far is in [Results so far](#results-so-far).

**Run it on the practice chats** (from a clone; the right answers were written by the authors before the rules; chat D is a tour of the rules and has no labels, so the default `room-benchmark run` scores the 29 messages of chats A–C):

```bash
room-benchmark run                                   # chats/ + benchmark/practice/labels.jsonl
room-benchmark run --judge siliconflow               # add our router with a real judge: DeepSeek flash on SiliconFlow (SILICONFLOW_API_KEY)
room-benchmark run --judge openai:<model>            # OPENAI_API_KEY
room-benchmark run --judge openai:<model>@http://localhost:11434/v1   # any OpenAI-compatible server (OPENAI_API_KEY must be set, to any value if the server needs none)
room-benchmark run --judge anthropic:<model>         # ANTHROPIC_API_KEY
room-benchmark run --judge decision:<model>          # a decision model as the judge (a System One endpoint, see docs/JUDGE.md); OPENROUTER_API_KEY, zero data retention
                                                     # unless --decision-provider '<JSON>' says otherwise; decision:<model>@<base_url> sends no key unless --decision-key-env names one
room-benchmark run --judge decision:<model>@https://<host>/v1 --decision-key-env MY_DECISION_KEY   # another server with the same API, with its own key
room-benchmark run --plain openai:<model>            # add a plain prompt: one model call per message, no rules (same specs and keys as --judge, except decision:)
room-benchmark run --out results/                    # also write results.md and per-message details.jsonl (with the rule or judge that decided, for this router)
room-benchmark run --oss maf --oss elizaos           # add open-source routers (install adapters/<name>/ first)
# from an installed wheel, point PARTICIPATION_ROUTER_ELIZAOS_DIR at a checkout's adapters/elizaos
room-benchmark run --oss maf:anthropic --oss elizaos:anthropic   # the same routers on Claude Opus 5.5 (ceiling)
room-benchmark run --no-baselines --oss aurelio --save b.json   # Aurelio needs its own env (openai<3)
room-benchmark merge a.json b.json                   # one table from runs made in separate environments
```

### The scored chats

**The scored chats are not in the repository yet.** They are held back until two people have labelled them and the labels are frozen, and will be added then, together with the official results. There are 20 scripted chats with 273 person messages, covering 11 situations (each ≥ 22 messages), 56% Chinese or mixed, in rooms from 2 people + 1 AI member up to 8 people + 5 AI members. They were written before any router ran on them; two people label every message without seeing each other's answers, and only the agreed answers (`benchmark/labels/gold.jsonl`, written when the labelling is done) will be official.

The reason for holding them back: the chat files have no answer field, but they are scripts, and the AI members' later turns show most of the intended answers. Anyone who reads the chats first cannot label them blind. A router only ever receives the history before a message, so this does not help a router at run time. A labeller working from the CSV sheet does see those turns; the labelling page, which is what labellers are given, hides what follows a message until it is answered ([details](benchmark/README.md#what-the-chat-files-reveal)). What is held back, and what the commands do until then: [`benchmark/README.md`](benchmark/README.md#not-published-yet). Once the scored chats are published, `room-benchmark run --chats benchmark/scored` refuses other labels unless `--provisional` is given. Format, situations and labelling rules: [`benchmark/README.md`](benchmark/README.md).

The labelling tools work on your own chats today:

```bash
room-benchmark page label.html --chats my-chats --lang en    # a labelling page: one message at a time, what follows hidden
room-benchmark import alice.jsonl alice --chats my-chats --root my-chats    # the page's export → my-chats/labels/alice.jsonl
room-benchmark agree my-chats/labels/alice.jsonl my-chats/labels/bob.jsonl
```

Once the scored chats are published (until then the first four stop with one line that says the chats are not in this copy, and `agree` has no label files to read):

```bash
room-benchmark check                        # structure and coverage of the scored chats
room-benchmark page label.html              # a labelling page: one message at a time, what follows hidden
room-benchmark sheet labeller.csv           # the same as a CSV sheet: every message, an empty answer column
room-benchmark import labeller.csv alice    # → benchmark/labels/alice.jsonl
room-benchmark agree benchmark/labels/alice.jsonl benchmark/labels/bob.jsonl
```

## Results so far

Apart from the full Ambient run, everything below is a **development number**. The Room Benchmark's scored chats ([not in the repository yet](#the-scored-chats)) have not been
scored. No router with a model has run on them; rule code with no model was run over them once, on 26 November 2026, to count what a code change altered
([`benchmark/README.md`](benchmark/README.md)). The saved runs behind every figure, and the
commands that recompute the tables without calling a model, are in [`benchmark/runs/`](benchmark/runs/README.md).

**Outside data: the full Social AI Ambient Bench** — all 1,212 group chats (16,222 messages, 429 of which need a
reply), written and labelled by someone else (Text.ai), one AI member per room, mostly English. One run on 4 December
with a decision model as the judge ([write-up](benchmark/results/ambient-full-2026-12-04.md)):

| Router | Scenario pass rate | Macro F1 | Unwanted replies (FIR) | Missed replies (MIR) |
|---|---|---|---|---|
| participation-router + decision model | 77.6% | 80.0% | 1.3% | 35.2% |
| mention only | 72.4% | 54.2% | 0.0% | 94.9% |
| never reply | 71.6% | 49.3% | 0.0% | 100.0% |

- 200 of these chats are in the two samples the rules were developed with (below). On the other 1,012 the result is
  the same: 77.8%, 79.5%, 1.3% and 36.1%.
- The nine models on the dataset card score 3% to 67% on pass rate and 46% to 72% on macro F1. They ran as bare models
  with one short prompt, so this is not a like-for-like comparison, and seven of them miss fewer replies.
- The rules settle only 35 of the 16,222 messages here, so there is no saving in model calls on this data.

**Practice chats** — 29 messages in chats A–C, mean of 3 runs (one run for routers that call no model), measured on 19 November before the rules 5 and 7
change ([write-up](benchmark/results/practice-2026-11-19.md), 15 routers). The people who wrote these chats also
wrote the rules, so the figures favour this router and say little about other data:

| Router | Right | Model calls / 100 msgs |
|---|---|---|
| participation-router + judge (DeepSeek-V4.1-Flash) | 95.4% | 55 |
| participation-router + judge (Claude Opus 5.5) | 93.1% | 55 |
| participation-router, rules only | 75.9% | 0 |
| elizaOS shouldRespond (DeepSeek-V4.1-Flash) | 96.6% | 145 |
| mention + follow-up | 69.0% | 0 |
| Microsoft Agent Framework group chat (DeepSeek-V4.1-Flash) | 38–39% | 100 |
| Aurelio Semantic Router | 34–45% | 110 |

The 55 model calls per 100 messages are those of the 19 November code, whose rules settled 13 of the 29 messages.
The current rules settle 12 of them (41%) and send 17 to the judge, 59 calls per 100: to count it, copy chats A–C
into a folder of their own and run `room-benchmark profile <folder>`. Every saved run on these chats since the
change shows the same, the first being
[`practice-after.md`](benchmark/runs/ambient-rules-5-7-2026-11-23/practice-after.md).

**Earlier Ambient samples, with an LLM judge** — these runs score only the last 10 messages of each chat, so they are
not on the same scale as the full run above. The first run on a 100-scenario sample went badly: a 9% scenario pass rate,
against 72% for elizaOS ([write-up](benchmark/results/ambient-outside-check.md)). Rules 5 and 7 were then changed
using that sample, and the change was checked on a second sample of 100 scenarios (953 messages, one run each)
that was held out while the change was made ([write-up](benchmark/results/ambient-rules-5-7.md)):

| Router | Scenario pass rate | Unwanted replies (FIR) | Missed replies (MIR) | Model calls / 100 msgs |
|---|---|---|---|---|
| participation-router + judge, before the change | 10% | 24.3% | 84.4% | 0 |
| participation-router + judge, after the change | 71% | 3.4% | 18.8% | 100 |
| elizaOS shouldRespond | 70% | 2.9% | 43.8% | 100 |
| mention only (never replies, bar two turns) | 74% | 0.0% | 93.8% | 0 |

How to read it:

- After the change the router is level with elizaOS on pass rate and misses fewer replies.
- It still passes fewer scenarios than a router that never replies (71% against 74%). Most scenarios in this data
  need no reply in their scored turns, so one unwanted reply fails a scenario that silence would pass.
- On this data the judge is asked on every message, the same as elizaOS, so there is no cost advantage here. How
  often structure settles a message depends on how people address each other, and is not known for real
  workspaces until the router runs on real chats.
- The held-out sample is a split of the same data set, has been run twice, and is one run per router with 32
  messages that need a reply. It showed the change was not fitted to the development sample; it is not a fresh
  outside check. Its wrong answers were read one by one on 26 November, so it is development data now.

The samples and their source, licence and upstream "do not train on this" notice are in
[`benchmark/external/ambient/`](benchmark/external/ambient/README.md).

**Capability-library cases** — 126 messages in five invented chats on collaboration patterns
([write-up](benchmark/capability-library/README.md)). A model wrote the chats and three model sessions labelled
them, so these are development figures only: 89.7% right with the DeepSeek judge (three runs), 96.0% with Claude
Opus 5.5 (one run), 58.7% with the rules alone, 75.4% for elizaOS shouldRespond on DeepSeek (25 November, code
`8a0ef85`, a version from before the first public commit: see
[code versions](benchmark/runs/README.md#code-versions); after the later fixes 89.9% and 94.4%, see
[`review-fixes-2026-11-26.md`](benchmark/results/review-fixes-2026-11-26.md)).

**Later development sets and side checks** (each write-up gives its saved runs and limits): one person alone with
several AI members ([`solo-room-rule.md`](benchmark/results/solo-room-rule.md)); several members named in one
message, and quotes ([`names-and-quotes-2026-11-26.md`](benchmark/results/names-and-quotes-2026-11-26.md)); and two
public data sets, CLINC150 and When2Speak
([`side-checks-2026-11-26.md`](benchmark/results/side-checks-2026-11-26.md)).

## Status

| Part | State |
|---|---|
| Signals, eight rules, mention parser | Done, tested |
| Judge (prompt, parsing, confidence band, fail-safe) | Done, tested with a stub model; run live on the practice chats, the development sets and the outside samples listed in [`benchmark/runs/`](benchmark/runs/README.md) |
| Model adapters for the judge (SiliconFlow, OpenAI-compatible, Anthropic) | Done, tested against a local fake server; SiliconFlow (DeepSeek-V4.1-Flash) and Anthropic (Claude Opus 5.5) run live on the sets listed in [`benchmark/runs/`](benchmark/runs/README.md) |
| Decision records + baseline comparison | Done, tested |
| Replay tool, practice chats A–D | Done |
| Room Benchmark: scored chats, checker, labelling tools | Chats written, checker and labelling tools done; human labels in progress ([not in the repository yet](#the-scored-chats)) |
| Room Benchmark: routers, scoring, results tables | Done; run on the practice chats, the development sets and the outside samples. The scored chats have not been scored; official results follow the labelling |
| Open-source routers behind adapters (Aurelio, Microsoft Agent Framework, elizaOS) | Done; run live on the practice chats, the Ambient development sample (elizaOS also on the held-out sample), the capability-library cases, CLINC150 and, for elizaOS, When2Speak. The adapters were checked for fairness by a separate LLM agent session, not by a person outside the project and not by the upstream projects; corrections from their maintainers are welcome |
| Saved runs and outside data | Every run quoted above is saved in `benchmark/runs/`; two 100-scenario Ambient samples are in `benchmark/external/ambient/` (the full data set is not copied here), 500 CLINC150 requests in `benchmark/external/clinc150/` and 500 When2Speak rows in `benchmark/external/when2speak/` |

## Roadmap

- **Official benchmark results** — the scored chats, published with their agreed human labels, with the judge in place.
- **More open-source routers** — Arch-Router 1.5B, OpenAI Agents SDK handoffs and Group Sense, behind the same kind of adapter.
- **Judge calibration** — token log-probabilities or a threshold calibrated on labelled chats, and a comparison with small open decision models.
- **Remote agents** — A2A agents as candidates, with their agent cards as descriptions.

## Tests

```bash
pytest            # rules, mentions, judge, records, model adapters, scoring, benchmark tools
ruff check .
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup and the benchmark rules,
[SECURITY.md](SECURITY.md) for reporting a vulnerability and [CHANGELOG.md](CHANGELOG.md) for what has changed.

## Licence

Apache-2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 The participation-router authors.

`benchmark/external/ambient/` holds samples of Social AI Ambient Bench by Text.ai, also Apache-2.0, with its own
[LICENSE](benchmark/external/ambient/LICENSE) and [README](benchmark/external/ambient/README.md) (source, revision,
what was changed, and the upstream notice that the data must not appear in training corpora).

`benchmark/external/clinc150/` holds 500 requests from CLINC150 (Larson et al., 2019), licensed CC BY 3.0, and
`benchmark/external/when2speak/` 500 rows from When2Speak by Duke Trust Lab, licensed CC BY 4.0. Their READMEs give
source, revision and what was changed.
