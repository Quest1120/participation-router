# Room Benchmark — chats: benchmark/external/when2speak/chats · labels: benchmark/external/when2speak/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 85% | 85.2% | 0% | 15% | 0% | 0% | 0% | 0 | 0.06 / 0.10 | 100% (1 run) |
| participation-router+judge (anthropic:claude-opus-5-5) | 82% | 81.6% | 11% | 7% | 0% | 0% | 0% | 100 | 1002.44 / 2127.49 | 100% (1 run) |
| mention + follow-up | 85% | 85.2% | 0% | 15% | 0% | 0% | 0% | 0 | 0.11 / 0.23 | 100% (1 run) |
| mention only | 85% | 85.2% | 0% | 15% | 0% | 0% | 0% | 0 | 0.07 / 0.11 | 100% (1 run) |
| always default | 15% | 14.8% | 85% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 15% | 14.8% | 85% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (anthropic:claude-opus-5-5) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| named | 32 | 50% | 72% | 50% | 50% | 50% | 50% |
| named_earlier | 78 | 99% | 92% | 99% | 99% | 1% | 1% |
| not_named | 390 | 85% | 80% | 85% | 85% | 15% | 15% |

## Where another router beats ours (participation-router (rules only))

- none

