# Status and roadmap

## Status

| Part | State |
|---|---|
| Signals, eight rules, mention parser | Done, tested |
| Judge (prompt, parsing, confidence band, fail-safe) | Done, tested with a stub model; run live on the practice chats, the development sets and the outside samples listed in [`benchmark/runs/`](../benchmark/runs/README.md) |
| Model adapters for the judge (SiliconFlow, OpenAI-compatible, Anthropic) | Done, tested against a local fake server; SiliconFlow (DeepSeek-V4.1-Flash) and Anthropic (Claude Opus 5.5) run live on the sets listed in [`benchmark/runs/`](../benchmark/runs/README.md) |
| Decision records + baseline comparison | Done, tested |
| Replay tool, practice chats A–D | Done |
| Room Benchmark: scored chats, checker, labelling tools | Chats written, checker and labelling tools done; every message labelled by one person, labels not frozen yet ([not in the repository yet](../benchmark/ROOM_BENCHMARK.md#the-scored-chats)) |
| Room Benchmark: routers, scoring, results tables | Done; run on the practice chats, the development sets and the outside samples. No official result on the scored chats yet; it follows the freeze |
| Open-source routers behind adapters (Aurelio, Microsoft Agent Framework, elizaOS) | Done; run live on the practice chats, the Ambient development sample (elizaOS also on the held-out sample), the capability-library cases, CLINC150 and, for elizaOS, When2Speak. The adapters were checked for fairness by a separate LLM agent session, not by a person outside the project and not by the upstream projects; corrections from their maintainers are welcome |
| Saved runs and outside data | Every run quoted in [Results so far](../benchmark/RESULTS.md) is saved in `benchmark/runs/`; two 100-scenario Ambient samples are in `benchmark/external/ambient/` (the full data set is not copied here), 500 CLINC150 requests in `benchmark/external/clinc150/` and 500 When2Speak rows in `benchmark/external/when2speak/` |

## Roadmap

- **Official benchmark results** — the scored chats, published with their human labels (one person per message), with the judge in place.
- **More open-source routers** — Arch-Router 1.5B, OpenAI Agents SDK handoffs and Group Sense, behind the same kind of adapter.
- **Judge calibration** — token log-probabilities or a threshold calibrated on labelled chats, and a comparison with small open decision models.
- **Remote agents** — A2A agents as candidates, with their agent cards as descriptions.
