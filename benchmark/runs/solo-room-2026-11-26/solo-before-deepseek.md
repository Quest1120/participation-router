# Room Benchmark — chats: benchmark/solo-room/chats · labels: benchmark/solo-room/labels/gold.jsonl

76 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 43% | 43.4% | 0% | 54% | 3% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| participation-router+judge (siliconflow) | 78% | 77.6% | 0% | 16% | 7% | 0% | 0% | 84 | 1519.17 / 2261.97 | 96% (3 runs) |
| mention + follow-up | 36% | 35.5% | 0% | 63% | 1% | 0% | 0% | 0 | 0.05 / 0.24 | 100% (1 run) |
| mention only | 36% | 35.5% | 0% | 63% | 1% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| always default | 18% | 18.4% | 30% | 0% | 51% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 26% | 26.3% | 30% | 0% | 43% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| ABT | 3 | 100% | 100% | 100% | 100% | 0% | 0% |
| ADR | 11 | 36% | 91% | 36% | 36% | 18% | 36% |
| COR | 7 | 57% | 86% | 29% | 29% | 0% | 14% |
| FUP | 13 | 0% | 54% | 0% | 0% | 8% | 31% |
| NOC | 4 | 75% | 75% | 75% | 75% | 25% | 0% |
| NOI | 13 | 100% | 100% | 100% | 100% | 0% | 0% |
| OPN | 11 | 18% | 36% | 18% | 18% | 82% | 36% |
| WHI | 10 | 0% | 90% | 0% | 0% | 10% | 40% |
| WIP | 4 | 100% | 100% | 0% | 0% | 0% | 75% |

## Where another router beats ours (participation-router+judge (siliconflow))

- **OPN**: always default 82% vs participation-router+judge (siliconflow) 36%

