# Recount of the side checks from the saved runs

Written by `recount.py` in this folder. No model was called.

## When2Speak (500 decision points)

Labels: 74 speak, 426 silent.

| Router | Right | Errors (on silent / speak rows) | Macro F1 | FIR | MIR |
|---|---|---|---|---|---|
| Router + DeepSeek-V4.1-Flash judge | 83.6% (418) | 6 (6 / 0) | 0.682 | 10.1% (43/426) | 52.7% (39/74) |
| Router + Claude Opus 5.5 judge | 81.6% (408) | 0 (0 / 0) | 0.671 | 13.1% (56/426) | 48.6% (36/74) |
| elizaOS shouldRespond | 72.4% (362) | 0 (0 / 0) | 0.581 | 23.2% (99/426) | 52.7% (39/74) |
| Rules only | 85.2% (426) | 0 (0 / 0) | 0.460 | 0.0% (0/426) | 100.0% (74/74) |

## CLINC150 (500 requests)

Parts: task = eight task domains (320); chat = small talk + about the assistant (80); oos = out of scope (100).

### Outcomes by part

| Router | Part | right | wrong | missed | pile_on | error |
|---|---|---|---|---|---|---|
| Router + DeepSeek judge | task | 292 | 17 | 9 | 0 | 2 |
| Router + DeepSeek judge | chat | 50 | 5 | 25 | 0 | 0 |
| Router + DeepSeek judge | oos | 31 | 35 | 34 | 0 | 0 |
| Router + Opus judge | task | 314 | 2 | 4 | 0 | 0 |
| Router + Opus judge | chat | 53 | 2 | 25 | 0 | 0 |
| Router + Opus judge | oos | 50 | 22 | 28 | 0 | 0 |
| Microsoft Agent Framework, as shipped | task | 274 | 24 | 12 | 0 | 10 |
| Microsoft Agent Framework, as shipped | chat | 59 | 6 | 13 | 0 | 2 |
| Microsoft Agent Framework, as shipped | oos | 38 | 39 | 18 | 0 | 5 |
| Microsoft Agent Framework + nobody seat | task | 264 | 20 | 26 | 0 | 10 |
| Microsoft Agent Framework + nobody seat | chat | 48 | 5 | 21 | 0 | 6 |
| Microsoft Agent Framework + nobody seat | oos | 34 | 32 | 29 | 0 | 5 |
| Aurelio Semantic Router, as shipped | task | 225 | 95 | 0 | 0 | 0 |
| Aurelio Semantic Router, as shipped | chat | 53 | 27 | 0 | 0 | 0 |
| Aurelio Semantic Router, as shipped | oos | 21 | 79 | 0 | 0 | 0 |
| Aurelio Semantic Router + nobody seat | task | 223 | 93 | 4 | 0 | 0 |
| Aurelio Semantic Router + nobody seat | chat | 49 | 19 | 12 | 0 | 0 |
| Aurelio Semantic Router + nobody seat | oos | 18 | 73 | 9 | 0 | 0 |
| elizaOS shouldRespond | task | 38 | 9 | 5 | 268 | 0 |
| elizaOS shouldRespond | chat | 7 | 6 | 11 | 56 | 0 |
| elizaOS shouldRespond | oos | 18 | 21 | 5 | 56 | 0 |

### Requests left with no reply (outcome `missed`; errors not included)

| Part | DeepSeek | Opus | Both | At least one |
|---|---|---|---|---|
| task | 9 | 4 | 2 | 11 |
| chat | 25 | 25 | 20 | 30 |
| oos | 34 | 28 | 18 | 44 |
| all | 68 | 57 | 40 | 85 |

### elizaOS on the 320 task requests

More than one member answered on 273: 268 scored pile_on, 5 scored wrong.

### Estimated fallback: a request left with no reply goes to the default member

Re-scores the saved decisions; nothing is re-run. Errors stay errors.

| Judge | task | chat | oos | All |
|---|---|---|---|---|
| DeepSeek, as run | 292 / 320 | 50 / 80 | 31 / 100 | 74.6% (373) |
| DeepSeek, with the fallback | 292 / 320 | 75 / 80 | 65 / 100 | 86.4% (432) |
| Opus, as run | 314 / 320 | 53 / 80 | 50 / 100 | 83.4% (417) |
| Opus, with the fallback | 314 / 320 | 78 / 80 | 78 / 100 | 94.0% (470) |

