# Room Benchmark — chats: benchmark/external/clinc150/chats · labels: benchmark/external/clinc150/labels.jsonl

500 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 0% | 0.0% | 0% | 100% | 0% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| participation-router+judge (anthropic:claude-opus-5-5) | 83% | 83.4% | 0% | 11% | 5% | 0% | 0% | 100 | 968.67 / 2095.32 | 100% (1 run) |
| mention + follow-up | 0% | 0.0% | 0% | 100% | 0% | 0% | 0% | 0 | 0.01 / 0.02 | 100% (1 run) |
| mention only | 0% | 0.0% | 0% | 100% | 0% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| always default | 36% | 36.0% | 0% | 0% | 64% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 36% | 36.0% | 0% | 0% | 64% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (anthropic:claude-opus-5-5) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| auto_and_commute | 40 | 0% | 98% | 0% | 0% | 0% | 0% |
| banking | 40 | 0% | 100% | 0% | 0% | 0% | 0% |
| credit_cards | 40 | 0% | 98% | 0% | 0% | 0% | 0% |
| home | 40 | 0% | 100% | 0% | 0% | 0% | 0% |
| kitchen_and_dining | 40 | 0% | 100% | 0% | 0% | 0% | 0% |
| meta | 40 | 0% | 58% | 0% | 0% | 100% | 100% |
| oos | 100 | 0% | 50% | 0% | 0% | 100% | 100% |
| small_talk | 40 | 0% | 75% | 0% | 0% | 100% | 100% |
| travel | 40 | 0% | 98% | 0% | 0% | 0% | 0% |
| utility | 40 | 0% | 98% | 0% | 0% | 0% | 0% |
| work | 40 | 0% | 95% | 0% | 0% | 0% | 0% |

## Where another router beats ours (participation-router+judge (anthropic:claude-opus-5-5))

- **meta**: always default 100% vs participation-router+judge (anthropic:claude-opus-5-5) 58%
- **meta**: round robin 100% vs participation-router+judge (anthropic:claude-opus-5-5) 58%
- **oos**: always default 100% vs participation-router+judge (anthropic:claude-opus-5-5) 50%
- **oos**: round robin 100% vs participation-router+judge (anthropic:claude-opus-5-5) 50%
- **small_talk**: always default 100% vs participation-router+judge (anthropic:claude-opus-5-5) 75%
- **small_talk**: round robin 100% vs participation-router+judge (anthropic:claude-opus-5-5) 75%

