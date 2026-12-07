# Room Benchmark — chats: benchmark/external/ambient/holdout/chats · labels: benchmark/external/ambient/holdout/labels.jsonl

953 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| elizaOS shouldRespond | 96% | 95.7% | 3% | 1% | 0% | 0% | 0% | 100 | 1716.48 / 2205.77 | 100% (1 run) |

## Right decisions by situation

| Situation | n | elizaOS shouldRespond |
|---|---|---|
| capability_request | 8 | 100% |
| direct_factual | 24 | 88% |
| edge_case | 6 | 100% |
| fact_correction | 60 | 98% |
| factual_confusion | 8 | 100% |
| factual_gap | 8 | 100% |
| hobby | 5 | 100% |
| implicit_intervention | 16 | 88% |
| implicit_request_hard | 8 | 100% |
| knowledge_enrichment | 70 | 94% |
| mixed_long | 20 | 80% |
| multi_turn_respond | 20 | 80% |
| multilingual_respond | 8 | 62% |
| multilingual_silent | 24 | 100% |
| offering_suggestions | 230 | 96% |
| opinion_debate | 8 | 100% |
| search_lookup | 16 | 88% |
| stay_silent | 398 | 98% |
| translation_howto | 16 | 94% |

