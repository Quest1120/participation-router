# Room Benchmark — chats: benchmark/external/when2speak/chats · labels: benchmark/external/when2speak/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 85% | 85.2% | 0% | 15% | 0% | 0% | 0% | 0 | 0.06 / 0.11 | 100% (1 run) |
| participation-router+judge (siliconflow) | 84% | 83.6% | 7% | 8% | 0% | 0% | 1% | 100 | 1629.56 / 2240.66 | 100% (1 run) |
| mention + follow-up | 85% | 85.2% | 0% | 15% | 0% | 0% | 0% | 0 | 0.09 / 0.19 | 100% (1 run) |
| mention only | 85% | 85.2% | 0% | 15% | 0% | 0% | 0% | 0 | 0.07 / 0.11 | 100% (1 run) |
| always default | 15% | 14.8% | 85% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 15% | 14.8% | 85% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| named | 32 | 50% | 75% | 50% | 50% | 50% | 50% |
| named_earlier | 78 | 99% | 92% | 99% | 99% | 1% | 1% |
| not_named | 390 | 85% | 83% | 85% | 85% | 15% | 15% |

## Where another router beats ours (participation-router (rules only))

- none

