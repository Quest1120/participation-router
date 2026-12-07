# Room Benchmark — chats: benchmark/external/clinc150/chats · labels: benchmark/external/clinc150/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| Microsoft Agent Framework group chat (as shipped) | 74% | 74.2% | 0% | 9% | 14% | 0% | 3% | 100 | 1773.85 / 2524.07 | 100% (1 run) |
| Microsoft Agent Framework group chat + nobody seat | 69% | 69.2% | 0% | 15% | 11% | 0% | 4% | 100 | 1783.64 / 2594.96 | 100% (1 run) |

## Right decisions by situation

| Situation | n | Microsoft Agent Framework group chat (as shipped) | Microsoft Agent Framework group chat + nobody seat |
|---|---|---|---|
| auto_and_commute | 40 | 85% | 85% |
| banking | 40 | 88% | 80% |
| credit_cards | 40 | 98% | 90% |
| home | 40 | 85% | 88% |
| kitchen_and_dining | 40 | 98% | 92% |
| meta | 40 | 70% | 52% |
| oos | 100 | 38% | 34% |
| small_talk | 40 | 78% | 68% |
| travel | 40 | 82% | 75% |
| utility | 40 | 72% | 70% |
| work | 40 | 78% | 80% |

