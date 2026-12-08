# Reference: model calls, decision records and chat files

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

## Plug in your own model call

First, a room, a short history and a message that the rules leave to the judge. The later examples on this page reuse these names:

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

## Built-in model adapters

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

For a decision model as the judge there is one ready-made `decision_call`, also standard library only. "System One" is the name this code uses for the request it sends: one POST to `<base_url>/systemone` with `{"model", "state", "questions"}`, answered with a probability per option ([`docs/JUDGE.md`](JUDGE.md#optional-a-decision-model-as-the-judge) shows the request and the answer):

```python
from participation_router.llm import systemone_decision_call

decision_call = systemone_decision_call("<model>", provider={"zdr": True})   # reads OPENROUTER_API_KEY; POSTs to <base_url>/systemone
decision, verdict = asyncio.run(decide_resolved(message, room, history, decision_call=decision_call, side_call=side_call))
```

OpenRouter is only the default address. A server with the same API, such as the model's own host, takes its address and the environment variable that holds its key:

```python
decision_call = systemone_decision_call("<model>", base_url="https://<host>/v1", api_key_env="MY_DECISION_KEY")
```

A server with a different API needs a `decision_call` of your own: an async function that sends the request the library builds and returns the answers ([`docs/INTEGRATING.md`](INTEGRATING.md#a-decision-model-instead-of-an-llm) gives its shape). The rest of the library does not change.

SiliconFlow, Claude Opus 5.5 and, for the decision model, OpenRouter are simply the providers the saved benchmark runs
used; nothing in the router depends on them. A product that already meters its model calls should pass its own function instead.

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

These are practice chats: the router may be developed against them. The Room Benchmark's [scored chats](../benchmark/ROOM_BENCHMARK.md#the-scored-chats) are kept apart.
