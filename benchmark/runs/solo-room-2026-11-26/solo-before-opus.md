# Room Benchmark — chats: benchmark/solo-room/chats · labels: benchmark/solo-room/labels/gold.jsonl

76 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 43% | 43.4% | 0% | 54% | 3% | 0% | 0% | 0 | 0.01 / 0.01 | 100% (1 run) |
| participation-router+judge (anthropic:claude-opus-5-5) | 79% | 78.9% | 1% | 14% | 5% | 0% | 0% | 84 | 1053.50 / 2140.50 | 100% (1 run) |
| mention + follow-up | 36% | 35.5% | 0% | 63% | 1% | 0% | 0% | 0 | 0.05 / 0.15 | 100% (1 run) |
| mention only | 36% | 35.5% | 0% | 63% | 1% | 0% | 0% | 0 | 0.00 / 0.01 | 100% (1 run) |
| always default | 18% | 18.4% | 30% | 0% | 51% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 26% | 26.3% | 30% | 0% | 43% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (anthropic:claude-opus-5-5) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| ABT | 3 | 100% | 67% | 100% | 100% | 0% | 0% |
| ADR | 11 | 36% | 91% | 36% | 36% | 18% | 36% |
| COR | 7 | 57% | 86% | 29% | 29% | 0% | 14% |
| FUP | 13 | 0% | 69% | 0% | 0% | 8% | 31% |
| NOC | 4 | 75% | 75% | 75% | 75% | 25% | 0% |
| NOI | 13 | 100% | 100% | 100% | 100% | 0% | 0% |
| OPN | 11 | 18% | 55% | 18% | 18% | 82% | 36% |
| WHI | 10 | 0% | 70% | 0% | 0% | 10% | 40% |
| WIP | 4 | 100% | 100% | 0% | 0% | 0% | 75% |

## Where another router beats ours (participation-router+judge (anthropic:claude-opus-5-5))

- **ABT**: mention + follow-up 100% vs participation-router+judge (anthropic:claude-opus-5-5) 67%
- **ABT**: mention only 100% vs participation-router+judge (anthropic:claude-opus-5-5) 67%
- **OPN**: always default 82% vs participation-router+judge (anthropic:claude-opus-5-5) 55%

