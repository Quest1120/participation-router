# Results so far

Apart from the full Ambient run, everything below is a **development number**. The Room Benchmark's scored chats ([not in the repository yet](ROOM_BENCHMARK.md#the-scored-chats)) have not been
scored. No router with a model has run on them; rule code with no model was run over them once, on 26 November 2026, to count what a code change altered
([`benchmark/README.md`](README.md)). The saved runs behind every figure, and the
commands that recompute the tables without calling a model, are in [`benchmark/runs/`](runs/README.md).

**Outside data: the full Social AI Ambient Bench** — all 1,212 group chats (16,222 messages, 429 of which need a
reply), written and labelled by someone else (Text.ai), one AI member per room, mostly English. One run on 4 December
with a decision model as the judge ([write-up](results/ambient-full-2026-12-04.md)):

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
change ([write-up](results/practice-2026-11-19.md), 15 routers). The people who wrote these chats also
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
[`practice-after.md`](runs/ambient-rules-5-7-2026-11-23/practice-after.md).

**Earlier Ambient samples, with an LLM judge** — these runs score only the last 10 messages of each chat, so they are
not on the same scale as the full run above. The first run on a 100-scenario sample went badly: a 9% scenario pass rate,
against 72% for elizaOS ([write-up](results/ambient-outside-check.md)). Rules 5 and 7 were then changed
using that sample, and the change was checked on a second sample of 100 scenarios (953 messages, one run each)
that was held out while the change was made ([write-up](results/ambient-rules-5-7.md)):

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
[`benchmark/external/ambient/`](external/ambient/README.md).

**Capability-library cases** — 126 messages in five invented chats on collaboration patterns
([write-up](capability-library/README.md)). A model wrote the chats and three model sessions labelled
them, so these are development figures only: 89.7% right with the DeepSeek judge (three runs), 96.0% with Claude
Opus 5.5 (one run), 58.7% with the rules alone, 75.4% for elizaOS shouldRespond on DeepSeek (25 November, code
`8a0ef85`, a version from before the first public commit: see
[code versions](runs/README.md#code-versions); after the later fixes 89.9% and 94.4%, see
[`review-fixes-2026-11-26.md`](results/review-fixes-2026-11-26.md)).

**Later development sets and side checks** (each write-up gives its saved runs and limits): one person alone with
several AI members ([`solo-room-rule.md`](results/solo-room-rule.md)); several members named in one
message, and quotes ([`names-and-quotes-2026-11-26.md`](results/names-and-quotes-2026-11-26.md)); and two
public data sets, CLINC150 and When2Speak
([`side-checks-2026-11-26.md`](results/side-checks-2026-11-26.md)).
