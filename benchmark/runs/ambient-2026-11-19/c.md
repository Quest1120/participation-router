# Room Benchmark — chats: benchmark/external/ambient/dev/chats · labels: benchmark/external/ambient/dev/labels.jsonl

930 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| Aurelio Semantic Router (as shipped) | 4% | 4.2% | 96% | 0% | 0% | 0% | 0% | 111 | 333.17 / 1100.89 | 100% (1 run) |
| Aurelio Semantic Router + nobody seat | 56% | 55.8% | 43% | 2% | 0% | 0% | 0% | 111 | 333.28 / 1166.99 | 100% (1 run) |

## Right decisions by situation

| Situation | n | Aurelio Semantic Router (as shipped) | Aurelio Semantic Router + nobody seat |
|---|---|---|---|
| bystander_silence | 10 | 0% | 40% |
| capability_request | 6 | 17% | 83% |
| coordination | 3 | 67% | 67% |
| direct_factual | 16 | 12% | 75% |
| fact_correction | 33 | 0% | 67% |
| factual_confusion | 8 | 12% | 62% |
| family | 8 | 12% | 88% |
| hobby | 5 | 0% | 60% |
| implicit_intervention | 8 | 12% | 75% |
| implicit_request | 5 | 20% | 100% |
| knowledge_enrichment | 150 | 3% | 54% |
| milestone | 7 | 0% | 71% |
| mixed_long | 20 | 20% | 65% |
| multi_turn_respond | 20 | 20% | 70% |
| multilingual_respond | 16 | 12% | 44% |
| multilingual_silent | 16 | 0% | 50% |
| offering_suggestions | 200 | 4% | 47% |
| opinion_debate | 7 | 0% | 71% |
| search_lookup | 24 | 21% | 54% |
| stay_silent | 360 | 1% | 56% |
| translation_howto | 8 | 12% | 75% |

