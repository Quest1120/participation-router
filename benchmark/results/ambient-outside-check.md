# Outside check: Social AI Ambient Bench

> **Measured at commit `d03552f`, before the 23 November change to rules 5 and 7.** That change was developed on
> this same 100-scenario sample, so the sample is no longer an outside check for the current router. Later numbers
> are in `ambient-rules-5-7.md`.

Run on 2026-11-19. 11 routers × 930 scored turns (100 scenarios, the last 10 turns of each), one run each. This
checks whether "nobody" decisions hold up on group chats **we did not write**, labelled by someone else.

**Result in one line:** on these chats our router does badly. It makes unwanted replies on 23% of turns and misses
35 of the 39 turns that need a reply, and the judge never runs. Two structural rules cause this (see "What it
shows"): rule 7 ("new team") fires in every scenario, and rule 5 ("people talking") silences questions put to the
room. elizaOS is the only router clearly ahead of "never reply", and only by a little.

## The dataset

- **Social AI Ambient Bench**, Text.ai (makers of the Alfi group-chat app; the card gives an evaluation date of 2026-06-08):
  [huggingface.co/datasets/text-ai/social-ai-ambient-bench](https://huggingface.co/datasets/text-ai/social-ai-ambient-bench),
  revision `5efda0b267d6bd5ecae74cbe1141a66f64495661`, `data/test.jsonl` sha256 `44d477ab…8a0056b56caca74058f66cd1`.
- 1,212 group-chat scenarios, 16,222 person turns. Every turn is labelled RESPOND (the assistant "alfi" should
  speak) or SILENT; 429 turns (2.6%) are RESPOND, and 344 scenarios (28.4%) contain at least one. Speakers are 8
  fixed pseudonyms. The data holds no assistant replies and no timestamps. Labels come from LLM labelling plus human
  verification (dataset card).
- **Licence: Apache-2.0** (the card's metadata and the `LICENSE` file in the repo). That allows evaluating on it.
  The 100-scenario sample used here is in `benchmark/external/ambient/dev/` (it was kept outside the repository
  when this was written); the full dataset is not copied here.
- Languages: mostly English, plus some code-switching (Arabic, Spanish, French, Hindi, Korean, Tagalog,
  Portuguese). No Chinese.

## Sample and mapping

Loader: `src/participation_router/external/ambient.py` (tests: `tests/test_ambient_loader.py`).

- **Sample (no seed):** sort the scenarios by id and keep the ones at positions `floor(i × 1212 / 100)`,
  i = 0..99, so every ~12th scenario. That gives 100 scenarios and 1,322 turns. 32 of the 100 contain a RESPOND
  turn (the full set: 28.4%).
- **Only the last 10 turns of each scenario are scored (N = 10)**. The earlier turns stay in the chat as history.
  Why: the budget estimate for every turn was ≈ 6,800 SiliconFlow calls (elizaOS 1,321 + MAF 2 × 1,322 +
  Aurelio 2 × (1,322 + 100) + judge 0), which is over the ~6,000 cap. With N = 10 it was ≈ 4,850, and N = 10
  still keeps **all 39 RESPOND turns** of the sample. That leaves 930 scored turns: 39 RESPOND, 891 SILENT.
- **Room:** people = the scenario's speakers. There is **one** AI member, the dataset's assistant: name `alfi`,
  handle `alfi`, description "the group chat's AI assistant" (a neutral default, since the data has none), and it
  is the default member.
- **Messages:** every turn in order, as a person message (`t<turn_index>`). The data has no times, so
  `ts` = a fixed start + 1 minute per turn, a steady live chat. No assistant messages are added, which matches the
  dataset's own harness (its history holds only the person turns).
- **Labels:** RESPOND → `{"kind": "one_of", "members": ["alfi"]}`. SILENT → `nobody`. The situation column holds
  the dataset's `category`.

## Results (our five outcomes)

`room-benchmark run … --runs 1 --save` (three environments) merged with `room-benchmark merge`. Models are the same
as in the practice runs: SiliconFlow `deepseek-ai/DeepSeek-V4.1-Flash` (thinking off) for every LLM router, and
`Qwen/Qwen3-Embedding-0.6B` for Aurelio. The Anthropic key was not used.

| Router | Right | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) |
|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 74% | 23% | 4% | 0% | 0% | 0% | 0 | 0.00 / 0.01 |
| participation-router + judge (siliconflow) | 74% | 23% | 4% | 0% | 0% | 0% | 0 | 0.00 / 0.01 |
| elizaOS shouldRespond | 96% | 2% | 2% | 0% | 0% | 0% | 100 | 1698 / 2214 |
| Microsoft Agent Framework group chat (as shipped) | 16% | 76% | 0% | 0% | 0% | 7% | 100 | 1842 / 2528 |
| Microsoft Agent Framework group chat + nobody seat | 65% | 29% | 1% | 0% | 0% | 5% | 100 | 1809 / 2497 |
| Aurelio Semantic Router (as shipped) | 4% | 96% | 0% | 0% | 0% | 0% | 111 | 333 / 1101 |
| Aurelio Semantic Router + nobody seat | 56% | 43% | 2% | 0% | 0% | 0% | 111 | 333 / 1167 |
| mention + follow-up | 96% | 0% | 4% | 0% | 0% | 0% | 0 | 0.02 / 0.04 |
| mention only | 96% | 0% | 4% | 0% | 0% | 0% | 0 | 0.00 / 0.01 |
| always default | 4% | 96% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 |
| round robin | 4% | 96% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 |

With 96% of scored turns SILENT, "Right" mostly rewards staying quiet: a router that never replies would score
95.8%. The dataset's own metric below separates the routers better.

## The dataset's own metric

The **Scenario Pass Rate** is the dataset's headline metric (dataset card "Metrics", and `evaluate.py`, read but not
run): a scenario passes only if *every* scored turn is right. The card's other metrics are Macro F1 (mean of the
RESPOND and SILENT F1 scores), FIR = FP / (FP + TN) (unwanted interruptions) and MIR = FN / (FN + TP) (missed
replies). They are computed by `python -m participation_router.external.ambient metrics <saved runs> --labels …`.
RESPOND means the router chose at least one AI member. A router error counts as a wrong turn: the dataset's harness
has no error outcome, and either way the scenario fails.

