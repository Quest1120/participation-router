# Capability-library cases

126 scored messages in five group chats, written on 25 November 2026 as a second development set next to the
practice chats and the Ambient samples:

- A list of collaboration patterns for a shared work chat, grouped by capability (who picks up a request, delegation,
  parallel and sequential work, hand-offs, approvals, blockers, reminders, memory). The multi-agent and human
  collaboration patterns are covered one by one; the other groups supply requests that name nobody.
- Six cases for a sales team's chat: a request with an attachment and no mention, a follow-up from someone who did
  not ask, two members that could both answer, and people talking among themselves.

These are **development cases, not an exam**. Nothing here is customer data: the chats are invented, with invented
names.

| Chat | Language | Room | What it covers |
|---|---|---|---|
| `cap_agents` | English | 3 people, 8 AI members | Agent collaboration: selection, delegation with and without @, parallel, sequential, relay, handoff, consolidation, verification |
| `cap_humans` | English | 4 people, 3 AI members | Human collaboration: assignment, cross-department work, clarification, approval, blockers, reassignment |
| `cap_sales` | English | 4 people, 4 AI members | The six sales-chat cases |
| `cap_zh` | Chinese | 4 people, 4 AI members | Requests that name nobody, in a trading company's work group |
| `cap_mixed` | Chinese and English | 3 people, 4 AI members | Reminders, memory, compound requests |

The format is the one in [`../README.md`](../README.md).

## How the answers were made

1. One model session per chat wrote the chat and its own answers (`labels/author.jsonl`), without reading the
   router's code.
2. Three more sessions labelled each chat blind: each saw only the room, the messages and the labelling rules
   (`labels/labeller1.jsonl` to `labeller3.jsonl`).
3. `labels/gold.jsonl` is the majority answer: 123 messages where all three agree, 3 where two agree, none left open.
   The author's answer differs from gold on 2 messages (`cap_mixed` m02 and m41).

**Read the numbers with this in mind:** the author, the labellers and the Opus judge are all Claude. Three sessions
of one model agreeing is weaker evidence than two people agreeing, and a judge from the same family is likely to
agree with them more than another model would. Human labels on the scored chats remain the real test.

The labellers marked these messages as arguable; they are scored, but a miss on them says little:
`cap_agents` m06, m18, m28, m41 · `cap_humans` m07, m17, m21, m34 · `cap_sales` m08, m29, m32 ·
`cap_zh` m09, m23, m34, m40 · `cap_mixed` m02, m37, m40, m41.

### The labellers could read ahead, so the labels were rechecked

An outside review pointed out that step 2 was not blind in one respect. The chats are written with an AI reply
wherever the author's answer says one is due, and each labeller was given the whole chat. Ignoring the message
and answering "whichever AI members speak before the next person message" reproduces 119 of the 126 gold answers,
including all 56 "nobody". That does not show the labellers used it, but nothing stopped them.

On 26 November every chat was labelled three more times through [`../tools/reveal.py`](../tools/reveal.py), which
shows a chat only up to the message being labelled and records the answer before showing anything further. These
sessions were Claude Sonnet 5.5, a different model from the first three (`labels/sequential1.jsonl` to
`sequential3.jsonl`; majority in `labels/gold-sequential.jsonl`: 118 unanimous, 8 by two of three, none open).

| | Messages |
|---|---|
| Same answer as `gold.jsonl` | 121 of 126 |
| Same kind, a different list of acceptable members (`cap_humans` m07, `cap_sales` m08 and m29) | 3 |
| Reply against nobody (`cap_humans` m34 now Captain, `cap_mixed` m37 now nobody) | 2 |

Both reply-against-nobody messages were already on the arguable list. So hiding what follows, and changing the
labelling model, moves 5 answers and reverses 2. `gold.jsonl` stays the reference; scores against the sequential
answers are given next to it below. The same hole exists in the sheet the human labellers of the scored chats
get (`room-benchmark sheet` lists every message in order, AI replies included), and that one is still open.

## Runs

