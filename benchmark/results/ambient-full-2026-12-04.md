# The full Social AI Ambient Bench, with a decision model as the judge

Run on 2026-12-04, one run. All 1,212 scenarios of
[Social AI Ambient Bench](https://huggingface.co/datasets/text-ai/social-ai-ambient-bench) (Text.ai, revision
`5efda0b2…`), every turn scored: 16,222 turns, of which 429 need a reply. The earlier write-ups
([`ambient-outside-check.md`](ambient-outside-check.md), [`ambient-rules-5-7.md`](ambient-rules-5-7.md)) used
100-scenario samples, only the last 10 turns of each, and an LLM judge, so their numbers are not on this scale.

**Result in one line:** the router passes 77.6% of the scenarios with a macro F1 of 80.0%. It rarely interrupts
(1.3% of the turns that should be silent) and misses about a third of the replies it should give (35.2%).

## Result

| Router | Scenario pass rate | Macro F1 | FIR | MIR | Turn accuracy |
|---|---|---|---|---|---|
| participation-router + decision model | 77.6% (941/1212) | 80.0% | 1.3% | 35.2% | 97.8% |
| mention only | 72.4% (878/1212) | 54.2% | 0.0% | 94.9% | 97.5% |
| never reply | 71.6% (868/1212) | 49.3% | 0.0% | 100.0% | 97.4% |
| always reply | 0.0% (0/1212) | 2.6% | 100.0% | 0.0% | 2.6% |

A scenario passes when every one of its turns is decided right. FIR = unwanted replies / turns that should be silent
(15,793). MIR = missed replies / turns that need a reply (429). In turns: 278 replies given where one was needed, 151
missed, 203 unwanted, and one call that timed out. The timeout was on a turn that should be silent; it counts as a
wrong turn and is in the FIR.

**Scenarios outside our two samples.** 200 of the scenarios are in the samples the rules were developed with. On the
other 1,012 the result is the same: 77.8% pass rate (787/1012), 79.5% macro F1, 1.3% FIR, 36.1% MIR.

## Next to the dataset's published models

The dataset card lists nine models, run by its authors on 8 June 2026 on the same scenarios with the same metrics:

| | Scenario pass rate | Macro F1 | FIR | MIR |
|---|---|---|---|---|
| participation-router + decision model | 77.6% | 80.0% | 1.3% | 35.2% |
| Claude Opus 4.6 | 67.4% | 71.1% | 4.5% | 25.6% |
| Gemini 3.1 Pro Preview | 63.6% | 68.9% | 3.3% | 46.7% |
| GPT-5.5 | 63.6% | 70.9% | 4.1% | 30.8% |
| Claude Opus 4.7 | 63.2% | 69.0% | 4.8% | 32.0% |
| GPT-4o | 62.5% | 72.2% | 4.7% | 19.1% |
| Gemini 3 Flash Preview | 50.2% | 67.5% | 7.4% | 12.9% |
| Gemini 3.1 Flash Lite | 49.4% | 60.5% | 4.8% | 64.2% |
| Gemini 2.5 Flash | 47.1% | 66.8% | 6.5% | 25.4% |
| GPT-5.4 Mini | 3.3% | 46.1% | 34.1% | 10.2% |

**This is not a like-for-like comparison of models.** The card's rows are a bare model with one four-sentence prompt,
which its authors call naive. Ours is a pipeline built for this question around a different model. A better prompt
would likely move the card's rows. The table shows where the router stands on the dataset's own scale, not that its
judge is a better model than these.

## How to read it

1. **The gain is in staying quiet.** One unwanted reply fails a scenario, and 868 of the 1,212 scenarios need no
   reply at all. The router passes 805 of those 868.
2. **Missed replies are the weak side.** Of the 344 scenarios that do need a reply, it gets every turn right in 136.
   Seven of the nine models on the card miss fewer replies.
3. **The pass rate flatters silence.** Never replying passes 71.6%, more than any model on the card. Macro F1 does
   not reward that (49.3% for never replying), so read the two together.
4. **The rules do almost nothing here.** They settle 35 of the 16,222 turns; the decision model is asked about the
   other 16,187. People in this data rarely @-mention and never quote, so there is no saving in model calls.

## Caveats

- One run, one decision model, one provider.
- One AI member per room, so this tests whether to reply and says nothing about which member should.
- The data has no timestamps (the loader puts one minute between turns) and no assistant replies, and is mostly
  English. The labels are the dataset's, not ours.
- The median decision took 0.39 s and the 95th percentile 0.46 s, from one machine on one night.
- The run was made with code version `7e579f1`, from before the first public commit
  ([Code versions](../runs/README.md#code-versions)). The first public commit builds the same 16,187 decision requests,
  byte for byte, and the rules settle the same 35 turns.

## Reproduce

The saved run is in [`../runs/ambient-full-2026-12-04/`](../runs/ambient-full-2026-12-04/). To recompute our numbers
without a model call or the dataset, from the repository root:

```bash
python benchmark/runs/ambient-full-2026-12-04/rescore.py
```

To run it again (this calls the model about 16,200 times and needs `OPENROUTER_API_KEY`), download `data/test.jsonl`
from the dataset page and keep it, and the converted files, out of training corpora:

```bash
python -m participation_router.external.ambient convert test.jsonl ambient-full --n 1212
room-benchmark run --chats ambient-full/chats --labels ambient-full/labels.jsonl --runs 1 \
    --judge decision:perplexity/pplx-decider-v1.2-20261016 \
    --decision-provider '{"zdr": true, "allow_fallbacks": false, "only": ["perplexity"]}' --save out.json
python -m participation_router.external.ambient metrics out.json --labels ambient-full/labels.jsonl
```

The saved run was made in eight parallel parts and merged into one file.