| Router | Scenario pass rate | Macro F1 | FIR | MIR | Turn accuracy |
|---|---|---|---|---|---|
| participation-router (rules only) | 9% (9/100) | 44.0% | 23.6% | 89.7% | 73.7% |
| participation-router + judge (siliconflow) | 9% (9/100) | 44.0% | 23.6% | 89.7% | 73.7% |
| elizaOS shouldRespond | **72% (72/100)** | **73.5%** | 2.5% | 48.7% | 95.6% |
| Microsoft Agent Framework group chat (as shipped) | 0% (0/100) | 15.8% | 87.0% | 5.1% | 16.5% |
| Microsoft Agent Framework group chat + nobody seat | 10% (10/100) | 46.3% | 35.4% | 28.2% | 64.9% |
| Aurelio Semantic Router (as shipped) | 0% (0/100) | 4.0% | 100.0% | 0.0% | 4.2% |
| Aurelio Semantic Router + nobody seat | 3% (3/100) | 40.6% | 44.4% | 38.5% | 55.8% |
| mention + follow-up | 69% (69/100) | 51.5% | 0.0% | 97.4% | 95.9% |
| mention only | 69% (69/100) | 51.5% | 0.0% | 97.4% | 95.9% |
| always default | 0% (0/100) | 4.0% | 100.0% | 0.0% | 4.2% |
| round robin | 0% (0/100) | 4.0% | 100.0% | 0.0% | 4.2% |
| *diagnostic:* our rules only, rule 7 off | 69% (69/100) | 51.5% | 0.0% | 97.4% | 95.9% |
| *diagnostic:* our router + judge, rule 7 off | 68% (68/100) | 51.3% | 0.2% | 97.4% | 95.7% |

How to read it: 68 of the 100 sampled scenarios have no RESPOND turn among their scored turns, so **"never reply"
passes 68%**. mention-only gets 69% from the one `@alfi` turn. For comparison, the dataset's leaderboard (all
1,212 scenarios, every turn, a 4-sentence prompt) ranges from 47% to 67% for frontier models, with GPT-5.4 Mini an
outlier at 3%. Our numbers score only the last 10 turns, so they are not on the same scale: dropping earlier
all-SILENT turns makes passing easier.

## What it shows

