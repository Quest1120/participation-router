# Participation Router

**Teach AI agents when to do work and when to shut up.**

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/fork-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/images/fork-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/fork-dark.svg">
  <img src="docs/images/fork-light.svg" alt="Two messages start with “can someone”. “Can someone take my on-call shift tonight?” goes to nobody: every AI stays quiet. “Can someone find the commit that broke checkout?” goes to the AI engineer, who does the work.">
</picture>

Participation Router routes work to the right AI agent in group chats where humans and AI agents work together. For every message, it decides which agents should take on the task and which should stay quiet: one, several, or nobody.

An agent that answers everything is noise. One that waits for an @-mention misses the follow-ups. This is the step in between: a small Python library with no dependencies that you call before any agent starts work. It only returns a decision, with a reason you can read, so it works with any agent stack.

```bash
pip install "git+https://github.com/Quest1120/participation-router"
```

Python 3.10+. Version 0.1 and early: it works and is tested, but interfaces may still change.

## Example

Checkout broke after a deploy. Three people and four AI agents are in the chat. A yellow box is an agent starting work; dots mean every agent stays quiet.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/chat-narrow-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/images/chat-narrow-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/chat-dark.svg">
  <img src="docs/images/chat-light.svg" alt="One group chat with three people and four AI agents. Maya: “checkout errors jumped after the 2pm deploy. can someone find the commit that broke it?” goes to Engineer. Tom: “ugh, that one was mine” goes to nobody. Priya: “happens to all of us. Tom, can you review the fix?” goes to nobody. Tom: “looking now” goes to nobody. Maya: “how much revenue did we lose?” goes to Analyst. Maya: “split that by country” goes to Analyst. Priya: “@writer draft an apology to those customers, @analyst pull the list of who to send it to” goes to Analyst and Writer. Tom: “fix is approved and live. Engineer got it right, it was the rounding” goes to nobody. Maya: “thanks everyone, can someone stay on call with me tonight?” goes to nobody.">
</picture>

- "split that by country" has no @-mention and still reaches the Analyst, as a follow-up.
- Priya's one message starts two agents.
- Tom names the Engineer near the end but asks for nothing, so the Engineer stays quiet.

The incident is made up and the agents' own messages are left out. The routing is real output, with a decision model as the judge: the same in five runs out of five.

To replay a different, shorter chat yourself, with no API key (lines that need the judge are then left open):

```bash
git clone https://github.com/Quest1120/participation-router && cd participation-router
python -m venv .venv && . .venv/bin/activate && pip install -e .
python examples/local_agents.py --demo
```

## How it decides

1. **It reads the shape of the conversation.** Who was @-mentioned, which message was quoted, who is mid-task, whether two people are talking to each other. When that settles it, no model is called.
2. **If that is not enough, it asks a small judge model one multiple-choice question:** which agent, a person, or nobody? You choose the model.
3. **If the judge is unsure or fails, nobody acts.** The exception is a chat with only one person in it: when the judge is unsure there, or answers "a person", the default agent takes the message.

The eight rules, in order, are in [How a decision is made](docs/HOW_IT_DECIDES.md).

## How well it works

On all 1,212 group chats of Social AI Ambient Bench, a data set written and labelled by someone else, with a decision model as the judge:

| | Unwanted replies | Missed replies | Macro F1 | Scenarios passed |
|---|--:|--:|--:|--:|
| **Participation Router** | 1.3% | 35.2% | 80.0% | 77.6% |
| Reply only when @-mentioned | 0.0% | 94.9% | 54.2% | 72.4% |
| Never reply | 0.0% | 100.0% | 49.3% | 71.6% |

It rarely interrupts, and it still misses about a third of the replies it should give. This is one run, with one AI agent per chat, so it tests whether to reply, not which agent should. 200 of the chats were in samples used to develop the rules; on the other 1,012 the result is about the same. Nearly every message here went to the judge, so the rules saved no model calls on this data. [The full write-up](benchmark/results/ambient-full-2026-12-04.md) has the limits and the published model scores, and [all results](benchmark/RESULTS.md) include the runs that went badly.

## Use it from Python

```python
from datetime import datetime, timedelta

from participation_router.router import AIMember, Message, Room, decide

room = Room(
    people=("Maya", "Tom"),
    ai_members=(
        AIMember("Assistant", "assistant", "the team's default assistant", default=True),
        AIMember("Analyst", "analyst", "works with spreadsheets, numbers and charts"),
    ),
)
now = datetime(2026, 11, 12, 10, 0)

# id, time, sender, is the sender an AI, text
ask = Message("m1", now, "Maya", False, "@analyst chart unit sales by region")
decision = decide(ask, room, [])
print(decision.responders, decision.reason)
# ['Analyst'] @-mentioned: Analyst

chat = Message("m2", now + timedelta(minutes=1), "Maya", False, "@Tom lunch?")
decision = decide(chat, room, [ask])
print(decision.responders, decision.reason)
# [] people only: @tom
```

`decide` is rules only: no model, no I/O. When it answers "needs judge", `decide_resolved` asks the model you pass in. There are ready-made calls for OpenAI-compatible servers, Anthropic and decision models, or you can [write your own](docs/REFERENCE.md#plug-in-your-own-model-call). [`examples/quickstart.py`](examples/quickstart.py) is a longer example with a stand-in judge.

## Add it to your product

The work is in the adapter: turning your messages into `Room`, `AIMember` and `Message`. Start from [`examples/adapter_template.py`](examples/adapter_template.py), or give your coding agent the [integration skill](skills/participation-router-integration/SKILL.md), which also has a person label messages and scores the router on your own chats before anything is switched on.

## Documentation

- [Integrating](docs/INTEGRATING.md): every input and output field, API keys, wrapping local agents
- [Adapting it to your product](docs/ADAPTING.md): field mapping, staged rollout, pitfalls
- [How a decision is made](docs/HOW_IT_DECIDES.md) and [the judge](docs/JUDGE.md)
- [Reference](docs/REFERENCE.md): model calls, decision records, chat files
- [How it differs from other routers](docs/COMPARISON.md)
- [Room Benchmark](benchmark/ROOM_BENCHMARK.md): test any router on rooms with several people and several agents (practice chats included; our scored chats are not published or scored yet)
- [Status and roadmap](docs/STATUS.md)

## Contributing

A wrong decision is the most useful thing you can report: [open an issue](https://github.com/Quest1120/participation-router/issues/new/choose) with the messages that led to it, with anything private removed. [CONTRIBUTING.md](CONTRIBUTING.md) has the development setup and the benchmark rules, and [SECURITY.md](SECURITY.md) says how to report a vulnerability.

## Licence

Apache-2.0 — see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 The participation-router authors.

`benchmark/external/ambient/` holds samples of Social AI Ambient Bench by Text.ai, also Apache-2.0, with its own
[LICENSE](benchmark/external/ambient/LICENSE) and [README](benchmark/external/ambient/README.md) (source, revision,
what was changed, and the upstream notice that the data must not appear in training corpora).

`benchmark/external/clinc150/` holds 500 requests from CLINC150 (Larson et al., 2019), licensed CC BY 3.0, and
`benchmark/external/when2speak/` 500 rows from When2Speak by Duke Trust Lab, licensed CC BY 4.0. Their READMEs give
source, revision and what was changed.
