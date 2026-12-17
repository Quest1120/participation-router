# Changelog

All notable changes to this project are recorded in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). No version has been released
yet; the package version in `pyproject.toml` is `0.1.0.dev1`.

The entries below were written during the development history before the first public commit, which is not
published. "Changed", "before" and "no longer" in them compare with earlier development states, not with anything
that was released.

## [Unreleased]

Everything in the repository so far (development from 2026-11-17).

### Changed

- The benchmark docs now say how the scored chats were labelled: one person per message, compared with the authors'
  answers, with a maintainer deciding the 26 that differed. They said before that two people would label every message.
  The docs also record two provisional runs on the scored chats in December 2026, before the labels were frozen.
- A shorter README with two pictures. The rules, the reference, the comparison with other routers, the status and
  roadmap, the benchmark and the results moved to `docs/HOW_IT_DECIDES.md`, `docs/REFERENCE.md`,
  `docs/COMPARISON.md`, `docs/STATUS.md`, `benchmark/ROOM_BENCHMARK.md` and `benchmark/RESULTS.md`, with links
  adjusted and no figures changed. Sections that repeated other docs were cut.

### Added

- Results on the full Social AI Ambient Bench (1,212 scenarios) with a decision model as the judge: the write-up
  `benchmark/results/ambient-full-2026-12-04.md` and the saved run in `benchmark/runs/ambient-full-2026-12-04/`. The
  README shows these numbers.
- `room-benchmark run --decision-key-env VAR`: the environment variable that holds the key for
  `--judge decision:<model>@<base_url>`, so a decision model can be measured on a server other than OpenRouter that
  needs a key. The key goes only to that base URL: `decision:<model>` without one keeps reading
  `OPENROUTER_API_KEY`. With the option, a run whose decision judges name more than one base URL is refused, and so
  is a base URL that is neither https nor plain http to this machine. Without the option no key is sent to a base
  URL, as before. `llm.decision_call_from_spec(spec, key_env=...)` takes the same variable name; it is used only for
  a spec with a base URL.

- Results by deciding step. `room-benchmark run` and `room-benchmark merge` end with one table for each
  `participation-router` row: a line per rule that decided at least one scored message, in rule order, then the
  judge (for the rules-only router, the messages the rules left open), with the number of messages and the count
  and share of each result. A message is counted once, by its first run, as in the main table. `details.jsonl`
  rows of these routers gain `decided_by`, one entry per run (`rule N`, `needs judge` or `judge`), and `--save`
  files gain a `decided_by` key. `routers.Choice` has a new optional field `decided_by`, which only
  `ParticipationRouter` sets, so a judge call that failed (its note is `error:judge:...`) is still counted in the
  judge's line, as an error. Other routers record nothing, and a results file written before this change loads and
  prints exactly the tables it printed before.
- Host signals. `Message.mentions` takes a `Mentions(ai=(), people=(), everyone=False)`: the mentions the host
  already knows (user ids, mention chips). When it is set, rule 1, rule 2 and the @all case use it instead of
  reading @handles from the text, for the message being routed and for history messages alike; an empty
  `Mentions()` means the message mentions nobody. Names used as an address are still read from the text (rule 5,
  and the quote hand-over of rule 3). `ai` entries are matched to current AI members by ref, handle or name
  without regard to case, and once more without a leading "@" (entries that match none are ignored;
  `router.unmatched_ai_mentions` returns them), any `people` entry makes the message addressed to people
  (rule 2), and `everyone` is the @all. `router.message_mentions` is the one function that chooses between the
  two sources.
- `RouterConfig(followup_window_s=120, asker_gap_s=600, people_talking_gap_s=180, exchange_lookback=6,
  at_all_handles=...)`, passed as `config=` to `decide`, `collect_signals`, `decide_resolved`, `judge_inputs`,
  `validate_input`, `mention_followup_baseline`, `build_record` and `routers.ParticipationRouter`. Without one the
  module constants apply and every decision is unchanged. The reason of a rule 6 decision shows the configured window.
