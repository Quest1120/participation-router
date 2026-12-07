# Saved runs

Every benchmark run made so far, as the files `room-benchmark run --save` wrote. The write-ups in
[`../results/`](../results/) quote numbers from them. With the files here, every number in those write-ups can be
recomputed without calling a model.

No run on the scored chats (`benchmark/scored`) exists. They are not run until two people have labelled them. One
count with rule code and no model was made on them on 26 November 2026 and was not saved; it is described in
[`../README.md`](../README.md).

## Code versions

The seven-character codes in the "Code" columns below and in the write-ups (`d03552f`, `9d65b98` and so on) name
commits in the development history before the first public commit. That history is not published, so none of
these commits can be checked out, compared or looked up from this repository. They are kept as names for the code
version a run was made with, and some of the saved files carry the same names.

What that means for a reader:

- **Every saved run can be read, and its tables recomputed from the saved files**, with the current code and no
  model call. For example `python benchmark/runs/practice-2026-11-19/big_table.py` prints the 19 November practice
  table; the commands for the other folders are under [Recompute the tables](#recompute-the-tables).
- **A result made with older code cannot be re-run from this repository.** The run commands in the write-ups are
  the commands that were used; run today, they give the current code's result, which need not match a table
  measured on an earlier version.
- **The scripts that compare two code versions cannot be run again**: `solo-room-2026-11-26/routing_changes.py` and
  `review-fixes-2026-11-26/routing_changes.py` need the source of both versions. Their output is saved next to
  them as `routing-changes.json`.

## What was run

| Folder | Date | Test data | Code | Write-up |
|---|---|---|---|---|
| [`practice-2026-11-19/`](practice-2026-11-19/) | 19 Nov | Practice chats A–C, 29 messages, written by us | `d03552f` | [`practice-2026-11-19.md`](../results/practice-2026-11-19.md) |
| [`ambient-2026-11-19/`](ambient-2026-11-19/) | 19 Nov | Social AI Ambient Bench, development sample, 930 messages | `d03552f` | [`ambient-outside-check.md`](../results/ambient-outside-check.md) |
| [`ambient-rules-5-7-2026-11-23/`](ambient-rules-5-7-2026-11-23/) | 23 Nov | Ambient development and held-out samples (930 and 953 messages); practice chats | `d03552f`, `48db3c2`, `8488be4`, `9d65b98` | [`ambient-rules-5-7.md`](../results/ambient-rules-5-7.md) |
| [`capability-library-2026-11-25/`](capability-library-2026-11-25/) | 25 Nov | Capability-library cases, 126 messages, written by us from a list of collaboration patterns | `8a0ef85` | [`../capability-library/README.md`](../capability-library/README.md) |
| [`side-checks-2026-11-26/`](side-checks-2026-11-26/) | 26 Nov | CLINC150 (500 requests, which member) and When2Speak (500 decision points, whether to reply) | `139b31c` (`21ed7ea` plus the two converters); the open-source routers at the versions `adapters/` pins | [`side-checks-2026-11-26.md`](../results/side-checks-2026-11-26.md) |
| [`solo-room-2026-11-26/`](solo-room-2026-11-26/) | 26 Nov | One-person chats (76 messages) and CLINC150 again, before and after the one-person-room rule | `eca212a` (before; the runs were made on the same router, judge and scoring code) and `b21e7b7` (after) | [`solo-room-rule.md`](../results/solo-room-rule.md) |
| [`review-fixes-2026-11-26/`](review-fixes-2026-11-26/) | 26 Nov | Capability-library cases, one-person chats, practice chats and When2Speak, after the fixes from two code reviews | `d0d2733` | [`review-fixes-2026-11-26.md`](../results/review-fixes-2026-11-26.md) |
| [`names-and-quotes-2026-11-26/`](names-and-quotes-2026-11-26/) | 26 Nov | Names-and-quotes cases (117 messages), before and after rule 3 stopped answering a quote that is handed to someone else | `9a4c04e` (before) and `e8b6336` (after); the two alternatives it also holds ran on code that was not committed | [`names-and-quotes-2026-11-26.md`](../results/names-and-quotes-2026-11-26.md) |
| [`decision-judge-2026-12-01/`](decision-judge-2026-12-01/) | 1 Dec | Capability-library cases, practice chats, one-person chats and names-and-quotes cases (348 messages), with a decision model as the judge. This is not the shared judge model of the other rows, so it is not compared with them | `d1a8719` | [`docs/JUDGE.md`](../../docs/JUDGE.md#accuracy-on-the-development-sets) |
| [`ambient-full-2026-12-04/`](ambient-full-2026-12-04/) | 4 Dec | The full Social AI Ambient Bench, 16,222 messages, with the same decision model as the judge | `7e579f1` | [`ambient-full-2026-12-04.md`](../results/ambient-full-2026-12-04.md) |

The Ambient samples themselves are in [`../external/ambient/`](../external/ambient/), with the dataset's licence
and its "do not include in training corpora" notice in
[`../external/ambient/README.md`](../external/ambient/README.md). The saved Ambient runs (`ambient-*/`) hold each
router's decision per scenario and turn id and none of the dataset's message text.

## Headline numbers

**Practice chats** (29 messages, mean of 3 runs, 15 routers; full table from `big_table.py`):

| Router | Right | Model calls / 100 msgs |
|---|---|---|
| participation-router + judge (DeepSeek-V4.1-Flash) | 95.4% | 55 |
| participation-router + judge (Claude Opus 5.5) | 93.1% | 55 |
| participation-router, rules only | 75.9% | 0 |
| elizaOS shouldRespond (DeepSeek-V4.1-Flash) | 96.6% | 145 |
| mention + follow-up | 69.0% | 0 |
| Microsoft Agent Framework group chat (DeepSeek-V4.1-Flash) | 38–39% | 100 |
| Aurelio Semantic Router | 34–45% | 110 |

These chats were written by the same people who wrote the rules, so the figures say little about other data.

**Ambient, full data set** (1,212 scenarios, 16,222 messages, one run; from `ambient-full-2026-12-04/rescore.py`):

| Router | Scenario pass rate | Macro F1 | Unwanted replies (FIR) | Missed replies (MIR) |
|---|---|---|---|---|
| participation-router + decision model | 77.6% | 80.0% | 1.3% | 35.2% |
| mention only | 72.4% | 54.2% | 0.0% | 94.9% |
| never reply | 71.6% | 49.3% | 0.0% | 100.0% |

**Ambient, held-out sample** (100 scenarios, 953 messages, one run each):

| Router | Scenario pass rate | Unwanted replies (FIR) | Missed replies (MIR) | Model calls / 100 msgs |
|---|---|---|---|---|
| participation-router + judge, before the rules 5 and 7 change (`d03552f`) | 10% | 24.3% | 84.4% | 0 |
| participation-router + judge, after (`9d65b98`) | 71% | 3.4% | 18.8% | 100 |
| elizaOS shouldRespond | 70% | 2.9% | 43.8% | 100 |
| mention only (never replies, bar two turns) | 74% | 0.0% | 93.8% | 0 |

After the change the router is level with elizaOS on pass rate and misses fewer replies. It still passes fewer
scenarios than never replying, and on this data it asks the judge on every message.

## Files

### `practice-2026-11-19/`

| File | Routers | Runs |
|---|---|---|
| `runA.json` | participation-router (rules only; + DeepSeek judge; + Opus judge), the four baselines, Microsoft Agent Framework, elizaOS | 1 for routers without a model, 3 for the rest |
| `runB.json` | Aurelio Semantic Router, as shipped and with a "nobody" seat | 3 |
| `runC.json` | Microsoft Agent Framework and elizaOS on Claude Opus 5.5 | 3 |
| `big_table.py` | Prints the 15-router table from the three files | |

### `ambient-2026-11-19/` (development sample)

| File | Routers |
|---|---|
| `a.json`, `a.md` | participation-router (rules only; + judge), the four baselines, elizaOS |
| `b.json`, `b.md`, `b.stderr.log` | Microsoft Agent Framework, as shipped and with a "nobody" seat. The log holds the framework's own warnings. |
| `c.json`, `c.md` | Aurelio Semantic Router, as shipped and with a "nobody" seat |
| `d.json` | participation-router with rule 7 switched off (a diagnostic, not a router we ship) |
| `merged.md` | One table of a, b and c |

### `ambient-rules-5-7-2026-11-23/`

| File | Sample | Code | What it is |
|---|---|---|---|
| `dev-v1.json` | development | `48db3c2` | Rule 5 silent when a person's name appears anywhere |
| `dev-v2.json` | development | a state that was never committed | Rule 5 silent only on an address form; stricter prompt wording |
| `dev-v3.json` | development | `8488be4` | The prompt names the message to classify |
| `holdout-old.json` | held out | `d03552f` | The router before the change |
| `holdout-new-run1.json` | held out | `8488be4` | First held-out run |
| `holdout-new.json` | held out | `9d65b98` | Second held-out run, after the second review. The numbers quoted above. |
| `holdout-eliza.json` | held out | `9d65b98` | elizaOS on the same sample |
| `practice-before.json` | practice chats | `d03552f` | 3 runs |
| `practice-after.json` | practice chats | `9d65b98` | 3 runs |

Each `.json` has a `.md` next to it: the table `room-benchmark run` printed for that run.

## Recompute the tables

These folders carry their own scripts, and the command is at the top of each script:
`side-checks-2026-11-26/recount.py`, `solo-room-2026-11-26/rescore.py` and `ambient-full-2026-12-04/rescore.py` (the
two `routing_changes.py` scripts are the exception: see [Code versions](#code-versions)). For the earlier folders:

From the repository root, with the package installed (`pip install -e .`):

```bash
R=benchmark/runs; E=benchmark/external/ambient

# practice chats, 15 routers
python $R/practice-2026-11-19/big_table.py

# Ambient metrics (scenario pass rate, macro F1, FIR, MIR)
python -m participation_router.external.ambient metrics $R/ambient-2026-11-19/{a,b,c,d}.json --labels $E/dev/labels.jsonl
python -m participation_router.external.ambient metrics $R/ambient-rules-5-7-2026-11-23/dev-v{1,2,3}.json --labels $E/dev/labels.jsonl
python -m participation_router.external.ambient metrics $R/ambient-rules-5-7-2026-11-23/holdout-{old,new,eliza}.json \
       --labels $E/holdout/labels.jsonl
```

To run a router again (this calls the model and needs `SILICONFLOW_API_KEY`; it runs the current code, see
[Code versions](#code-versions)):

```bash
room-benchmark run --chats $E/holdout/chats --labels $E/holdout/labels.jsonl --runs 1 --judge siliconflow --save out.json
```

### `decision-judge-2026-12-01/`

| File | What it is |
|---|---|
| `cap.json`, `practice.json`, `solo.json`, `nq.json` | The router with a decision model as the judge, 3 runs each. Each judged message carries the reading per run: every option's probability and each member's yes probability |
| `rescore.py`, `rescore.json` | The overall and per-set counts, with and without the additional responders, recomputed from the four files without a model call |
| `input_differences.py`, `input_differences.json` | The judged messages whose request would differ for a host that passes no attachments, no runs in progress or no description for the default member; no model call |

To run it again (this calls the model and needs `OPENROUTER_API_KEY`):

```bash
room-benchmark run --chats benchmark/solo-room/chats --labels benchmark/solo-room/labels/gold.jsonl --no-baselines \
    --judge decision:perplexity/pplx-decider-v1.2-20261016 \
    --decision-provider '{"zdr": true, "allow_fallbacks": false, "only": ["perplexity"]}' --save solo.json
```

### `ambient-full-2026-12-04/`

| File | What it is |
|---|---|
| `router.json` | The router with a decision model as the judge, one run on all 1,212 scenarios (eight parallel parts, merged). Each judged message carries every option's probability and the member's yes probability; no message text |
| `baselines.json` | "mention only" and "always default" on the same messages |
| `rescore.py`, `rescore.json` | The dataset's metrics for all scenarios and for the 1,012 outside our two samples, recomputed without a model call or the dataset |

## Not here

- **The authors' answers for the scored chats** (`benchmark/labels/author.jsonl`). They stay out of the repository
  until both labellers have finished, so that neither can see them.
- **The full Ambient dataset.** Only the two 100-scenario samples are kept; see
  [`../external/ambient/README.md`](../external/ambient/README.md) for the source.
- **API keys.** None of the files contains one.