Saved in [`../runs/capability-library-2026-11-25/`](../runs/capability-library-2026-11-25/), code `8a0ef85`
(rules 5 and 7 changed; [what these codes name](../runs/README.md#code-versions)). The DeepSeek judge ran three times; everything else once. The two Microsoft
and two Aurelio rows were added on 26 November, code `139b31c` (its router and adapter code is that of `8a0ef85`),
with agent-framework-core 1.26.0 (agent-framework-orchestrations 1.4.2, agent-framework-openai 1.18.2) and
semantic-router 1.1.2 as `adapters/` pins them. The saved Microsoft runs record which messages errored (18 as
shipped, 12 with the nobody seat) but not why; no saved file shows the cause of the errors.

| Router | Right | Missed reply | Unwanted reply | Wrong responder | Model calls / 100 msgs | Decision p50 / p95 |
|---|---|---|---|---|---|---|
| participation-router + judge (Claude Opus 5.5) | 96.0% (121/126) | 2% | 2% | 1% | 75 | 1.0 s / 2.5 s |
| participation-router + judge (DeepSeek-V4.1-Flash) | 89.7% (113/126 in each of 3 runs) | 4% | 3% | 3% | 75 | 1.5 s / 1.9 s |
| elizaOS shouldRespond (DeepSeek-V4.1-Flash) | 75.4% | 0% | 10% | 0% (pile-on 14%) | 448 | 2.3 s / 4.0 s |
| Microsoft Agent Framework group chat + nobody seat (DeepSeek-V4.1-Flash) | 67.5% | 8% | 13% | 2% (error 10%) | 100 | 1.6 s / 2.7 s |
| Microsoft Agent Framework group chat, as shipped (DeepSeek-V4.1-Flash) | 53.2% | 2% | 26% | 5% (error 14%) | 100 | 1.6 s / 2.6 s |
| Aurelio Semantic Router + nobody seat (Qwen3 embeddings) | 35.7% | 9% | 35% | 21% | 103 | 0.5 s / 0.6 s |
| Aurelio Semantic Router, as shipped (Qwen3 embeddings) | 28.6% | 0% | 44% | 28% | 103 | 0.5 s / 1.0 s |
| participation-router, rules only | 58.7% | 40% | 1% | 0% | 0 | under 3 ms |
| mention + follow-up | 51.6% | 48% | 1% | 0% | 0 | |
| mention only | 52.4% | 48% | 0% | 0% | 0 | |
| always default | 18.3% | 0% | 44% | 37% | 0 | |

Against the sequential answers (`labels/gold-sequential.jsonl`) the same saved runs score: DeepSeek judge 92.1%,
Opus judge 96.0%, elizaOS 76.2%, Microsoft Agent Framework 67.5% with the nobody seat and 52.4% as shipped, Aurelio
36.5% and 29.4%, rules only 58.7%. The order does not change.

The rules alone reach 59% here, so most of the result comes from the judge. The DeepSeek judge is the cheap default; it is 6
points below Opus.

On the 26 messages of the Sales room (`cap_sales`): DeepSeek judge 24, 24 and 25 right; elizaOS 19; Microsoft 20
with the nobody seat and 13 as shipped; Aurelio 9 and 7.

On the 56 messages that cover the multi-agent and human collaboration patterns, the router with the Opus judge is right on 54 and the rules alone on 37.

**Opus judge, five misses:** two stop messages it answered (`cap_agents` m41, `cap_zh` m40), two requests it left
unanswered (`cap_mixed` m37, m41) and one message that asks two members where it picked one (`cap_zh` m35). Four of
the five are on the arguable list above.

**DeepSeek judge:** 111 messages right in all three runs, 15 wrong at least once, 11 of them wrong in all three.
It repeats the five Opus misses and adds:

- wrong member, all three runs: `cap_agents` m28 (handoff to Designer, picked Captain), `cap_humans` m07
  (follow-up for Designer, picked Captain);
- answered when nobody should, all three runs: `cap_agents` m37, `cap_humans` m34;
- left unanswered, all three runs: `cap_humans` m30 (reassignment), `cap_sales` m23 (data cleaning, no name given);
- unstable: `cap_agents` m33, `cap_sales` m10, `cap_mixed` m22 and m40.

Eight of the 15 are on the arguable list. By chat, right out of scored (three runs): `cap_agents` 20/21/20 of 24,
`cap_humans` 21/21/21 of 24, `cap_sales` 24/24/25 of 26, `cap_zh` 24/24/24 of 26, `cap_mixed` 24/23/23 of 26.

**Timing caveat for the DeepSeek and elizaOS rows.** On 25 November this machine could not complete a TLS
handshake with `api.siliconflow.com` when the hello carried that server name (the reply was garbage bytes); the
same servers answered normally for the name `siliconflow.com`, with a valid `*.siliconflow.com` certificate. Those
two runs therefore went through a small loopback forwarder that opens one fresh connection per call. Decisions are
unaffected; the times include that extra hop and are an upper bound.

## Run it

```
room-benchmark run --chats benchmark/capability-library/chats \
  --labels benchmark/capability-library/labels/gold.jsonl --judge siliconflow --runs 3
```
