---
name: participation-router-integration
description: Integrate the participation-router library into a chat product where several people and several AI agents share a room. Use when a developer asks to add the router, to decide when an AI agent should reply in a group chat, to export their chats for it, or to measure whether it helps on their product. The work is writing the adapter from the product's messages to Room / AIMember / Message and measuring on the product's own chats, not writing new routing rules.
---

# Integrating participation-router into a chat product

You are working in a developer's own chat product. The library decides, for each message a person writes, whether any AI member should reply and which one. A judge model decides the hard cases. The rules in front of it are a cheap, optional first pass, and what they are worth on this product is unknown until it is measured on this product's chats.

Your job has two parts: write the **adapter** (the product's messages → `Room`, `AIMember`, `Message`, with the structured signals the product really records) and **measure**. Do not invent routing rules.

Background for every step: `docs/ADAPTING.md` (field mapping, rollout, failure behaviour, pitfalls) and `docs/INTEGRATING.md` (every field) in the library's repository.

## Setup

```bash
pip install "git+https://github.com/Quest1120/participation-router"   # Python 3.10+, no dependencies
room-benchmark --help && participation-router --help                  # both commands must be found
```

Copy `examples/adapter_template.py` from the repository into the product (the examples are not in the installed package). Work in a folder that is not committed, for example `router-eval/` with `router-eval/chats/` inside it. Never name the chats folder `scored`.

## Data rules, before anything else

- Message text stays on the developer's machine. The adapter, `profile`, the labelling page, `participation-router` and `room-benchmark run` without `--judge`, `--plain` or `--oss` make no network call.
- `--judge <spec>` and `--plain <spec>` send message text to that model provider, and `--oss <name>` sends it to the model or embedding provider that open-source router is set up with. Do not add any of the three until the developer has said which provider their users' messages may go to.
- Do not paste message text into your own output, commits or issue comments. The `room-benchmark profile` report holds counts only and is safe to show. If a chat file cannot be read, `profile` prints one error line instead of a report, and that line names the chat and the message id (or the line number): do not pass it on where chat names are private.
- Add the export folder to the product's ignore file before writing into it.

## Step a. Find how the product stores a chat

Read the schema, models and send path. Find each of these and note the file and field:

| Need | Look for |
|---|---|
| People and agents in a chat, with a stable id each | membership tables, a bot or agent flag |
| Which agents can reply (not every bot account) | agent registry; exclude notifiers and webhooks |
| Mentions as the product records them | mention entities, user ids in the message payload, UI mention chips |
| A reply to or quote of one message | `reply_to`, `quoted_message_id`; note separately how threads are stored |
| Agent work in progress, and who asked for it | runs, jobs or tasks with a requester, a start and an end |
| Timestamps and their time zone | column type; naive or aware; one clock or several |

Ask the developer only for what the code does not answer: which agents count, which chats may be exported, which signals users actually use.

**Check before moving on:** you can say, for each row, either where it is stored or "the product does not record this".

## Step b. Write the export adapter

Rewrite the first half of the template: the three functions marked REPLACE (`fetch_chats`, `to_room`, `to_messages`) and the helpers under them (`to_message`, `parse_ts`, `render_text`, `open_runs_for`). All of these read the shape of the template's invented export (its key names, ISO timestamps, a `runs` list), so each needs the product's own shape; a helper left as it is either raises on the first chat or, like `open_runs_for`, quietly returns nothing. Keep everything below the line "keep as it is": it reads only what the three functions return. Rules for the mapping:

- `fetch_chats`: export only chats with at least one AI member that can reply. A chat with none has nobody to route to; the template skips it, and `participation-router`, `room-benchmark page` and `room-benchmark run` refuse a folder that holds one. Keep each chat's name and message ids the same from one export to the next: labels are matched to messages by chat name and id.
- `mentions=`: fill it from the product's mention entities when it has them (`Mentions(ai=..., people=..., everyone=...)`); then rules 1 and 2 do not parse the text for `@`. Use `Mentions()` for "mentions nobody". Leave it `None` only when the product has no structured mentions.
- `Mentions.ai` entries: the member's name, its handle, or its `AIMember.ref`. A ref works only if `to_room` sets `ref=` on the member (the template then writes it to the room file). An entry that matches no AI member of the room is ignored without an error: the mention is lost and the message goes on to the later rules. `room-benchmark profile` counts these ("an AI entry matches no AI member") and warns.
- `quote_of`: only a reply to or quote of that one message.
- `open_runs`: only agents working for this sender, or in this message's task thread, at the time it was sent. Prefer the task thread (or a reply to the agent's message) when the product records one. Scoped to the sender alone, as in the template, every message the requester writes during the run goes to the working agent by rule 4 with no model call, including a `yes` that answers another person; when the product knows a message replies to another person, list no run on it. If the scope stays the sender alone, tell the developer, and in step e read the `rule 4` row of the "By deciding step" table.
- `sender`: the current display name looked up by stable id; `sender_is_ai=True` for agents' messages.
- Timestamps: all timezone-aware, converted in one place.
- A signal the product does not record stays empty.