- Chat files: a message line may carry `"mentions": {"ai": [...], "people": [...], "everyone": false}`. An unknown
  key or a wrong value type is a `ValueError` that names the chat and the message id. An AI member in a room file
  may carry `"ref"`, so a `mentions.ai` entry can be the host's stable id. `room-benchmark check` accepts and
  checks the `mentions` field.
- `validate_input` raises `TypeError` for a `Message.mentions` that is not a `Mentions` (or whose `ai` / `people` is
  a single string) and for a `config` that is not a `RouterConfig`, and `ValueError` for a window or look-back that
  is not greater than 0 and for an `at_all_handles` entry that is empty or starts with "@".
- Top-level imports: `Mentions`, `RouterConfig`.
- `room-benchmark profile <folder>` (`participation_router.profile`): counts, shares and time statistics of a
  folder of chats, with no message text, names or ids in the report: which signals the messages carry, how the
  timestamps are spaced, what share each rule settles and what share goes to the judge, and warnings (among them
  structured mentions of an AI member that match no member of the room). `--json` and `--config-json`. When a chat
  file cannot be read, the error line names the chat and the message id.
- `room-benchmark run --plain <spec>` and `routers.PlainPrompt`: one plain prompt per message asking a model
  whether an AI member should reply, with no rules. Only the reply NOBODY counts as nobody; an empty reply and a
  reply that is not exactly one member are errors (`error:plain:empty`, `error:plain:unparsable`).
- `routers.AlwaysSilent`, a baseline that never replies.
- `docs/ADAPTING.md` (the adapter from a product's messages to the router's types, measuring, rollout, failure
  behaviour, pitfalls), `examples/adapter_template.py` (a runnable adapter to copy) and
  `skills/participation-router-integration/SKILL.md` (the same steps for a coding agent). The source distribution
  includes `skills/`.
- Decision-model judge (`participation_router.decision`): `build_decision_request` asks one typed `choice` question
  (the AI members, "a person", "nobody") and one yes/no question per AI member; `read_decision` takes the top option
  (no threshold, ties toward silence) and adds members whose yes probability is at least 0.975. An answer that
  does not cover exactly the offered options, or whose probabilities do not sum to 1, is a failure.
  `decide_resolved` takes it as `decision_call`, with the LLM `side_call` as its fallback and an optional
  escalation (`escalate_below`, off by default); the reading is on `decision.signals["decision"]`.
- Records store a decision-model judge's additional responders by member ref.
- Top-level imports: `DecisionCall`, `DecisionReading`, `build_decision_request`, `read_decision`, `judge_inputs`.
- `systemone_decision_call` and `decision_call_from_spec` (`participation_router.llm`), standard library only.
- `room-benchmark run --judge decision:<model>[@<base_url>]` and `--decision-provider` (zero data retention by
  default when no base URL is given); saved runs and `details.jsonl` carry each judged message's reading,
  including every option's probability.
- Top-level import: `systemone_decision_call`.
- Saved runs of a decision-model judge on the four development sets (`benchmark/runs/decision-judge-2026-12-01/`),
  with `rescore.py` and `input_differences.py`; the numbers and their limits are in `docs/JUDGE.md`.
- `docs/INTEGRATING.md`: a guide for hosts. It covers every input and output field, the judge's model call and how its
  API keys are read, how to wrap local agents as AI members, and a checklist.
- `examples/local_agents.py`: a terminal chat that routes between two local coding agents (Claude Code and the
  Codex CLI). `--demo` runs a scripted chat with no model, and CI runs that too. `--judge` adds a judge model, and
  `--run` runs the chosen agent's command.
- `validate_input` (and so `decide` and `decide_resolved`) rejects a room where two AI members share a name, ignoring
  case and surrounding spaces. Decisions list members by name, so the host could otherwise resolve a responder to the wrong agent.

- Router: structural signals, eight ordered rules and a mention parser (`participation_router.router`). The
  rules decide without a model call when the structure of the conversation is clear and hand the rest to a
  judge.
