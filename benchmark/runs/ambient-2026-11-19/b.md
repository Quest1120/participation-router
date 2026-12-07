# Room Benchmark — chats: benchmark/external/ambient/dev/chats · labels: benchmark/external/ambient/dev/labels.jsonl

930 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| Microsoft Agent Framework group chat (as shipped) | 16% | 16.5% | 76% | 0% | 0% | 0% | 7% | 100 | 1841.86 / 2528.31 | 100% (1 run) |
| Microsoft Agent Framework group chat + nobody seat | 65% | 64.9% | 29% | 1% | 0% | 0% | 5% | 100 | 1808.54 / 2496.96 | 100% (1 run) |

## Right decisions by situation

| Situation | n | Microsoft Agent Framework group chat (as shipped) | Microsoft Agent Framework group chat + nobody seat |
|---|---|---|---|
| bystander_silence | 10 | 0% | 80% |
| capability_request | 6 | 0% | 33% |
| coordination | 3 | 67% | 67% |
| direct_factual | 16 | 25% | 31% |
| fact_correction | 33 | 15% | 85% |
| factual_confusion | 8 | 25% | 62% |
| family | 8 | 25% | 100% |
| hobby | 5 | 20% | 60% |
| implicit_intervention | 8 | 12% | 88% |
| implicit_request | 5 | 20% | 40% |
| knowledge_enrichment | 150 | 16% | 66% |
| milestone | 7 | 0% | 29% |
| mixed_long | 20 | 25% | 55% |
| multi_turn_respond | 20 | 20% | 25% |
| multilingual_respond | 16 | 19% | 31% |
| multilingual_silent | 16 | 12% | 88% |
| offering_suggestions | 200 | 14% | 60% |
| opinion_debate | 7 | 0% | 71% |
| search_lookup | 24 | 21% | 42% |
| stay_silent | 360 | 17% | 72% |
| translation_howto | 8 | 38% | 25% |

