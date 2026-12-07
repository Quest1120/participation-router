# Room Benchmark — chats: benchmark/external/clinc150/chats · labels: benchmark/external/clinc150/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| Aurelio Semantic Router (as shipped) | 60% | 59.8% | 0% | 0% | 40% | 0% | 0% | 200 | 1397.49 / 1988.94 | 100% (1 run) |
| Aurelio Semantic Router + nobody seat | 58% | 58.0% | 0% | 5% | 37% | 0% | 0% | 200 | 1373.90 / 1958.24 | 100% (1 run) |

## Right decisions by situation

| Situation | n | Aurelio Semantic Router (as shipped) | Aurelio Semantic Router + nobody seat |
|---|---|---|---|
| auto_and_commute | 40 | 92% | 90% |
| banking | 40 | 60% | 60% |
| credit_cards | 40 | 98% | 98% |
| home | 40 | 50% | 48% |
| kitchen_and_dining | 40 | 78% | 78% |
| meta | 40 | 60% | 60% |
| oos | 100 | 21% | 18% |
| small_talk | 40 | 72% | 62% |
| travel | 40 | 65% | 65% |
| utility | 40 | 72% | 72% |
| work | 40 | 48% | 48% |