```bash
python adapter_template.py router-eval/chats     # writes <chat>.room.json + <chat>.jsonl per chat
participation-router router-eval/chats           # replays every chat: one decision and its rule per message
```

Export into an empty folder: a chat that was renamed between two exports leaves its old files behind, and its messages would then be counted twice. Export chats that together hold at least 100 messages written by people; a person will label every one of them in step d.

**Check before moving on:** the replay runs without an error, and for five messages you pick by structure the printed rule is the one that structure calls for: a mention of an agent prints `rule 1`, a mention of a person only `rule 2`, a quote of an agent's message `rule 3`, a message its requester wrote during an agent's run `rule 4`, and a plain message with none of these `rule 5` (people talking, aimed at one of them) or `needs judge`. Also find one message the requester wrote to another person during a run: if it prints `rule 4`, the `open_runs` scope is the loose one described above.

## Step c. Profile, and fix the adapter

```bash
room-benchmark profile router-eval/chats          # add --json for a machine-readable report
```

Read the "Signals" block against what step a found, then the warnings.

- A signal the product has but the profile shows at 0%: the adapter is not mapping it. Fix and rerun.
- "carries structured mentions" should be 100% when the product has mention entities, and "mentions parsed from the text" 0%.
- "an AI entry matches no AI member" above 0, or "mentions an AI member" at 0% although people do mention agents: the `ai` entries are ids the room does not know. Pass names or handles, or set `ref=` in `to_room`.
- "has open_runs" on a large share of messages: runs are being listed room-wide. Fix the scope.
- "message earlier than the one before" above 0, or "timestamps look synthetic" is yes: fix the timestamp conversion or the sort order.

Show the developer the final profile, including "settled by the rules, no model" and "goes to the judge". Say plainly when the rules settle little: then the judge carries the work and each of those messages costs a model call.

**Check before moving on:** no warning is left that you cannot explain from how the product is used.

## Step d. A person labels the messages

```bash
room-benchmark page router-eval/label.html --chats router-eval/chats --lang en
```

Give `label.html` to the developer or a teammate who knows the product. It works offline, shows one message at a time and saves `<labeller>.jsonl` at the end. Then:

```bash
room-benchmark import <labeller>.jsonl <labeller> --chats router-eval/chats --root router-eval
# writes router-eval/labels/<labeller>.jsonl (prints nothing when it succeeds, except any notes the answers
# carry); every message from a person must have an answer
room-benchmark agree router-eval/labels/<a>.jsonl router-eval/labels/<b>.jsonl    # with two labellers
```

**You must not label.** Not a sample, not a first pass for the person to correct. Labels written by an agent measure how well the router agrees with that agent, not whether it suits the product. Two labellers who do not see each other's answers are better than one; report their agreement with the results.

**Check before moving on:** a label file written by a person exists for 100 or more messages. With fewer, continue only if the developer accepts that the result is rough, and say so in step e.

## Step e. Score against the reference policies

```bash
room-benchmark run --chats router-eval/chats --labels router-eval/labels/<labeller>.jsonl --out router-eval/results
```

This scores the router's rules against always silent, mention only, mention + follow-up, always default and round robin on the same labelled messages. The command stops with a one-line message when no label matches a message in the chats (the chats were exported again under other names or ids), and prints under the table how many labels matched nothing.

