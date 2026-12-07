# Room Benchmark — chats: benchmark/external/ambient/holdout/chats · labels: benchmark/external/ambient/holdout/labels.jsonl

953 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 97% | 96.9% | 0% | 3% | 0% | 0% | 0% | 0 | 0.05 / 0.12 | 100% (1 run) |
| participation-router+judge (siliconflow) | 96% | 96.1% | 3% | 1% | 0% | 0% | 0% | 100 | 1640.94 / 1984.02 | 100% (1 run) |
| mention + follow-up | 97% | 96.9% | 0% | 3% | 0% | 0% | 0% | 0 | 0.07 / 0.18 | 100% (1 run) |
| mention only | 97% | 96.9% | 0% | 3% | 0% | 0% | 0% | 0 | 0.04 / 0.12 | 100% (1 run) |
| always default | 3% | 3.4% | 97% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 3% | 3.4% | 97% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin |
|---|---|---|---|---|---|---|---|
| capability_request | 8 | 88% | 88% | 88% | 88% | 12% | 12% |
| direct_factual | 24 | 83% | 92% | 83% | 83% | 21% | 21% |
| edge_case | 6 | 100% | 100% | 100% | 100% | 0% | 0% |
| fact_correction | 60 | 98% | 98% | 98% | 98% | 2% | 2% |
| factual_confusion | 8 | 88% | 100% | 88% | 88% | 12% | 12% |
| factual_gap | 8 | 88% | 100% | 88% | 88% | 12% | 12% |
| hobby | 5 | 100% | 100% | 100% | 100% | 0% | 0% |
| implicit_intervention | 16 | 88% | 94% | 88% | 88% | 12% | 12% |
| implicit_request_hard | 8 | 88% | 100% | 88% | 88% | 12% | 12% |
| knowledge_enrichment | 70 | 97% | 94% | 97% | 97% | 3% | 3% |
| mixed_long | 20 | 85% | 90% | 85% | 85% | 20% | 20% |
| multi_turn_respond | 20 | 80% | 90% | 80% | 80% | 20% | 20% |
| multilingual_respond | 8 | 88% | 75% | 88% | 88% | 12% | 12% |
| multilingual_silent | 24 | 100% | 100% | 100% | 100% | 0% | 0% |
| offering_suggestions | 230 | 99% | 96% | 99% | 99% | 1% | 1% |
| opinion_debate | 8 | 100% | 100% | 100% | 100% | 0% | 0% |
| search_lookup | 16 | 88% | 88% | 88% | 88% | 12% | 12% |
| stay_silent | 398 | 99% | 97% | 99% | 99% | 1% | 1% |
| translation_howto | 16 | 88% | 94% | 88% | 88% | 12% | 12% |

## Where another router beats ours (participation-router (rules only))

- none

