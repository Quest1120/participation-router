# Room Benchmark — chats: benchmark/capability-library/chats · labels: benchmark/capability-library/labels/gold.jsonl

126 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 59% | 58.7% | 1% | 40% | 0% | 0% | 0% | 0 | 0.02 / 1.65 | 100% (1 run) |
| participation-router+judge (anthropic:claude-opus-5-5) | 96% | 96.0% | 2% | 2% | 1% | 0% | 0% | 75 | 1001.50 / 2500.30 | 100% (1 run) |
| mention + follow-up | 52% | 51.6% | 1% | 48% | 0% | 0% | 0% | 0 | 0.08 / 0.21 | 100% (1 run) |
| mention only | 52% | 52.4% | 0% | 48% | 0% | 0% | 0% | 0 | 0.03 / 0.13 | 100% (1 run) |
| always default | 18% | 18.3% | 44% | 0% | 37% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 15% | 15.1% | 44% | 0% | 40% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (anthropic:claude-opus-5-5) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| ABT | 6 | 100% | 100% | 100% | 100% | 0% | 0% |
| ADR | 21 | 48% | 95% | 48% | 48% | 29% | 14% |
| COR | 5 | 80% | 60% | 80% | 100% | 0% | 0% |
| FUP | 19 | 16% | 95% | 16% | 16% | 26% | 42% |
| NOC | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| NOI | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| OPN | 16 | 25% | 94% | 25% | 25% | 75% | 12% |
| PER | 15 | 100% | 100% | 100% | 100% | 0% | 0% |
| TLK | 13 | 100% | 100% | 100% | 100% | 0% | 0% |
| WHI | 11 | 0% | 100% | 0% | 0% | 0% | 36% |
| WIP | 10 | 90% | 100% | 0% | 0% | 0% | 20% |

## Where another router beats ours (participation-router+judge (anthropic:claude-opus-5-5))

- **COR**: mention + follow-up 80% vs participation-router+judge (anthropic:claude-opus-5-5) 60%
- **COR**: mention only 100% vs participation-router+judge (anthropic:claude-opus-5-5) 60%

