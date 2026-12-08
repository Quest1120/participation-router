# Contributing

Bug reports, wrong routing decisions, new practice chats, rule changes and adapters for other routers are all
welcome. This file describes how to set up, what CI checks, and the rules that keep the benchmark usable as a test.

Participation is covered by the [Code of Conduct](CODE_OF_CONDUCT.md). Security problems go through the process
in [SECURITY.md](SECURITY.md), not through public issues.

## Set up

Python 3.10 or newer. The package has no runtime dependencies.

```bash
git clone https://github.com/Quest1120/participation-router.git
cd participation-router
python -m venv .venv && . .venv/bin/activate
python -m pip install -e '.[dev]'
```

The `dev` extra installs pytest, pytest-cov, ruff and the Anthropic SDK (used by the Anthropic judge adapter and
its tests).

## Checks

CI (`.github/workflows/ci.yml`) runs these steps on Python 3.10 to 3.13 (it adds a coverage table to the pytest
step, with no minimum). Run them locally before opening a pull request:

```bash
ruff check .                       # lint; rules and line length are in pyproject.toml
pytest -q                          # unit tests
participation-router chats/        # replay the practice chats against their expected decisions
python examples/quickstart.py      # the quickstart example runs
python examples/local_agents.py --demo   # the local agents example runs
room-benchmark check               # once the scored chats are published: they are well formed and match the coverage plan
room-benchmark run                 # the benchmark runs on the practice chats, rules only
```

The scored chats are not in the repository yet (see [Benchmark rules](#benchmark-rules)). Until they are,
`room-benchmark check` prints one line that says so and exits with code 2, and CI skips that step.

None of these steps calls a model or needs an API key. Keep it that way: a test that needs a model uses a stub
`side_call` or a local fake server, as the existing tests do. Tests for the open-source router adapters skip
when their pinned dependencies are not installed.

CI has two more jobs: one builds the sdist and wheel and tries the installed wheel outside the checkout, and one
installs the pinned elizaOS packages (`npm ci` in `adapters/elizaos`) and runs `tests/test_adapter_elizaos.py`.

## Pull requests

- Branch from `main` and keep one topic per pull request.
- Add or update tests for any change in behaviour.
- If a change alters a routing decision, say which messages change and why in the pull request description.
- Update `README.md` or the files under `docs/` and `benchmark/` when the behaviour they describe changes, and
  add a line to the "Unreleased" section of [CHANGELOG.md](CHANGELOG.md).
- Contributions are accepted under the repository's licence, Apache-2.0 (see [LICENSE](LICENSE)).

## Reporting a wrong routing decision

Use the "Wrong routing decision" issue template. The most useful report is a minimal chat in the repository's
chat format (a room file and a few message lines, described in
[Chat files](docs/REFERENCE.md#chat-files)) together with the
decision you got and the decision you expected. Replace real names and real message text with invented ones
before posting.

## Adding a practice chat

The practice chats in `chats/` are for development: the router may be tuned against them.

1. Add `chats/<name>.room.json` and `chats/<name>.jsonl` in the format described under
   [Chat files](docs/REFERENCE.md#chat-files).
2. Give each person's message an `expect` (the AI members who should reply; `[]` for none) and, where it
   matters, an `expect_rule` (`rule 1` to `rule 5`, or `needs judge`).
3. Add the right answer for each person's message to `benchmark/practice/labels.jsonl`, in the label format
   described in `benchmark/README.md`. Messages without a label are kept as history and are not scored.
4. Run `participation-router chats/<name>` and `room-benchmark run`.

## Changing or adding a rule

The rules live in `decide` in `src/participation_router/router.py`; the signals they read are built in
`collect_signals`. The first rule that matches decides, so the order is part of the behaviour.

1. Add unit tests in `tests/test_participation_router.py` for the new behaviour, including a case where the
   rule must not fire.
2. Add or extend a practice chat that exercises it.
3. Update the rule table in [`docs/HOW_IT_DECIDES.md`](docs/HOW_IT_DECIDES.md), and `docs/JUDGE.md` if the change affects what is handed to the judge.
4. Report the effect on the practice chats (`room-benchmark run`, before and after).

A rule change is developed against the practice chats and the development data only. Do not use the scored chats
or a held-out sample to tune it (see below).

## Benchmark rules

The scored chats in `benchmark/scored/` are the benchmark's exam. They are held back from the repository until
two people have labelled them and the labels are frozen, because anyone who reads the chats first cannot label
them blind ([`benchmark/README.md`](benchmark/README.md#not-published-yet)). The rules below apply from the day
they are published. The full rules are in [`benchmark/README.md`](benchmark/README.md); the ones a contributor is
most likely to meet:

- **Scored chats are not run before the labels are frozen.** `room-benchmark run --chats benchmark/scored`
  refuses to run unless the labels are `benchmark/labels/gold.jsonl` and `benchmark/FROZEN.sha256` verifies.
  Do not work around the guard, and do not publish numbers from a `--provisional` run as results.
- **No router is tuned on the scored chats**, and a scored chat is never edited to change a router's result.
- **A scored chat is written before any router runs on it**, and chat files have no answer field. No router code
  runs over the scored chats until their labels are frozen, not even to count; the one time it did is on record in
  `benchmark/README.md`. (The AI
  members' later turns in a chat still show most of the intended answers; see "What the chat files reveal" in
  `benchmark/README.md`.)
- **Held-out data stays held out.** A held-out sample is for checking a change after it is made, not for developing
  it, and reading its wrong answers one by one spends it. `benchmark/external/ambient/holdout/` was read that way on
  26 November and is development data now; the next check needs scenarios neither Ambient sample contains.
- **No real people, companies or customer text in test data.** This applies to practice chats, scored chats,
  test fixtures and examples in issues. Use invented names and `example.com`.
- **Saved runs are records.** Files under `benchmark/runs/` and the write-ups under `benchmark/results/` are
  not edited to change a number; a new run gets a new folder and a new write-up.

## Adding an adapter for another router

An adapter lets another router answer the benchmark's question through the `RoomRouter` interface in
`src/participation_router/routers.py`: a `name`, a `uses_model` flag, `reset()` (called at the start of each
chat) and `async choose(room, history, msg)` returning a `Choice` (the AI member names that reply, the number of
model calls, and a note; a note starting with `error` marks a failure, which is scored apart from decisions).

Follow the three existing adapters (`aurelio`, `maf`, `elizaos`):

1. Add `src/participation_router/adapters/<name>.py` with a module-level `routers()` function that returns the
   router objects to run. State in the module docstring which version of the upstream project is pinned, which
   of its modes is used, and which prompts or settings are the project's own and which are yours.
2. Pin the upstream dependencies in `adapters/<name>/` (a `requirements.txt`, or a `package.json` with a lock
   file). They must not become dependencies of the package itself. Changing a pin changes the router under
   test, so a pin bump comes with a new run.
3. Register the name for `--oss` in `_run` in `src/participation_router/benchmark.py`.
4. Add `tests/test_adapter_<name>.py`. The tests must make no network calls and must skip when the pinned
   dependencies are missing (`pytest.importorskip`).
5. Use the router as its project documents it. A router that cannot stay silent is run as shipped and, in a
   second row, with a "nobody" seat.

Maintainers of a project that already has an adapter here are invited to correct it: open an issue or a pull
request if the adapter does not use the project the way it is meant to be used.
