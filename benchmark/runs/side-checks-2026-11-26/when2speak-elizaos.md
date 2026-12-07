# Room Benchmark — chats: benchmark/external/when2speak/chats · labels: benchmark/external/when2speak/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| elizaOS shouldRespond | 72% | 72.4% | 20% | 8% | 0% | 0% | 0% | 100 | 1977.03 / 2695.30 | 100% (1 run) |

## Right decisions by situation

| Situation | n | elizaOS shouldRespond |
|---|---|---|
| named | 32 | 56% |
| named_earlier | 78 | 62% |
| not_named | 390 | 76% |