- Judge: one multiple-choice question put to a caller-supplied model call, with a confidence threshold and a
  fail-safe that routes to nobody on any failure (`participation_router.judge`, `docs/JUDGE.md`).
- Model adapters for the judge: OpenAI-compatible endpoints, SiliconFlow and Anthropic
  (`participation_router.llm`).
- Decision records and a mention + follow-up baseline for comparison (`participation_router.records`,
  `participation_router.baselines`).
- Replay tool `participation-router` and four practice chats (`chats/`).
- Room Benchmark: the `room-benchmark` command (`check`, `sheet`, `import`, `agree`, `gold`, `freeze`, `run`,
  `merge`), scoring with five results per message, baseline routers, and 20 scored chats with a coverage plan
  (`benchmark/`). The scored chats themselves are published once their labels are frozen; see "Changed".
- Tooling to build gold labels from two sets of answers and to freeze them: `room-benchmark run` refuses to run on the scored chats
  until the labels are frozen, unless `--provisional` is given.
- Adapters that run three open-source routers in the benchmark: Aurelio Semantic Router, Microsoft Agent
  Framework group chat and elizaOS shouldRespond (`participation_router.adapters`, pinned dependencies in
  `adapters/`).
- Loader for Social AI Ambient Bench and two converted 100-scenario samples, development and held-out
  (`participation_router.external.ambient`, `benchmark/external/ambient/`).
- Results write-ups and the saved runs they quote: the practice chats and the Ambient outside check
  (`benchmark/results/`, `benchmark/runs/`).
- `scripts/official_run.sh`, a results summary table (`participation_router.summary`) and a write-up template
  for the scored-chat run.
- Continuous integration: lint, unit tests, practice-chat replay, the quickstart example, the scored-chat
  check and a rules-only benchmark run on Python 3.10 to 3.13; a job that builds the package and tries the
  installed wheel; a job that runs the elizaOS bridge tests with its pinned packages.
- Top-level imports: `AIMember`, `Message`, `Room`, `Decision`, `decide`, `decide_resolved`, `validate_input`,
  `parse_mentions`, `JudgeVerdict`, `SideCall`, `build_record`, `DecisionRecord`, `record_to_dict`, the model
  adapter factories, and `participation_router.__version__`.
- `PARTICIPATION_ROUTER_ELIZAOS_DIR`: where the elizaOS adapter looks for its bridge when the package is not
  run from a checkout.
