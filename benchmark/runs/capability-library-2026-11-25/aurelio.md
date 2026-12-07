# Room Benchmark — chats: benchmark/capability-library/chats · labels: benchmark/capability-library/labels/gold.jsonl

126 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| Aurelio Semantic Router (as shipped) | 29% | 28.6% | 44% | 0% | 28% | 0% | 0% | 103 | 496.29 / 1033.86 | 100% (1 run) |
| Aurelio Semantic Router + nobody seat | 36% | 35.7% | 35% | 9% | 21% | 0% | 0% | 103 | 489.87 / 557.76 | 100% (1 run) |

## Right decisions by situation

| Situation | n | Aurelio Semantic Router (as shipped) | Aurelio Semantic Router + nobody seat |
|---|---|---|---|
| ABT | 6 | 0% | 17% |
| ADR | 21 | 57% | 57% |
| COR | 5 | 0% | 60% |
| FUP | 19 | 26% | 21% |
| NOC | 5 | 0% | 0% |
| NOI | 5 | 20% | 60% |
| OPN | 16 | 44% | 50% |
| PER | 15 | 0% | 7% |
| TLK | 13 | 0% | 31% |
| WHI | 11 | 64% | 64% |
| WIP | 10 | 40% | 20% |

