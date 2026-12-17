# Room Benchmark — scored chats, official results

<!-- Skeleton for the official write-up. Copy to benchmark/results/scored-YYYY-MM-DD.md after
     `scripts/official_run.sh` finishes, fill every {{…}}, delete these comments. Numbers come only from
     results/scored/summary.md (the big table) and results/scored/merged.md (per situation, where another
     router beats ours). Mirrors benchmark/results/practice-2026-11-19.md. -->

Run on {{YYYY-MM-DD}}. {{R}} routers × {{N}} scored messages (20 scored chats, 11 situations), model-calling routers 3 runs each ({{1}} run for the Claude Opus 5.5 ceiling of the open-source routers). Labels: `benchmark/labels/gold.jsonl` ({{N_AGREED}} agreed, {{N_RESOLVED}} resolved, {{N_OPEN}} left open and not scored). Frozen: `benchmark/FROZEN.sha256` ({{UTC time from its header}}).

> **The exam.** The scored chats were written before any router ran on them, and no router was changed after seeing these results. {{One sentence on the size of one message in points: 1 message = {{100/N}} points.}}
>
> Runs before the freeze. Before the labels existed, rule code of two versions, with no model, was run over these chats once, to count what a code change altered: 1 decision settled by a rule and 26 judge prompts, of 273 messages ([`review-fixes-2026-11-26.md`](review-fixes-2026-11-26.md); the count was not saved). The counts are all that was looked at, and no router was changed because of them.
>
> Two provisional runs followed before the freeze, on 13 and 16 December 2026 (`benchmark/README.md`). Their scores and wrong answers were read, and 19 of the 26 disagreements in the labels were settled after the second.

## The big table

Every outcome is averaged over the router's runs. Rows: this router, then the open-source routers, then the fixed baselines; sorted by mean right within each group.

<!-- Paste the table from results/scored/summary.md here. -->

| # | Group | Router | Model | Right (mean of runs) | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 | Runs | Stable |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ours | participation-router + judge | DeepSeek-V4.1-Flash | **{{}}** | | | | | | | | 3 | |
| … | | | | | | | | | | | | | |

## What it shows

<!-- Three to five numbered findings, each led by one bold sentence, each backed by a number from the table.
     Say plainly where this router loses. -->

1. **{{finding}}** {{evidence}}
2. **{{finding}}** {{evidence}}
3. **{{finding}}** {{evidence}}

## Right decisions by situation

<!-- Paste "Right decisions by situation" from results/scored/merged.md (first run per router). -->

| Situation | n | {{router columns}} |
|---|---|---|
| ADR | {{}} | |
| NOC | {{}} | |
| PER | {{}} | |
| TLK | {{}} | |
| ABT | {{}} | |
| FUP | {{}} | |
| OPN | {{}} | |
| WHI | {{}} | |
| WIP | {{}} | |
| COR | {{}} | |
| NOI | {{}} | |

## Where another router beats ours

<!-- Paste from results/scored/merged.md; one line of explanation per situation where it is not obvious. -->

- {{situation}}: {{router}} {{x%}} vs {{ours}} {{y%}} — {{why}}

## Agreement between the labellers and the authors' answers

- One person labelled each of the {{N_ALL}} person messages, without being given the authors' answers or the situation tags: labeller A the 9 English chats (121), labeller B the 11 Chinese or mixed chats (152). {{Each one's relation to the project: did they write rules or chats, had they seen any router's output?}} No message was labelled by two people, so there is no person-to-person agreement figure. The authors' answers were written by a model (Claude).
- {{Whether each used the page, which hides what follows, or the CSV sheet, which shows the AI members' later messages.}} Those later messages show most of the authors' intended answers (`benchmark/README.md`, "What the chat files reveal").
- Agreement before discussion: **{{share}}** ({{n_differ}} of {{N_ALL}} differ), from `room-benchmark gold`.
- A maintainer settled the disagreements, seeing both answers and a model's suggestion: {{N_RESOLVED}} resolved, {{N_OPEN}} left open (not scored).
- Where they disagreed most: {{situations with the most disagreements, and a typical example}}.

## What changed vs the practice results

<!-- Compare with benchmark/results/practice-2026-11-19.md (29 messages, chats the router was designed on). -->

| Router | Practice (29 msgs) | Scored ({{N}} msgs) | Change |
|---|---|---|---|
| participation-router + judge (DeepSeek-V4.1-Flash) | 95.4% | {{}} | {{}} |
| participation-router + judge (Claude Opus 5.5) | 93.1% | {{}} | {{}} |
| participation-router (rules only) | 75.9% | {{}} | {{}} |
| elizaOS shouldRespond (DeepSeek-V4.1-Flash) | 96.6% | {{}} | {{}} |
| elizaOS shouldRespond (Claude Opus 5.5) | 85.1% | {{}} | {{}} |
| Microsoft Agent Framework group chat + nobody seat (Opus) | 55.2% | {{}} | {{}} |
| Aurelio Semantic Router + nobody seat | 44.8% | {{}} | {{}} |
| mention + follow-up | 69.0% | {{}} | {{}} |

- {{Which findings of the practice run held, which did not, and the situations the practice chats barely covered (ABT, COR, NOC had 0–1 messages there).}}

## Setup

- **Same input** for every router: the room (people; AI members with name, @handle, one-line description; one default), the history, the new message.
- **Same model**: every router that calls a general model uses `deepseek-ai/DeepSeek-V4.1-Flash` on SiliconFlow (thinking off), and again `claude-opus-5-5` as a strong-model ceiling with identical settings everywhere (effort low, max_tokens ≥ 4000, no sampling parameters, no server-side fallback, 60 s, 2 retries). Aurelio embeds with `Qwen/Qwen3-Embedding-0.6B` and calls no LLM.
- **Open-source routers on their public APIs**, pinned, with their own prompts and defaults: Aurelio semantic-router {{1.1.2}}; Microsoft Agent Framework (agent-framework-core {{1.26.0}}); elizaOS @elizaos/core {{1.7.2}}. Routers that cannot stay silent also run with a "nobody" seat.
- **Errors** (timeouts, refusals, unparsable replies, framework exceptions) are a separate outcome, never counted as right.
- **Code**: commit {{sha}}. Cost: {{$ Opus}}, {{$ SiliconFlow}} (estimate printed by the script: {{$}}).

## Reproduce

```bash
scripts/official_run.sh benchmark/labels/labeller-a.jsonl benchmark/labels/labeller-b.jsonl --resolutions {{disagreements.csv}}
# = room-benchmark gold → check → freeze → check --frozen → runs (a) (b) (c) → merge → summary
scripts/official_run.sh --dry-run    # print every command without running anything
# The script is the maintainers' macOS convenience wrapper; its header lists the same commands to run by hand.
```

## Caveats

- **Scripted chats.** The scored chats are written, not recorded from real teams; {{share}} were drafted with a model and edited by hand.
- **Size.** {{N}} messages; one message is {{100/N}} points, and some situations have only ~22 messages, so per-situation differences under ~10 points are noise.
- **Label ambiguity.** {{N_OPEN}} messages are open (no decision was reached) and are not scored; reasonable people disagree on {{e.g. OPN and FUP-when-stale}}.
- **Same authors.** The people who built this router also wrote and labelled the chats; the labelling rules (`benchmark/README.md`) were fixed before any router ran on them.
- **Ceiling runs.** The Opus rows of the open-source routers ran once, not three times, for cost.
- {{anything else that went wrong on the day: retries, errors, a rerun}}
