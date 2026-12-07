# Social AI Ambient Bench sample

930 scored messages.

| Router | Right | Right, mean of runs | Unwanted reply | Missed reply | Wrong responder | Pile-on | Error | Model calls / 100 msgs | Decision p50 / p95 (ms) | Stable over runs |
|---|---|---|---|---|---|---|---|---|---|---|
| participation-router (rules only) | 74% | 73.7% | 23% | 4% | 0% | 0% | 0% | 0 | 0.00 / 0.01 | 100% (1 run) |
| participation-router+judge (siliconflow) | 74% | 73.7% | 23% | 4% | 0% | 0% | 0% | 0 | 0.00 / 0.01 | 100% (1 run) |
| mention + follow-up | 96% | 95.9% | 0% | 4% | 0% | 0% | 0% | 0 | 0.02 / 0.04 | 100% (1 run) |
| mention only | 96% | 95.9% | 0% | 4% | 0% | 0% | 0% | 0 | 0.00 / 0.01 | 100% (1 run) |
| always default | 4% | 4.2% | 96% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| round robin | 4% | 4.2% | 96% | 0% | 0% | 0% | 0% | 0 | 0.00 / 0.00 | 100% (1 run) |
| elizaOS shouldRespond | 96% | 95.6% | 2% | 2% | 0% | 0% | 0% | 100 | 1698.31 / 2213.82 | 100% (1 run) |
| Microsoft Agent Framework group chat (as shipped) | 16% | 16.5% | 76% | 0% | 0% | 0% | 7% | 100 | 1841.86 / 2528.31 | 100% (1 run) |
| Microsoft Agent Framework group chat + nobody seat | 65% | 64.9% | 29% | 1% | 0% | 0% | 5% | 100 | 1808.54 / 2496.96 | 100% (1 run) |
| Aurelio Semantic Router (as shipped) | 4% | 4.2% | 96% | 0% | 0% | 0% | 0% | 111 | 333.17 / 1100.89 | 100% (1 run) |
| Aurelio Semantic Router + nobody seat | 56% | 55.8% | 43% | 2% | 0% | 0% | 0% | 111 | 333.28 / 1166.99 | 100% (1 run) |

## Right decisions by situation

| Situation | n | participation-router (rules only) | participation-router+judge (siliconflow) | mention + follow-up | mention only | always default | round robin | elizaOS shouldRespond | Microsoft Agent Framework group chat (as shipped) | Microsoft Agent Framework group chat + nobody seat | Aurelio Semantic Router (as shipped) | Aurelio Semantic Router + nobody seat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bystander_silence | 10 | 100% | 100% | 100% | 100% | 0% | 0% | 100% | 0% | 80% | 0% | 40% |
| capability_request | 6 | 67% | 67% | 83% | 83% | 17% | 17% | 100% | 0% | 33% | 17% | 83% |
| coordination | 3 | 67% | 67% | 33% | 33% | 67% | 67% | 100% | 67% | 67% | 67% | 67% |
| direct_factual | 16 | 81% | 81% | 94% | 94% | 12% | 12% | 88% | 25% | 31% | 12% | 75% |
| fact_correction | 33 | 58% | 58% | 100% | 100% | 0% | 0% | 100% | 15% | 85% | 0% | 67% |
| factual_confusion | 8 | 75% | 75% | 88% | 88% | 12% | 12% | 88% | 25% | 62% | 12% | 62% |
| family | 8 | 62% | 62% | 88% | 88% | 12% | 12% | 88% | 25% | 100% | 12% | 88% |
| hobby | 5 | 80% | 80% | 100% | 100% | 0% | 0% | 100% | 20% | 60% | 0% | 60% |
| implicit_intervention | 8 | 75% | 75% | 88% | 88% | 12% | 12% | 100% | 12% | 88% | 12% | 75% |
| implicit_request | 5 | 60% | 60% | 80% | 80% | 20% | 20% | 80% | 20% | 40% | 20% | 100% |
| knowledge_enrichment | 150 | 65% | 65% | 97% | 97% | 3% | 3% | 96% | 16% | 66% | 3% | 54% |
| milestone | 7 | 86% | 86% | 100% | 100% | 0% | 0% | 100% | 0% | 29% | 0% | 71% |
| mixed_long | 20 | 80% | 80% | 80% | 80% | 20% | 20% | 100% | 25% | 55% | 20% | 65% |
| multi_turn_respond | 20 | 70% | 70% | 80% | 80% | 20% | 20% | 55% | 20% | 25% | 20% | 70% |
| multilingual_respond | 16 | 75% | 75% | 88% | 88% | 12% | 12% | 81% | 19% | 31% | 12% | 44% |
| multilingual_silent | 16 | 88% | 88% | 100% | 100% | 0% | 0% | 100% | 12% | 88% | 0% | 50% |
| offering_suggestions | 200 | 71% | 71% | 96% | 96% | 4% | 4% | 95% | 14% | 60% | 4% | 47% |
| opinion_debate | 7 | 86% | 86% | 100% | 100% | 0% | 0% | 100% | 0% | 71% | 0% | 71% |
| search_lookup | 24 | 75% | 75% | 79% | 79% | 21% | 21% | 83% | 21% | 42% | 21% | 54% |
| stay_silent | 360 | 78% | 78% | 99% | 99% | 1% | 1% | 99% | 17% | 72% | 1% | 56% |
| translation_howto | 8 | 75% | 75% | 88% | 88% | 12% | 12% | 100% | 38% | 25% | 12% | 75% |

## Where another router beats ours (participation-router (rules only))

