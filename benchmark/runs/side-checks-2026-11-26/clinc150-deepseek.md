# Room Benchmark — chats: benchmark/external/clinc150/chats · labels: benchmark/external/clinc150/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 0% | 0.0% | 0% | 100% | 0% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| participation-router+judge (siliconflow) | 75% | 74.6% | 0% | 14% | 11% | 0% | 0% | 100 | 1629.25 / 2192.49 | 100% (1 run) |
| mention + follow-up | 0% | 0.0% | 0% | 100% | 0% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| mention only | 0% | 0.0% | 0% | 100% | 0% | 0% | 0% | 0 | 0.00 / 0.01 | 100% (1 run) |
| always default | 36% | 36.0% | 0% | 0% | 64% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 36% | 36.0% | 0% | 0% | 64% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| auto_and_commute | 40 | 0% | 85% | 0% | 0% | 0% | 0% |
| banking | 40 | 0% | 95% | 0% | 0% | 0% | 0% |
| credit_cards | 40 | 0% | 100% | 0% | 0% | 0% | 0% |
| home | 40 | 0% | 95% | 0% | 0% | 0% | 0% |
| kitchen_and_dining | 40 | 0% | 92% | 0% | 0% | 0% | 0% |
| meta | 40 | 0% | 48% | 0% | 0% | 100% | 100% |
| oos | 100 | 0% | 31% | 0% | 0% | 100% | 100% |
| small_talk | 40 | 0% | 78% | 0% | 0% | 100% | 100% |
| travel | 40 | 0% | 78% | 0% | 0% | 0% | 0% |
| utility | 40 | 0% | 95% | 0% | 0% | 0% | 0% |
| work | 40 | 0% | 90% | 0% | 0% | 0% | 0% |

## Where another router beats ours (participation-router+judge (siliconflow))

- **meta**: always default 100% vs participation-router+judge (siliconflow) 48%
- **meta**: round robin 100% vs participation-router+judge (siliconflow) 48%
- **oos**: always default 100% vs participation-router+judge (siliconflow) 31%
- **oos**: round robin 100% vs participation-router+judge (siliconflow) 31%
- **small_talk**: always default 100% vs participation-router+judge (siliconflow) 78%
- **small_talk**: round robin 100% vs participation-router+judge (siliconflow) 78%

