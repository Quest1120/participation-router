# When2Speak: the sample we run on

Converted from **When2Speak** by Duke Trust Lab,
[huggingface.co/datasets/duke-trust-lab/When2Speak](https://huggingface.co/datasets/duke-trust-lab/When2Speak),
revision `092e40995896b0c278a1e32954297ef125b70112`, file `finetune_test_token.jsonl`. Licence:
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The chat text is the dataset's, unchanged; the file
layout is ours.

500 decision points, each one chat: up to 8 earlier turns, one AI member (`AGENT`), the last message scored.
74 are labelled "speak", 426 "silent". Made with:

```bash
python -m participation_router.external.when2speak convert finetune_test_token.jsonl benchmark/external/when2speak --n 500
```

What the conversion changes (`src/participation_router/external/when2speak.py`):

- Each dataset row becomes one chat. The people are the row's `Speaker_k` names; the dataset's `Assistant:` turns
  become earlier messages from one AI member named `AGENT`, the room's default member, with a neutral one-line
  description we wrote.
- The dataset has no times. Each turn is given an invented timestamp: a fixed start plus one minute per turn.
- Only the last message is scored. The label `<` (speak) becomes "AGENT should answer" and `>` (silent) becomes
  "nobody should answer". The situation is `named` when the last message contains `[AGENT]`, `named_earlier` when
  only an earlier turn does, and `not_named` otherwise.
- Rows are skipped when the last turn is the agent's own, when a turn does not start with `Speaker_k:` or
  `Assistant:`, when a turn has no text, or when the row does not end in a `<` or `>` label. The 500 are spread evenly over the kept rows of the file, in file order
  (position `floor(i * K / 500)` among the K kept rows, for i from 0 to 499).

What the labels are: a model wrote each conversation, agent turns included, and the label is whether the scripted
agent spoke next. No person checked them. Results and limits:
[`../../results/side-checks-2026-11-26.md`](../../results/side-checks-2026-11-26.md).
