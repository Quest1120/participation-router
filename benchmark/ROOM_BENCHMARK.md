# Room Benchmark

A test standard for rooms with several people and several AI members. Every router answers the same question — *given the room, the history and a new message from a person, which AI members reply?* — and every scored message ends in exactly one of five results:

| Result | Meaning |
|---|---|
| Right | The replying members match the right answer |
| Unwanted reply | The right answer is nobody, and an AI member replies |
| Missed reply | An AI member should reply, and none does |
| Wrong responder | AI members reply, but not the right ones |
| Pile-on | The right reply is there, and more AI members reply than should |

There is no blended score: a router that never speaks has no unwanted replies, and one that always speaks never misses one. Tables also give model calls per 100 messages, decision time and stability over repeated runs, per situation, and list every situation where another router beats ours. Each results row of this router then gets a table of its own that counts the results by deciding step: one line for each rule that decided a message, then one for the judge (or, without a judge, for the messages the rules left open), so a rule that is often wrong on your chats shows up by number.

**Routers compared**: this router with rules only and with a judge model, a mention + follow-up baseline, mention only, always the default member, round robin, always silent, and, with `--plain <spec>`, one plain prompt per message asking a model whether an AI member should reply (`src/participation_router/routers.py`); and three open-source routers through short adapters on their pinned public APIs (`src/participation_router/adapters/`): **Aurelio Semantic Router** (embedding similarity), **Microsoft Agent Framework group chat** (an orchestrator picks the next speaker) and **elizaOS shouldRespond** (each agent decides for itself). Routers that cannot stay silent also run with a "nobody" seat. What has been run so far is in [Results so far](RESULTS.md#results-so-far).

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

## The scored chats

**The scored chats are not in the repository yet.** They are held back until their labels are frozen, and will be added then, together with the official results. There are 20 scripted chats with 273 person messages, covering 11 situations (each ≥ 22 messages), 56% Chinese or mixed, in rooms from 2 people + 1 AI member up to 8 people + 5 AI members. They were written before any router ran on them. One person labelled each message without being given the authors' answers, which a model wrote; where the two differed (26 of 273), a maintainer decided ([how, and what it does not show](README.md#gold-labels-and-the-freeze)). Only those answers, once frozen (`benchmark/labels/gold.jsonl`), will be official. Routers were run on the chats before the freeze, which the rules forbid; [those runs are on record](README.md).

The reason for holding them back: the chat files have no answer field, but they are scripts, and the AI members' later turns show most of the intended answers. Anyone who reads the chats first cannot label them blind. A router only ever receives the history before a message, so this does not help a router at run time. A labeller working from the CSV sheet does see those turns; the labelling page, which is what labellers are given, hides what follows a message until it is answered ([details](README.md#what-the-chat-files-reveal)). What is held back, and what the commands do until then: [`benchmark/README.md`](README.md#not-published-yet). Once the scored chats are published, `room-benchmark run --chats benchmark/scored` refuses other labels unless `--provisional` is given. Format, situations and labelling rules: [`benchmark/README.md`](README.md).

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
