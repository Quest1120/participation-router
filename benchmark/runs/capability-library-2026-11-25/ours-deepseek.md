# Room Benchmark — chats: benchmark/capability-library/chats · labels: benchmark/capability-library/labels/gold.jsonl

126 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 59% | 58.7% | 1% | 40% | 0% | 0% | 0% | 0 | 0.02 / 1.86 | 100% (1 run) |
| participation-router+judge (siliconflow) | 90% | 89.7% | 3% | 4% | 3% | 0% | 0% | 75 | 1476.21 / 1877.33 | 97% (3 runs) |
| mention + follow-up | 52% | 51.6% | 1% | 48% | 0% | 0% | 0% | 0 | 0.09 / 0.24 | 100% (1 run) |
| mention only | 52% | 52.4% | 0% | 48% | 0% | 0% | 0% | 0 | 0.03 / 0.10 | 100% (1 run) |
| always default | 18% | 18.3% | 44% | 0% | 37% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 15% | 15.1% | 44% | 0% | 40% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| ABT | 6 | 100% | 100% | 100% | 100% | 0% | 0% |
| ADR | 21 | 48% | 86% | 48% | 48% | 29% | 14% |
| COR | 5 | 80% | 60% | 80% | 100% | 0% | 0% |
| FUP | 19 | 16% | 74% | 16% | 16% | 26% | 42% |
| NOC | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| NOI | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| OPN | 16 | 25% | 88% | 25% | 25% | 75% | 12% |
| PER | 15 | 100% | 100% | 100% | 100% | 0% | 0% |
| TLK | 13 | 100% | 100% | 100% | 100% | 0% | 0% |
| WHI | 11 | 0% | 91% | 0% | 0% | 0% | 36% |
| WIP | 10 | 90% | 100% | 0% | 0% | 0% | 20% |

## Where another router beats ours (participation-router+judge (siliconflow))

- **COR**: mention + follow-up 80% vs participation-router+judge (siliconflow) 60%
- **COR**: mention only 100% vs participation-router+judge (siliconflow) 60%

