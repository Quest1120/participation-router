# Room Benchmark — chats: benchmark/external/ambient/dev/chats · labels: benchmark/external/ambient/dev/labels.jsonl

930 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 96% | 95.9% | 0% | 4% | 0% | 0% | 0% | 0 | 0.01 / 0.04 | 100% (1 run) |
| participation-router+judge (siliconflow) | 92% | 92.3% | 7% | 1% | 0% | 0% | 0% | 64 | 1062.10 / 2117.06 | 100% (1 run) |
| mention + follow-up | 96% | 95.9% | 0% | 4% | 0% | 0% | 0% | 0 | 0.04 / 0.09 | 100% (1 run) |
| mention only | 96% | 95.9% | 0% | 4% | 0% | 0% | 0% | 0 | 0.01 / 0.04 | 100% (1 run) |
| always default | 4% | 4.2% | 96% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 4% | 4.2% | 96% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| bystander_silence | 10 | 100% | 100% | 100% | 100% | 0% | 0% |
| capability_request | 6 | 83% | 100% | 83% | 83% | 17% | 17% |
| coordination | 3 | 33% | 67% | 33% | 33% | 67% | 67% |
| direct_factual | 16 | 94% | 88% | 94% | 94% | 12% | 12% |
| fact_correction | 33 | 100% | 100% | 100% | 100% | 0% | 0% |
| factual_confusion | 8 | 88% | 100% | 88% | 88% | 12% | 12% |
| family | 8 | 88% | 88% | 88% | 88% | 12% | 12% |
| hobby | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| implicit_intervention | 8 | 88% | 100% | 88% | 88% | 12% | 12% |
| implicit_request | 5 | 80% | 100% | 80% | 80% | 20% | 20% |
| knowledge_enrichment | 150 | 97% | 91% | 97% | 97% | 3% | 3% |
| milestone | 7 | 100% | 86% | 100% | 100% | 0% | 0% |
| mixed_long | 20 | 80% | 75% | 80% | 80% | 20% | 20% |
| multi_turn_respond | 20 | 80% | 45% | 80% | 80% | 20% | 20% |
| multilingual_respond | 16 | 88% | 75% | 88% | 88% | 12% | 12% |
| multilingual_silent | 16 | 100% | 100% | 100% | 100% | 0% | 0% |
| offering_suggestions | 200 | 96% | 92% | 96% | 96% | 4% | 4% |
| opinion_debate | 7 | 100% | 100% | 100% | 100% | 0% | 0% |
| search_lookup | 24 | 79% | 79% | 79% | 79% | 21% | 21% |
| stay_silent | 360 | 99% | 97% | 99% | 99% | 1% | 1% |
| translation_howto | 8 | 88% | 88% | 88% | 88% | 12% | 12% |

## Where another router beats ours (participation-router (rules only))

- **coordination**: always default 67% vs participation-router (rules only) 33%
- **coordination**: round robin 67% vs participation-router (rules only) 33%