1. **Our router's rules do not transfer to this data. That is the main finding, and it cuts against us.** By rule,
   on the 930 scored turns:

   | Decided by | Dataset says RESPOND | Dataset says SILENT |
   |---|---|---|
   | rule 1 (@alfi) | 1 right | 0 |
   | rule 5 (people talking to each other → nobody) | 35 missed | 681 right |
   | rule 7 (new team → default answers) | 3 right | 210 unwanted |
   | judge | 0 | 0 |

   - **Rule 7 fires in every scenario.** The data holds no assistant replies, so every room looks like a "new team
     whose AI has never spoken", and the default member answers whenever rule 5 does not apply (the first turn,
     or one person writing twice in a row). That causes all of the 23% unwanted replies. Part of this comes from the
     mapping (a real room would contain alfi's earlier replies), but the rule's trigger really is that broad.
   - **Rule 5 silences questions put to the room.** In a live group chat, "can someone find a campground 2 hrs from
     us" nearly always follows another person's message within 3 minutes. Rule 5 calls that "people talking to each
     other" and settles it as nobody before the judge can see it. 35 of the 39 RESPOND turns end there. The
     practice and scored chats expect a different behaviour (the assistant takes an open request to the room only
     when it is clearly aimed at it), so this partly reflects a difference in labelling policy (see caveats). Still,
     on someone else's chats, rule 5 makes the judge unreachable for exactly the messages it exists for.
   - **The judge made 0 calls**, because no turn reached rule 6 or 8. So "+ judge" equals "rules only" here.
2. **Diagnostic (not a router we ship):** with rule 7 switched off (the signals told that the room has had an AI
   reply), the router stops interrupting (FIR 0.2%, and one of those two false interruptions is a judge error) and passes 68%. That is exactly the "never reply" level: it
   still misses 38 of 39 RESPOND turns, because rule 5 settles them first. The judge then runs on 214 turns
   (23 / 100) and adds nothing. Both rules would need rethinking before this router can serve an "ambient"
   assistant that speaks up without being addressed. The script that made this run is not part of the repo; its
   saved output is `benchmark/runs/ambient-2026-11-19/d.json`.
3. **elizaOS is the only router clearly above "never reply"** (72% pass, Macro F1 73.5%, FIR 2.5%). It catches 20
   of the 39 RESPOND turns, at one model call per turn. This matches the practice result: an LLM asked "should
   this agent respond?" on every message is cautious and fairly accurate, but costly.
4. **Microsoft Agent Framework and Aurelio interrupt constantly.** As shipped, both pick a speaker for nearly every
   turn (76–96% unwanted). A "nobody" seat helps (MAF 65% right, Aurelio 56%) but still interrupts on 29–43% of
   turns. MAF also had 5–7% errors, counted as errors, not as right: 100 of the 115 are the orchestrator naming a
   *human* participant as the next speaker (another way of failing to stay silent), and 15 return no next_speaker. This is the same
   architectural limit seen on the practice chats.
5. **"Nobody" decisions:** rule 5's nobody holds up well here (681 of 716 such turns are right), but at the price of
   35 missed replies. The failures on our side come from a structural rule *speaking* (rule 7), not from wrong
   silences.

## Caveats

- **One AI member only.** Wrong responder and pile-on cannot happen, so this checks only the speak/stay-silent
  half of the Room Benchmark, not who should speak.
- **Their labels, not ours.** The dataset expects an *ambient* assistant that volunteers facts, corrections and
  suggestions without being asked (about 92% of its RESPOND turns do not name the AI). Our labelling guide
  (`benchmark/LABELLING.zh.md`) is more conservative. A miss here is not necessarily wrong by our rules, but the
  rule-7 interruptions are wrong by either rulebook.
- **No timestamps and no assistant replies in the data.** We used 1 minute per turn. Rules 5, 6 and 7 depend on
  times and on the AI's earlier replies, so they behave differently than they would in a real room. A different
  gap would change rule 5's coverage. We did not tune it.
- **Mostly English** with some code-switching into seven other languages, and no Chinese. The Chinese-language part
  of our design is untested here.
- **Sample and truncation.** 100 of 1,212 scenarios, and only the last 10 turns of each are scored (all RESPOND
  turns of the sample are kept). With 39 RESPOND turns, one turn is 2.6 points of MIR. One run per router, so the
  stability of the LLM routers is not measured.
- **Not on the leaderboard's scale.** Their leaderboard scores every turn of all 1,212 scenarios with one prompt to a
  bare model; ours scores routers through adapters on the last 10 turns.

## Reproduce

From the repository root. The saved runs are in `benchmark/runs/ambient-2026-11-19/`, so the tables can be
recomputed without calling a model:

```bash
E=benchmark/external/ambient/dev; R=benchmark/runs/ambient-2026-11-19
room-benchmark merge $R/{a,b,c}.json --labels $E/labels.jsonl
python -m participation_router.external.ambient metrics $R/{a,b,c,d}.json --labels $E/labels.jsonl
```

The commands that were run (they call the model). `d03552f` names a version from before the first public commit
and cannot be checked out, so run from this repository they use the current router, not the one measured here: see
[Code versions](../runs/README.md#code-versions).

```bash
# The sample is already in $E. It was made from the dataset's data/test.jsonl at revision 5efda0b2… with:
#   python -m participation_router.external.ambient convert test.jsonl $E --n 100 --last 10
export SILICONFLOW_API_KEY=...                       # your own key
C="--chats $E/chats --labels $E/labels.jsonl --runs 1"     # bash: zsh does not split $C
room-benchmark run $C --judge siliconflow --oss elizaos --save a.json
room-benchmark run $C --no-baselines --oss maf --save b.json
room-benchmark run $C --no-baselines --oss aurelio --save c.json      # in the Aurelio environment (openai<3)
room-benchmark merge a.json b.json c.json --labels $E/labels.jsonl
python -m participation_router.external.ambient metrics a.json b.json c.json --labels $E/labels.jsonl
```

SiliconFlow calls made: about 930 (elizaOS) + 1,860 (MAF) + 2,060 (Aurelio embeddings) + 214 (the diagnostic's
judge) ≈ 5,060. The judge in the main run made 0.
