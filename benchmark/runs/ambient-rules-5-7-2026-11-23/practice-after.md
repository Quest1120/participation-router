# Room Benchmark — chats: chats · labels: benchmark/practice/labels.jsonl

29 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 76% | 75.9% | 0% | 24% | 0% | 0% | 0% | 0 | 0.02 / 3.30 | 100% (1 run) |
| participation-router+judge (siliconflow) | 100% | 100.0% | 0% | 0% | 0% | 0% | 0% | 59 | 983.97 / 2323.75 | 100% (3 runs) |
| mention + follow-up | 69% | 69.0% | 0% | 31% | 0% | 0% | 0% | 0 | 0.06 / 0.15 | 100% (1 run) |
| mention only | 66% | 65.5% | 0% | 34% | 0% | 0% | 0% | 0 | 0.03 / 0.07 | 100% (1 run) |
| always default | 24% | 24.1% | 52% | 0% | 24% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 31% | 31.0% | 52% | 0% | 17% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| ADR | 7 | 100% | 100% | 71% | 71% | 29% | 57% |
| FUP | 2 | 0% | 100% | 50% | 0% | 50% | 50% |
| NOC | 1 | 100% | 100% | 100% | 100% | 0% | 0% |
| NOI | 3 | 100% | 100% | 100% | 100% | 0% | 0% |
| OPN | 5 | 20% | 100% | 20% | 20% | 80% | 80% |
| PER | 4 | 100% | 100% | 100% | 100% | 0% | 0% |
| TLK | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| WHI | 1 | 0% | 100% | 0% | 0% | 0% | 0% |
| WIP | 1 | 100% | 100% | 0% | 0% | 0% | 0% |

## Where another router beats ours (participation-router+judge (siliconflow))

- none

