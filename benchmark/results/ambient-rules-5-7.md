# Rules 5 and 7 after the 23 November change: Social AI Ambient Bench

Run on 2026-11-23, one run per router. Same dataset, loader, model and settings as
[`ambient-outside-check.md`](ambient-outside-check.md) (Social AI Ambient Bench at revision `5efda0b2…`, the last 10
turns of each scenario scored, SiliconFlow `deepseek-ai/DeepSeek-V4.1-Flash` with thinking off).
"This commit" in this write-up is the code version `9d65b98`, a name from the development history before the first
public commit: see [Code versions](../runs/README.md#code-versions).

**Result in one line:** on 100 scenarios that were held out while the change was made, the router goes from a 10% to
a 71% scenario pass rate and from missing 27 of 32 replies to missing 6, level with elizaOS on pass rate and ahead of
it on missed replies. It still passes fewer scenarios than a router that never replies (74%), and on this data it
now asks the judge on every message, so the cost advantage over elizaOS is gone here.

## What changed

Before, rule 5 ("people talking") answered nobody and rule 7 ("new team") answered the default member, both with no
model. The outside check showed rule 5 settling 35 of 39 messages that needed a reply before the judge could see
them, and rule 7 replying to chatter in every room.

- **Rule 5** answers nobody only when structure shows the message is aimed at a person: it addresses a person by
  name (`@Tom`, `Tom, …`, `…, Tom?`), or it answers or continues an exchange in which one of two people addressed
  the other and it asks nothing itself. Everything else goes to the judge.
- **Rule 7** goes to the judge.
- **The judge prompt** names the message to classify ("the new message", shown last, with its sender), says the
  earlier messages are context only, says what "a person" means, and adds one line of context for rule 5, for
  rule 7, and when a person's name appears without addressing them.

## Two samples

| Sample | Scenarios | Scored turns | RESPOND turns | Used for |
|---|---|---|---|---|
| Development | positions `floor(i × 1212 / 100)` (the sample of the outside check) | 930 | 39 | Changing the rules and the prompt wording. Three versions were run on it. |
| Held out | the same positions `+ 6` (`convert --offset 6`), no scenario shared | 953 | 32 | Checking the result. Run twice, see below. |

The held-out sample is a split of the same dataset with the same labelling policy. It shows the change was not
fitted to the development scenarios. It is not a new outside check.

The held-out sample was run twice. The first run was on the commit before this one. A second review of that commit
then asked for changes that were not chosen from the held-out results (a bound on how far rule 5 looks back, name
edges, and prompt hardening: chat text can no longer close the data fence, display names are flattened, the line
about a name that only appears is worded as a possibility). The second run is on this commit, and its numbers are
the ones below. The two runs differ by one scenario (70 and 71 passed) and agree on every other figure in the table.

## Held-out sample (the numbers to quote)

| Router | Scenario pass rate | Macro F1 | FIR | MIR | Turn accuracy | Model calls / 100 msgs |
|---|---|---|---|---|---|---|
| participation-router + judge, **before** (`d03552f`) | 10% (10/100) | 44.3% | 24.3% | 84.4% | 73.7% | 0 |
| participation-router + judge, **after** | 71% (71/100) | 78.2% | 3.4% | 18.8% | 96.1% | 100 |
| participation-router (rules only), after | 74% (74/100) | 55.1% | 0.0% | 93.8% | 96.9% | 0 |
| elizaOS shouldRespond | 70% (70/100) | 72.3% | 2.9% | 43.8% | 95.7% | 100 |
| mention only (= never reply, bar two `@alfi` turns) | 74% (74/100) | 55.1% | 0.0% | 93.8% | 96.9% | 0 |
| always default | 0% (0/100) | 3.2% | 100.0% | 0.0% | 3.4% | 0 |

FIR = unwanted replies / turns that should be silent (921). MIR = missed replies / turns that need a reply (32). A
judge error counts as a wrong turn. Model calls are `model_calls / turns` from the saved runs (951 / 953).

In turns, after the change: 916 right, 29 unwanted replies, 6 missed replies, 2 judge errors (both on turns that
should be silent, so FIR is 3.4% with them and 3.1% counting only real replies). elizaOS: 912 right, 27 unwanted,
14 missed, no errors.

## Development sample (for the record, not to quote)

| Version | Scenario pass rate | Macro F1 | FIR | MIR | Judge calls / 100 msgs |
|---|---|---|---|---|---|
| Before (`d03552f`, from the outside check) | 9% | 44.0% | 23.6% | 89.7% | 0 |
| v1 (commit `48db3c2`): rule 5 nobody when a name appears anywhere; first wording | 63% | 71.8% | 7.4% | 15.4% | 64 |
| v2 (never committed): rule 5 nobody only on an address form; stricter wording | 66% | 65.2% | 2.9% | 66.7% | 100 |
| v3 (commit `8488be4`): the prompt names the message to classify | 67% | 72.8% | 4.4% | 35.9% | 100 |
| elizaOS (from the outside check) | 72% | 73.5% | 2.5% | 48.7% | 100 |

- v1 → v2: a review of v1 found that matching a name anywhere in the text silenced questions put to the room
  whenever the room had a person called Max, Grace, Will, May or Mark, or the message spoke about a person. v2 keeps
  only the address forms. In this dataset people are addressed as "Sarah I'll try this" with no comma, so almost
  nothing is settled by structure any more and the judge is asked on every turn.
- v2 → v3: the judge's reasons showed it was classifying the message before the new one ("Agree" got a reply, with
  the previous person's question as the reason). The prompt called the new message "the last message", next to a
  block headed "Recent messages". v3 names it and labels the earlier messages as context.
- v3 has 18 judge errors on the 930 turns, all on turns that should be silent. They count as wrong turns, so FIR is
  4.4% with them and 2.4% (21 / 891) counting only real replies. MIR has no errors in it. The saved run does not
  record why a call failed; the judge's limit is 3 seconds.
- This commit was not run on the development sample again.

## What it shows

1. **The two rules were the problem the outside check said they were.** With both handing over to the judge, missed
   replies fall from 84% to 19% and unwanted replies from 24% to 3% on scenarios the change never saw.
2. **Never replying still passes more scenarios.** 74% of the held-out scenarios need no reply in their scored
   turns, so one unwanted reply fails a scenario that silence would pass. The router now interrupts on 29 of 921
   silent turns. That is the number to bring down next.
3. **No cost advantage on this data.** Here the judge is asked on every message, the same as elizaOS. On our
   practice chats it is asked on 59 of 100 messages (55 before). How often structure settles a message in a real
   workspace depends on how people address each other there (an @-mention and a quote reply are settled for free; a
   bare first name is not), and is not known until the router runs on real chats.
4. **Practice chats did not regress.** Chats A–C, 29 messages, three runs each on 23 November with the same model:
   100% right and 100% stable on this commit; 96.6% right and 93% stable on `d03552f`. (The committed practice
   report of 19 November has 95.4% and 97% for `d03552f`; three runs of 29 messages move by a message or two.)
   Both runs are saved in `benchmark/runs/ambient-rules-5-7-2026-11-23/` as `practice-after.json` and
   `practice-before.json`.

## Caveats

- Every caveat of the outside check still applies: one AI member, the dataset's labels and not ours, no timestamps,
  no assistant replies in the data (so every room is a "new team" for all of its turns), mostly English.
- One run per router. With 32 RESPOND turns, one turn is 3.1 points of MIR, so 18.8% (6 of 32) is a rough figure:
  the same code family missed 14 of 39 on the development sample. Read the missed-reply rate as somewhere between
  the two, and the comparison with elizaOS on missed replies (6 against 14 of 32) as the firmer result.
- The development numbers were used to choose the wording and are not a clean measurement. The held-out run came
  out better than the development run, which selection cannot explain; that gap is noise between samples and runs.
- Known limit of rule 5: a name that is also an ordinary word still counts when it sits in an address position
  ("May, June and July: which month…", "Max: 10MB. What is the min?").

## Reproduce

From the repository root. The saved runs are in `benchmark/runs/ambient-rules-5-7-2026-11-23/`, so the held-out
table can be recomputed without calling a model:

```bash
E=benchmark/external/ambient/holdout; R=benchmark/runs/ambient-rules-5-7-2026-11-23
python -m participation_router.external.ambient metrics $R/holdout-{old,new,eliza}.json --labels $E/labels.jsonl
```

The commands that were run (they call the model). "This commit" in this write-up is `9d65b98`. It and `d03552f`
name versions from before the first public commit and cannot be checked out, so run from this repository the
commands use the current router: see [Code versions](../runs/README.md#code-versions).

```bash
# The held-out sample is already in $E. It was made from the dataset's data/test.jsonl with:
#   python -m participation_router.external.ambient convert test.jsonl $E --n 100 --last 10 --offset 6
export SILICONFLOW_API_KEY=...                       # your own key
H="--chats $E/chats --labels $E/labels.jsonl --runs 1"     # bash: zsh does not split $H
room-benchmark run $H --judge siliconflow --save holdout-new.json                     # made at 9d65b98
room-benchmark run $H --judge siliconflow --no-baselines --save holdout-old.json      # made at d03552f
room-benchmark run $H --no-baselines --oss elizaos --save holdout-eliza.json
python -m participation_router.external.ambient metrics holdout-{old,new,eliza}.json --labels $E/labels.jsonl
room-benchmark run --chats chats --labels benchmark/practice/labels.jsonl --judge siliconflow --runs 3 \
     --save practice-after.json
```

The development runs are saved in the same folder as `dev-v1.json`, `dev-v2.json` and `dev-v3.json` (v2 is a state
that was never committed, so it cannot be rerun), and the first held-out run as
`holdout-new-run1.json`.

SiliconFlow calls made for this change: about 5,600 (development runs 597 + 928 + 928; held-out runs 951 + 951 for
the router and 951 for elizaOS, and 0 for the router before the change; practice runs about 200; about 120
diagnostic judge calls). The Anthropic key was not used.
