# CLINC150 as a "which member" check: the sample we run on

Converted from **CLINC150** (Larson et al., "An Evaluation Dataset for Intent Classification and Out-of-Scope
Prediction", EMNLP 2019), [github.com/clinc/oos-eval](https://github.com/clinc/oos-eval), commit
`828f8093932c8fe6ca7936c3d2e52903b1c523de`, files `data/data_full.json` and `data/domains.json`. Licence:
[CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). The request text is the dataset's, unchanged. The room,
the nine AI members and their descriptions are ours.

500 single-message chats from the test split: 40 per domain (10 domains) and 100 out of scope. Eight task domains
each have a specialist member; `small_talk`, `meta` and out-of-scope requests belong to the general `Assistant`.
Made with:

```bash
python -m participation_router.external.clinc150 convert data_full.json domains.json benchmark/external/clinc150
```

The requests were written by crowd workers, who paraphrased seed phrases or answered made-up scenarios for a given
intent; they are not taken from real users, and a request's intent label is the one it was written for. The mapping
from intent to member is ours, and it is arguable for part of the sample. Results and limits:
[`../../results/side-checks-2026-11-26.md`](../../results/side-checks-2026-11-26.md).