- `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue and pull request templates, and a release
  workflow that is not yet connected to PyPI.
- Side checks on two public data sets, with converters: CLINC150 (which member takes a request) and When2Speak
  (whether to reply at all) (`participation_router.external.clinc150`, `participation_router.external.when2speak`,
  `benchmark/external/`), and the three open-source routers run on the capability-library cases.
- `benchmark/tools/reveal.py`, which shows a chat one message at a time for labelling, and answers to the
  capability-library cases rechecked with it (`labels/gold-sequential.jsonl`).
- Development cases: 76 messages in three one-person chats (`benchmark/solo-room/`) and 117 messages in five
  chats where one message names several members or quotes an earlier one (`benchmark/names-and-quotes/`).
- `room-benchmark page`: a single-file labelling page that shows each chat one message at a time, and
  `room-benchmark import` for the answers it exports. A second open copy of the page stops rather than overwrite
  the progress of the copy that is further along, and the page warns when the browser refuses to keep progress.
- `room-benchmark page --lang en`: the labelling page with its instructions in English, and English labelling
  instructions (`benchmark/labels/sheets/labelling-instructions.md`). The chats, the stored progress and the
  exported answers are the same as the Chinese page's.

### Changed

- `llm.systemone_decision_call` with a `base_url` other than OpenRouter's and no `api_key_env` sends no key; before, it
  sent `OPENROUTER_API_KEY` to that address. Pass `api_key_env` to send a key there. The System One and
  OpenAI-compatible adapters no longer follow HTTP redirects: urllib resent the `Authorization` header to the new
  address, so a key could reach a host it was not meant for. A redirect is now a failed call (`http_30x`).

- `room-benchmark profile`: when a chat file cannot be read, the error line now names the chat and the message id
  (the line number when the line has no readable id, or the file when the fault is not in one message) for every
  kind of fault, a `text` that is not a string included; before, only a bad `mentions` object was located.
- `participation-router`: the sender, decision and expected columns are as wide as their longest value, so a long
  name or several responders no longer break the table, and a chat in which no message carries `expect` ends with a
  sentence that says nothing was checked instead of "0/0 routed messages match". A chat file that cannot be read
  gives the same one-line error as `room-benchmark profile` (exit 2) instead of a traceback.
- The unknown-provider message of `--judge` and `side_call_from_spec` also lists `decision:<model>[@<base_url>]`.
- `examples/adapter_template.py` stops with a one-line message, before it writes any file, when two chats would be
  written to the same file name, instead of overwriting the first (any other error in the mapping functions shows
  with its traceback); its comments and `docs/ADAPTING.md` (pitfall 6) describe what rule 4 does
  with a requester's messages to other people during a run.
- Documentation: `benchmark/runs/README.md` says what the commit codes in the write-ups name and what can be
  recomputed; the README states the denominator of the practice-chat figure and what the current rules settle on
  chats A–C; the decision-record text no longer says corrections are detected (the `correction` field is for the
  host to fill in).
- Removed `benchmark/runs/charts/practice-vs-ambient.png`, a chart of the superseded 19 November numbers.
- The scored chats (`benchmark/scored/`), their situation tags (`benchmark/labels/situations.jsonl`) and the
  labelling sheet and pages generated from them are held back from the repository until
  the labels are frozen. `benchmark/README.md` says what is held back and why.
- In a copy of the repository without the scored chats, `room-benchmark check`, `sheet`, `gold` and `freeze`,
  `page` and `import` without `--chats`, and `run`, `profile` and `participation-router` when pointed at
  `benchmark/scored`, print one line that says so and exit with code 2. `run`, `merge` and
  `python -m participation_router.summary` do the same for the scored chats' missing `labels/gold.jsonl`. The line
  is given only for the repository's benchmark folder, recognised by its `coverage.csv`: a folder or chat of your
  own, whatever it is called, gets the usual message about what is missing. With the chats in place nothing changes.
- `python -m participation_router.summary` stops with a one-line message (exit 2) when the `--labels` file does not
  exist, instead of a traceback.
- `scripts/official_run.sh` stops before its first step when the chats folder holds no chats.
- CI runs `room-benchmark check` only when the scored chats are present.
- `room-benchmark run` prints six routers by default (this router with rules only, and five baselines), not five:
  "always silent" is the last row.
- The results table has a new last column, "Right, 95% interval" (Wilson), and a list of lines under it: what each
  model router sent to a model, how often always silent is right, a warning under 100 messages, and for each
  router with errors the count of each reason. `details.jsonl` rows and files written with `--save` carry the
  error notes (`errors`), and saved files carry `model_messages`.
- `room-benchmark run` scores only labels that name a message a person wrote in the chats. It stops (exit 2) when
  none does, and when some do not it says how many labels matched nothing and how many messages have no label;
  before, every router scored 0% on such a file with no message.
- `room-benchmark run --judge` / `--plain` stop (exit 2) before any message is routed when the API key's
  environment variable is not set; before, the table showed every decision as an error with no reason. The
  model adapters carry the variable's name as `requires_env`.
- `participation-router`, `room-benchmark page` and `room-benchmark run` stop with a one-line message that names
  the chat when a room has no AI members, instead of a traceback at the first message.
- `participation-router` reads chats whose file name holds a dot (`proj.alpha.room.json`).
- `judge_inputs` is public: the judge's arguments for a message, as `decide_resolved` builds them. The LLM judge's
  prompt is unchanged byte for byte (tests compare hashes over every judged message in the repository's chats).
- `run_judge` takes `timeout` (default 3 s, as before). `JudgeVerdict` has two optional fields, `probabilities`
  and `member_yes`, set only by a decision model; they are not compared.
- README: the Anthropic adapter example passes `min_timeout=60`; without it the call mostly times out at the judge's
  3-second budget and nobody acts. The "Why" comparison adds agents that gate themselves (elizaOS `shouldRespond`).
- Rules 5 and 7 hand a message over to the judge unless the structure shows that a person is addressed; rule
  5 settles only an address form and has a bounded look-back. The judge prompt names the message to classify.
- Benchmark scoring counts router errors apart from decisions.
- Twelve messages in the scored chats were rewritten to read more naturally, before labelling.
- `decide()` and `decide_resolved()` check their input first (the check is public as `validate_input`). They
  raise `TypeError` for arguments of the wrong type and `ValueError` for an AI member's own message, a room with
  no AI members, a handle that is empty or starts with `@`, two AI members whose handles differ only in case, and
  timestamps that mix timezone-aware and naive values. Handles are matched without regard to case.
- `participation-router` and `room-benchmark` print a one-line message and exit with code 2 when a chat,
  label or bridge path is missing, instead of a traceback. The chats and benchmark data are in the
  repository, not in the installed package.
- A judge given as `openai` with no model name is rejected instead of calling the endpoint with an empty one.
- `ambient metrics` adds the file name to a router name that occurs in more than one input file.
- The Ambient samples carry the dataset's notice that the data must stay out of training corpora, with its canary
  GUID: a `"_notice"` key in every room file and on every message and label line. `ambient convert` writes it. The
  readers ignore the key, and the saved results recompute unchanged.
- A `NOTICE` file names the copyright holder, "The participation-router authors" (also the `authors` of the
  package), and the licences of the three datasets under `benchmark/external/`. It ships in the sdist and wheel.
- Capability-library labels: the `capability` values are reworded as short descriptions of what each message tests,
  and no longer repeat an example request in brackets. No answer changed.
- One person alone in a room: the judge is told so in place of the people-talking and new-team lines. If it
  answers "a person" or is unsure, the default member takes the message; a confident "nobody" and a failed call
  still give nobody. Signals carry `solo_person`, `fallback_member` and `fallback_used`.
- Mention parsing: an `@` inside a fenced code block or a link is not a call; an `@` written straight after
  Chinese text and the full-width `＠` are; `@here`, `@channel`, `@全体成员` and `@全员` address everyone;
  `@Maya` reaches "Maya Chen".
- Rule 6 treats a message as a follow-up only when the person the AI member just answered writes again; a
  message after an AI member that spoke on its own, with no person shortly before it, may be a follow-up from
  anyone.
- When the judge is needed, signals carry `judge_context`: `at_all`, `people_talking`, `follow_up`, `new_team`,
  `unclear`, or `solo_person`.
- A quote of, a follow-up to, or open work by a member that has left the room or was renamed no longer names it
  as the responder.
- The judge is shown the message a person quotes and the names of attached files.
- A semicolon no longer counts as a question mark. A `history` that already holds the new message is accepted.
- Rule 3 gives way when the text hands a quoted message to someone else: it speaks to another AI member by name,
  or addresses a person by name. Signals carry `quote_handed_on`.
- `room-benchmark import` takes a labeller's name made of lower-case letters, digits, `-` and `_` only, and not
  the name of a file that lives in `labels/` (`author`, `gold`, `situations`, `disagreements`). It recognises the
  labelling page's export by content, takes `--chats` for a page made with `page --chats`, and prints the answers
  that carry a note.
- Label and chat files are read by line feed only, so a note may hold U+2028 or U+2029; the import writes them
  escaped.

### Not yet done

- The labels of the scored chats are not frozen yet, so the chats are not in the repository and there
  are no official scored-chat results.

[Unreleased]: https://github.com/Quest1120/participation-router/commits/main