If the developer has a model key and has approved the provider, the key must be in the environment variable that provider's spec reads: `OPENAI_API_KEY` for `openai:<model>`, `ANTHROPIC_API_KEY` for `anthropic:<model>`, `SILICONFLOW_API_KEY` for `siliconflow`, `OPENROUTER_API_KEY` for `decision:<model>` without a base URL, and for `decision:<model>@<base_url>` the variable named with `--decision-key-env` (without it no key is sent to that address, and a server that needs one answers every decision with an error: `judge:http_401` under the table). The developer sets it in their own shell; do not ask for the key's value, print it or write it to a file. When the spec reads a key and it is not set, the command refuses to start; `decision:<model>@<base_url>` without `--decision-key-env` reads none, so it starts and sends no key.

```bash
room-benchmark run --chats router-eval/chats --labels router-eval/labels/<labeller>.jsonl \
  --judge openai:<model> --plain openai:<model> --out router-eval/results
```

`--judge` adds the router with a judge model; `--plain` adds one plain prompt per message asking a model whether an AI member should reply. `room-benchmark run --help` lists the other spec forms.

The output ends with a "By deciding step" table for the router's rules and one for each `--judge`: a row per rule that decided a labelled message, then the judge (with rules only: the messages the rules left open), each with its count of every result. Report these tables with the main one. If `open_runs` is scoped to the requester and not to a task thread, point out the `rule 4` row: how many messages it decided and how many were unwanted replies. `router-eval/results/details.jsonl` names the messages behind a row (`decided_by`).

Report the table as printed: right, unwanted reply, missed reply, wrong responder, error, and the interval. A row with a non-zero Error column did not get an answer from the model on those messages; the lines under the table give the reasons and their counts (for example `http_401`, `timeout`, `plain:unparsable`). Report those lines too, and do not read such a row as a result until the errors are gone. Do not summarise it into one number and do not leave rows out. If always silent or mention only does as well as the router, say exactly that; it is a result, and it may mean the product needs nothing more than its mention trigger. With under about 100 labelled messages, say that differences of a few points are noise.

## Step f. Decide with the developer

Bring the profile and the table, and settle three things together:

1. **Which rules to rely on.** Default: only the four that read a fact the product recorded: an AI member is mentioned (rule 1), only people are mentioned (rule 2), a quote of an AI member's message (rule 3), open work (rule 4). Each is on exactly when the adapter fills its field. Rule 5 answers "nobody" from timing and wording; keep it only if its row in the "By deciding step" table shows it is right here. `RouterConfig(people_talking_gap_s=0.001)` stops it from firing, and those messages go to the judge. A row of rules 1 to 4 with many wrong results is evidence to report to the developer, and the first thing to revisit is the adapter mapping for that rule's field (`mentions`, `quote_of`, `open_runs`): take the ids of the messages behind the row from `details.jsonl` and check, in the exported `<chat>.jsonl`, what the adapter put in the field. Do not write or edit rules.
2. **The windows in `RouterConfig`**: `followup_window_s` (default 120), `asker_gap_s` (600), `people_talking_gap_s` (180), `exchange_lookback` (6). Change one only for a reason seen in this product's timing; `room-benchmark profile router-eval/chats --config-json '{"followup_window_s": 300}'` shows what a change does to rule coverage.
3. **Which judge**: the model, the provider the users' text may go to, and the time the product can wait for a decision.

Write the decisions down where the developer keeps such notes.

## Step g. Wire the live path

For each message a person writes, build the `Message` with the same functions the export used (with `mentions=` when the product has structured mentions), pass the chat's earlier messages as `history`, and call `decide` (rules only) or `await decide_resolved(..., side_call=..., config=...)`.

Roll out in stages, each behind the product's own switch:

1. **Record only.** Log the decision next to what the product actually did (`build_record` + `record_to_dict`). Change no behaviour.
2. **Add only.** The router may add a reply the product's existing trigger would not have made. It never removes one.
3. **Full control.** The router's decision is the only trigger.

Move a stage forward only when the developer asks, after they have read the records of the stage before. `docs/ADAPTING.md` has a suggested record line, what the router returns when the judge call fails or times out, a data-disclosure paragraph to adapt, and the pitfalls to check the live path against (sections 4 to 7).

## Do not

- Do not write new routing rules from a handful of examples. Fix the adapter, change a window, or leave the case to the judge.
- Do not map a thread reply to `quote_of` unless the reply really quotes that one message.
- Do not set `open_runs` to every run that is open in the room.
- Do not route messages written by AI members or other bots.
- Do not report a number without the always-silent row beside it.
- Do not label messages yourself, and do not state an accuracy figure that the `run` table did not print.