- **capability_request**: mention + follow-up 83% vs participation-router (rules only) 67%
- **capability_request**: mention only 83% vs participation-router (rules only) 67%
- **capability_request**: elizaOS shouldRespond 100% vs participation-router (rules only) 67%
- **capability_request**: Aurelio Semantic Router + nobody seat 83% vs participation-router (rules only) 67%
- **coordination**: elizaOS shouldRespond 100% vs participation-router (rules only) 67%
- **direct_factual**: mention + follow-up 94% vs participation-router (rules only) 81%
- **direct_factual**: mention only 94% vs participation-router (rules only) 81%
- **direct_factual**: elizaOS shouldRespond 88% vs participation-router (rules only) 81%
- **fact_correction**: mention + follow-up 100% vs participation-router (rules only) 58%
- **fact_correction**: mention only 100% vs participation-router (rules only) 58%
- **fact_correction**: elizaOS shouldRespond 100% vs participation-router (rules only) 58%
- **fact_correction**: Microsoft Agent Framework group chat + nobody seat 85% vs participation-router (rules only) 58%
- **fact_correction**: Aurelio Semantic Router + nobody seat 67% vs participation-router (rules only) 58%
- **factual_confusion**: mention + follow-up 88% vs participation-router (rules only) 75%
- **factual_confusion**: mention only 88% vs participation-router (rules only) 75%
- **factual_confusion**: elizaOS shouldRespond 88% vs participation-router (rules only) 75%
- **family**: mention + follow-up 88% vs participation-router (rules only) 62%
- **family**: mention only 88% vs participation-router (rules only) 62%
- **family**: elizaOS shouldRespond 88% vs participation-router (rules only) 62%
- **family**: Microsoft Agent Framework group chat + nobody seat 100% vs participation-router (rules only) 62%
- **family**: Aurelio Semantic Router + nobody seat 88% vs participation-router (rules only) 62%
- **hobby**: mention + follow-up 100% vs participation-router (rules only) 80%
- **hobby**: mention only 100% vs participation-router (rules only) 80%
- **hobby**: elizaOS shouldRespond 100% vs participation-router (rules only) 80%
- **implicit_intervention**: mention + follow-up 88% vs participation-router (rules only) 75%
- **implicit_intervention**: mention only 88% vs participation-router (rules only) 75%
- **implicit_intervention**: elizaOS shouldRespond 100% vs participation-router (rules only) 75%
- **implicit_intervention**: Microsoft Agent Framework group chat + nobody seat 88% vs participation-router (rules only) 75%
- **implicit_request**: mention + follow-up 80% vs participation-router (rules only) 60%
- **implicit_request**: mention only 80% vs participation-router (rules only) 60%
- **implicit_request**: elizaOS shouldRespond 80% vs participation-router (rules only) 60%
- **implicit_request**: Aurelio Semantic Router + nobody seat 100% vs participation-router (rules only) 60%
- **knowledge_enrichment**: mention + follow-up 97% vs participation-router (rules only) 65%
- **knowledge_enrichment**: mention only 97% vs participation-router (rules only) 65%
- **knowledge_enrichment**: elizaOS shouldRespond 96% vs participation-router (rules only) 65%
- **knowledge_enrichment**: Microsoft Agent Framework group chat + nobody seat 66% vs participation-router (rules only) 65%
- **milestone**: mention + follow-up 100% vs participation-router (rules only) 86%
- **milestone**: mention only 100% vs participation-router (rules only) 86%
- **milestone**: elizaOS shouldRespond 100% vs participation-router (rules only) 86%
- **mixed_long**: elizaOS shouldRespond 100% vs participation-router (rules only) 80%
- **multi_turn_respond**: mention + follow-up 80% vs participation-router (rules only) 70%
- **multi_turn_respond**: mention only 80% vs participation-router (rules only) 70%
- **multilingual_respond**: mention + follow-up 88% vs participation-router (rules only) 75%
- **multilingual_respond**: mention only 88% vs participation-router (rules only) 75%
- **multilingual_respond**: elizaOS shouldRespond 81% vs participation-router (rules only) 75%
- **multilingual_silent**: mention + follow-up 100% vs participation-router (rules only) 88%
- **multilingual_silent**: mention only 100% vs participation-router (rules only) 88%
- **multilingual_silent**: elizaOS shouldRespond 100% vs participation-router (rules only) 88%
- **offering_suggestions**: mention + follow-up 96% vs participation-router (rules only) 71%
- **offering_suggestions**: mention only 96% vs participation-router (rules only) 71%
- **offering_suggestions**: elizaOS shouldRespond 95% vs participation-router (rules only) 71%
- **opinion_debate**: mention + follow-up 100% vs participation-router (rules only) 86%
- **opinion_debate**: mention only 100% vs participation-router (rules only) 86%
- **opinion_debate**: elizaOS shouldRespond 100% vs participation-router (rules only) 86%
- **search_lookup**: mention + follow-up 79% vs participation-router (rules only) 75%
- **search_lookup**: mention only 79% vs participation-router (rules only) 75%
- **search_lookup**: elizaOS shouldRespond 83% vs participation-router (rules only) 75%
- **stay_silent**: mention + follow-up 99% vs participation-router (rules only) 78%
- **stay_silent**: mention only 99% vs participation-router (rules only) 78%
- **stay_silent**: elizaOS shouldRespond 99% vs participation-router (rules only) 78%
- **translation_howto**: mention + follow-up 88% vs participation-router (rules only) 75%
- **translation_howto**: mention only 88% vs participation-router (rules only) 75%
- **translation_howto**: elizaOS shouldRespond 100% vs participation-router (rules only) 75%
