# Adapting the router to your product

This page is for a developer, or a coding agent working for one, who is adding the router to an existing chat product. [`INTEGRATING.md`](INTEGRATING.md) lists every input and output field. This page is about the part that decides whether the integration works: the **adapter**, the code that turns your product's messages into `Room`, `AIMember` and `Message`.

Two things to keep in mind while reading.

- **The model decides the hard cases.** The rules are a cheap first pass. They settle a message only when a structural fact settles it: a mention, a quote, an agent's open work, two people talking to each other. Everything else goes to the judge model.
- **What the rules are worth on your product has to be measured on your chats.** On chats where people mention and quote a lot, the rules settle a large share with no model call. On chats where they do not, the rules settle almost nothing, and a policy that never replies can score as well as any router (the README's [Results so far](../README.md#results-so-far) has an example of each). Neither can be known in advance.

So the work is not writing new routing rules. It is writing the adapter carefully, then measuring. A step-by-step version of this page for a coding agent is in [`skills/participation-router-integration/SKILL.md`](../skills/participation-router-integration/SKILL.md), and a runnable adapter to copy is [`examples/adapter_template.py`](../examples/adapter_template.py).

- [1. The mapping, field by field](#1-the-mapping-field-by-field)
- [2. Structured mentions and your own time windows](#2-structured-mentions-and-your-own-time-windows)
- [3. Measure before you switch anything on](#3-measure-before-you-switch-anything-on)
- [4. Rolling out in three stages](#4-rolling-out-in-three-stages)
- [5. Timeouts and what happens when the judge fails](#5-timeouts-and-what-happens-when-the-judge-fails)
- [6. Telling your users what is sent where](#6-telling-your-users-what-is-sent-where)
- [7. Integration pitfalls](#7-integration-pitfalls)

## 1. The mapping, field by field

Each field feeds one rule or the judge. A field mapped loosely does not raise an error. It makes a rule fire on messages it should not, with full confidence and no model call to catch it. When your product does not record a fact, leave the field empty: the rule that reads it then never fires, and those messages go to the judge.

| Your product has | Router field | Read by | If it is mapped loosely |
|---|---|---|---|
| The people in the chat, by display name | `Room.people` | Rule 2 and rule 5 (a name in the text that addresses a person), the judge | A missing person: `Tom, can you check?` is no longer seen as addressed to a person and goes to the judge. An agent listed here and not as an AI member: an `@` of it is read as addressed to a person, and nobody acts (rule 2). |
| The agents that can reply in this chat now | `Room.ai_members` | Every rule; only these can be chosen | An agent that has left stays listed: it is chosen and your code has nothing to run. A bot that never replies to people (a build notifier, a webhook) listed here: the judge is offered it as a choice. |
| An agent's current display name | `AIMember.name` | Matching `sender` of its messages, mention entries, `open_runs`; the names in `Decision.responders` | History rows that carry the old name after a rename: quotes of, follow-ups to and open work by that agent settle nothing (see [pitfall 3](#7-integration-pitfalls)). |
| What people type after `@` | `AIMember.handle` | Rule 1 when mentions are parsed from the text | Unused when you pass `Message.mentions`, but still required, non-empty and unique in the room ignoring case. |
| A one-line description of the agent | `AIMember.description` | The judge only | Empty or vague: the judge picks between agents on their names alone. |
| The chat's general assistant, if it has one | `AIMember.default` | Rule 7 (a chat that has never had an AI reply), the one-person fallback | No default: the new-team hint never applies and a person alone in a chat gets no fallback. More than one: only the first is used. |
| The agent's stable id | `AIMember.ref` | Decision records; also accepted as a `Mentions.ai` entry | Left empty: records fall back to the handle, a rename splits one agent's records in two, and a `Mentions.ai` entry given as that id matches nobody. |
| Message id | `Message.id` | Quote look-up; removing the new message from `history` | Ids that differ between your send path and your store (a client id and a server id): the new message is not recognised in `history` and is read as its own previous message. Ids reused in one room: the wrong message is removed or quoted. |
| Send time | `Message.ts` | Rules 5 and 6 (the 180 s, 120 s and 600 s windows) | See [pitfall 4](#7-integration-pitfalls): mixed aware and naive values raise; values in two time zones written as naive do not raise and move every window by hours. |
| Author | `Message.sender`, `Message.sender_is_ai` | Every rule | `sender_is_ai` taken from "is a bot account" when some bots are not agents: their posts count as AI messages, which ends "people talking", hides a follow-up to the agent that answered just before, and marks the chat as no longer new. |
| The text the person saw | `Message.text` | The judge; rule 5 and the quote hand-over (names in the text); rules 1 and 2 only when `mentions` is `None` | Raw storage text with mention tokens such as `<@U3>` in it: the judge and anyone labelling the chat read an id where the person saw a name. Show each token as `@Display Name`. |
| Mention chips, user ids in mention entities | `Message.mentions` | Rules 1 and 2, the `@all` case | See [section 2](#2-structured-mentions-and-your-own-time-windows). `None` when your product has entities: the text parser guesses, and can disagree with what your UI showed. |
| A reply to, or a quote of, **one** message | `Message.quote_of` | Rule 3: a quote of an agent's message goes to that agent, no model | A thread root, or "the last message in this thread", mapped here: every message in a thread an agent started is sent to that agent. Map it only when the person chose that one message to reply to or quote. |
| File names attached | `Message.attachments` | The judge (names only) | Low risk. Pass names, not contents or signed links. |
| An agent's work in progress **for this sender or thread** | `Message.open_runs` | Rule 4: that agent continues, no model | Every run that is open in the room listed on every message: `lunch anyone?` is handed to the busy agent. List a run only on messages from the person who asked for it, or better, only inside that task's own thread: see [pitfall 6](#7-integration-pitfalls). |
| The earlier messages of the chat | `history` | Rules 3, 5, 6, 7 and the judge's context | See pitfalls 1 and 2. |

The template shows one way to write each of these: `to_room`, `to_message` and `open_runs_for` in [`examples/adapter_template.py`](../examples/adapter_template.py).

## 2. Structured mentions and your own time windows

### `Message.mentions`

A chat product usually knows who a message mentions: the user picked a name from a menu and the message carries a user id. Pass that, and the router uses it **instead of** parsing `@handles` from the text.

```python
from datetime import datetime, timezone

from participation_router import AIMember, Mentions, Message, Room, decide

room = Room(
    people=("Ines Okafor", "Jonas Weller"),
    ai_members=(AIMember("Helper", "helper", "the team's general assistant", default=True, ref="B1"),
                AIMember("Ledger", "ledger", "works with invoices and budgets", ref="B2")),
)
sent_at = datetime(2026, 3, 2, 9, 0, 5, tzinfo=timezone.utc)
msg = Message("1001", sent_at, "Ines Okafor", False, "can you total the March invoices?",
              mentions=Mentions(ai=("B2",)))          # the host's mention entity; no "@" in the text
decision = decide(msg, room, [])                      # [] = no earlier messages
print(decision.decided_by, decision.responders)       # rule 1 ['Ledger']
```

`Mentions` is a frozen dataclass with three fields.

- `ai`: the AI members mentioned. Each entry may be a member's ref, handle or name; it is matched ignoring case, ref first, and once more without a leading `@` if it matched nothing as written. An entry that matches no current AI member is ignored, without an error: the usual cause is an id passed here that was not set as that member's `AIMember.ref`. `router.unmatched_ai_mentions(msg, room)` returns such entries, and `room-benchmark profile` counts the messages that have one.
- `people`: the people mentioned, by whatever label you have. The entries are not checked against `Room.people`: any entry means the message is addressed to people, and with no AI member mentioned that is rule 2, nobody acts.
- `everyone`: the message addresses the whole chat (your product's `@all`, `@channel`, `@here`).

Three things follow from "instead of".

- `Mentions()` with nothing in it says "this message mentions nobody" to rule 1, rule 2 and the `@all` case. A literal `@helper` typed in the text is then not a mention for those three. If your product treats a typed handle as a mention even without a chip, that is your rule to apply: add it to `ai` yourself (`parse_mentions(text)` from the package returns the handles found in a text).
- `mentions=None` means "parse the text", which is the behaviour without this field. Do not mix the two in one chat without a reason: set `mentions` on every message your product has entities for, history messages included.
- The text is still read for other things, whatever `mentions` holds. The judge reads it. Rule 5 looks for a person's name used as an address (`Tom, ...`, and also `@Tom ...`: an `@` in front of a person's name counts as addressing that person). The quote hand-over of rule 3 looks for an AI member's name or handle that opens the message, closes it after a comma, or carries an `@`: a quote of one agent's message with `@helper tighten this` in the text is not settled by the quote. Keep the text as the person saw it.

In chat files a message line carries the same thing as `"mentions": {"ai": [...], "people": [...], "everyone": false}`. Write `ai` entries as names or handles, or as refs when the room file gives each AI member its `"ref"` (an optional key next to `name` and `handle`; the adapter template writes it). A ref the room file does not carry matches nobody.

### `RouterConfig`

The rules use four numbers and one set of words. `RouterConfig` replaces them for a product whose chat moves at another pace:

```python
from participation_router import RouterConfig, decide_resolved

config = RouterConfig(followup_window_s=300, people_talking_gap_s=120)
decision, verdict = await decide_resolved(msg, room, history, side_call=side_call, config=config)
```

| Field | Default | What it sets |
|---|---|---|
| `followup_window_s` | 120 | How long after an AI reply its asker's next message counts as a follow-up (rule 6). The judge still decides; the window only chooses what the judge is told. |
| `asker_gap_s` | 600 | A person who wrote longer than this before an AI message is not treated as the one it answered. |
| `people_talking_gap_s` | 180 | The longest gap between two people's messages that still counts as people talking (rule 5). |
| `exchange_lookback` | 6 | How many messages back an exchange between two people is followed (rule 5). |
| `at_all_handles` | `all`, `everyone`, `here`, `channel`, `所有人`, `全体成员`, `全员` | The `@` words that address everyone, each written without the `@` (`"team"`, not `"@team"`). Only read when mentions are parsed from the text. |

Pass the same `config=` to `decide`, `decide_resolved` and `build_record`. With no config, or `None`, every decision is what it was before the field existed. A window that is not greater than 0 raises `ValueError`, and so does an `at_all_handles` entry that is empty or starts with `@`.

There is no switch per rule. Rules 1 to 4 each read one adapter field, so a rule is on exactly when you fill its field: `mentions` (or `@` in the text) for rules 1 and 2, `quote_of` for rule 3, `open_runs` for rule 4. Rule 5 is the one rule that says "nobody" from timing and wording alone. If your measurement shows it silencing messages that wanted a reply, a `people_talking_gap_s` shorter than any real gap (for example `0.001`) stops it from firing, and those messages go to the judge.

## 3. Measure before you switch anything on

The order matters, and each step has a command. All of them read chat files on your own machine.

1. **Export a sample of real chats** with your adapter to `<chat>.room.json` + `<chat>.jsonl`. Export only chats that have at least one AI member: a chat with none has nobody to route to, and the replay tool, `room-benchmark page` and `room-benchmark run` stop with a message that names it. Keep chat names and message ids the same from one export to the next, because labels are matched to messages by them. Do not name the folder `scored`: `room-benchmark run` treats a folder of that name as this repository's own benchmark and refuses other labels.
2. **`room-benchmark profile <folder>`** prints counts and shares only: how many messages carry each signal, how the timestamps are spaced, what share each rule settles and what share goes to the judge, and warnings. The report contains no message text, names or ids, so it can be shared with whoever is helping you. (When a chat file cannot be read there is no report; the one error line printed instead names the chat and the message id at fault, or the line number when the line has no readable id.) Read it against what you know about your product: if people quote-reply all day and "has a quote" is 0%, the adapter is wrong, not the chats.
3. **A person labels the messages**: `room-benchmark page label.html --chats <folder> --lang en` writes one offline HTML file that shows a chat one message at a time; the labeller answers "which AI members should reply?" for each. Every message written by a person in the folder must be answered before the file can be imported, so size the sample to what a person will finish; 100 or more is the point where differences start to mean something. The labels must come from people who know the product. Labels written by a model, including the coding agent doing the integration, measure agreement with that model.
4. **`room-benchmark run --chats <folder> --labels <labels.jsonl>`** scores the router's rules against reference policies on the same messages: always silent, mention only, mention + follow-up, always the default member, round robin. With `--judge <spec>` it adds the router with a judge model, and with `--plain <spec>` a single plain prompt asking a model whether an AI member should reply. Those two send message text to the model provider you name, and read its API key from the environment (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `SILICONFLOW_API_KEY`, or `OPENROUTER_API_KEY` for a decision model on OpenRouter; for one on another server, `--judge decision:<model>@<base_url>` with the variable named by `--decision-key-env`); without a key the command reads, it refuses to start (`decision:<model>@<base_url>` without `--decision-key-env` reads none: it starts and sends no key). `--oss <name>`, which adds one of the open-source routers this repository compares itself with, also sends message text out: to the model or embedding provider that router is set up with. The command stops when no label matches a message of the chats, and says under the table how many labels matched nothing and, for each router that failed on some messages, why. The output ends with one "By deciding step" section for the router's rules and one for each `--judge`: a row per rule that decided at least one labelled message, then the judge (or, with rules only, the messages the rules left open), with the count of each result. A rule's row shows how often that rule was right when it decided. With `--out <folder>` the same information is in `details.jsonl` per message, as `decided_by`, a list with one entry per run.

Read the table honestly. "Always silent" is the floor: when most labelled answers are "nobody", it is right most of the time, and a router is worth running only where its replies are wanted often enough to beat it. If mention only does as well as the router with a judge, your users address agents explicitly and the simple policy may be all you need. With fewer than about 100 labelled messages, a difference of a few points is noise; the table prints an interval for that reason.

## 4. Rolling out in three stages

| Stage | The router | Your product | Move on when |
|---|---|---|---|
| **Record only** | Decides on every message a person writes; the decision is logged | Does exactly what it did before | Records exist for a few days of real traffic, a person has read the rows where router and product differ, and the differences look like improvements more often than mistakes |
| **Add only** | May add a reply to a message your existing trigger would have left unanswered | Still replies wherever it did before; the router never removes a reply | Added replies are rarely unwanted (ask the people in the chats, or label a sample) |
| **Full** | Its decision is the only trigger | The old trigger is removed or bypassed | — |

Record only with `decide` alone (rules, no judge) costs nothing and sends nothing anywhere; it tells you what share the rules settle on live traffic. Record only with a judge calls the model on the messages the rules hand over, so the disclosure in [section 6](#6-telling-your-users-what-is-sent-where) already applies at this stage.

### A record line

`build_record` returns the decision as a `DecisionRecord`: the message id, the responders by ref, mode, tier, the rule or judge that decided, the reason, the signals, the judge's confidence and reason, timings you pass in, and what the mention + follow-up baseline would have done on the same message (`baseline_responders`, `baseline_mode`, `baseline_match`). `record_to_dict` adds your own columns. Add at least the stage, what your product actually did, and whether the router's decision was acted on:

```python
record = build_record(msg, room, history, decision, judge=verdict, decide_ms=elapsed_ms, config=config)
row = record_to_dict(record, room_id=room_id, stage="record_only",
                     product_responders=["B2"],     # what your own trigger did, by the same refs
                     acted=False)                   # record only: the decision changed nothing
```

```json
{"message_id": "1001", "responders": ["B2"], "mode": "reply", "model_tier": "balanced", "decided_by": "rule 1",
 "reason": "@-mentioned: Ledger", "signals": {"mentioned_ai": ["B2"], "people_talking": false, "new_team": true, "...": "..."},
 "judge_confidence": null, "judge_reason": null, "decide_ms": 0.1, "judge_ms": null, "judge_cost_usd": null,
 "baseline_responders": ["B2"], "baseline_mode": "reply", "baseline_match": "agree", "switch": "router",
 "correction": null, "room_id": "launch-planning", "stage": "record_only", "product_responders": ["B2"], "acted": false}
```

`correction` is `null` in every record the library builds: it does not detect corrections. The field is there for you to fill in when your product sees one (`wrong_responder`, `missed_reply`, `unwanted_reply` or `pile_on`).

The record holds no message text. It does hold names: `reason` names members, `signals` can hold people's names (`mentioned_people`, `mentioned_names`, `person_directed`), and `judge_reason` is a sentence the model wrote about the message, which can repeat words from it. Store these where chat content may be stored, or drop them.

## 5. Timeouts and what happens when the judge fails

The judge's budget is 3 seconds (`judge.JUDGE_TIMEOUT_S`); a decision model, if you use one, gets 2 seconds first. The library passes the budget to your call as `timeout`. It does not cancel a call that overruns: honouring it is your `side_call`'s job, and a call that ignores it makes the decision as slow as the call.

A message a rule settles returns at once and no model call is made. For the others, `decide_resolved` never raises because of the model. What it returns:

| What happened | `decision` | `verdict` |
|---|---|---|
| Your `side_call` returned `(None, reason)` | `responders=[]`, `mode="silent"`, `model_tier=None`, `decided_by="judge"`; `reason` ends with `→ judge: nobody (0.00, <reason>)` | `who="nobody"`, `confidence=0.0`, `fallback_reason=<reason>` |
| Your `side_call` raised | the same | `fallback_reason="llm_error:<ExceptionName>"` |
| The reply could not be read | the same | `fallback_reason` is one of `empty_output`, `no_json`, `malformed_json`, `unrecognized_who` (a name that is not a choice), `no_confidence` |
| The model answered with confidence below 0.6 | `responders=[]`, `decided_by="judge"` | `who="nobody"`, the model's confidence, `fallback_reason="unsure"`, the model's reason |
| No `side_call` and no `decision_call` was passed | `responders=[]`, `decided_by="needs judge"` | `None` |

So a judge failure always ends in **nobody acting**, with the reason in `verdict.fallback_reason`. The one case that differs is the unsure row, and only in a chat with one person: when that person is writing with nobody else around, an unsure verdict (and the confident answer "a person") goes to the default member, and `signals["fallback_used"]` is set. Errors and unreadable replies end in nobody there too.

`decided_by == "needs judge"` is not a decision. Treat it as unresolved: in record-only it is a row to count, and in the later stages it means your code has to choose (stay quiet, or fall back to your old trigger).

Input the router cannot route raises `TypeError` or `ValueError` before anything else happens (an AI-written message, a room with no AI members, mixed aware and naive timestamps; the full list is in [`INTEGRATING.md`](INTEGRATING.md#history)). On a live path, catch these around the call, log them, and let your product do what it did before: a bug in the adapter should not take the chat down.

If your product must answer within a fixed time, wrap the whole call yourself and decide what a late answer means:

```python
try:
    decision, verdict = await asyncio.wait_for(
        decide_resolved(msg, room, history, side_call=side_call, config=config), timeout=budget_s)
except asyncio.TimeoutError:
    decision, verdict = None, None        # unresolved: stay quiet, or use your old trigger
```

## 6. Telling your users what is sent where

What the library does with chat content, stated so you can check it against the code:

- The rules (`decide`), the replay tool, `room-benchmark profile`, the labelling page and `room-benchmark run` without `--judge`, `--plain` or `--oss` run on the machine they are started on. They make no network call. With `--judge` or `--plain`, `run` sends message text to the model provider you name; with `--oss`, to the model or embedding provider the chosen open-source router is set up with.
- The judge is a model call **you** supply. When the rules hand a message over, the prompt holds the new message (up to 4,000 characters), up to four recent messages or the last exchange with the agent being followed up (capped), the quoted message if there is one, attachment file names, display names of senders, and each AI member's name and description. It goes to whichever provider your `side_call` or `decision_call` sends it to, and to nobody else.
- The library stores nothing and has no telemetry. Decision records exist only if you build and store them.

A paragraph to adapt:

> To decide whether one of the AI members should reply to a message in a shared chat, we first apply fixed rules on our own servers (for example: was an AI member mentioned). When those rules do not settle it, the message, a few of the messages just before it, the names of the people who wrote them and the names of any attached files are sent to **[model provider]** for a one-line classification. **[Provider's retention and training terms.]** We keep a record of each decision (who was chosen and why, without the message text) for **[period]** to check and improve the feature.

Fill the brackets from your provider contract, not from this page. If some chats must not leave your systems, do not pass a judge for them: return `(None, "<your reason>")` from your `side_call`, or call `decide` alone, and those messages get a rule decision or stay unresolved.

## 7. Integration pitfalls

Each of these is a class of bug that has been made at this seam. None raises an error unless noted.

1. **The new message is inside `history`, under another id.** A copy of the new message with the same `id` is ignored, so passing your stored history is fine. It goes wrong when the copy has a different id (a client-side id on the message, a database id in history) or ids are not unique in the room: the message is then read as its own previous message and appears twice in the judge's context. Use one id per message everywhere.
2. **AI replies are not appended to `history`.** The agent's answer is sent to the chat but never becomes a `Message` with `sender_is_ai=True`. Then no follow-up is ever detected (rule 6), a quote of an agent's answer cannot be resolved (rule 3), the chat looks like one that has never had an AI reply (rule 7, on every message), and every stretch of chat looks like people talking to each other. Build history from the same store the chat is displayed from, agents' messages included. Do not record a placeholder for a reply that failed.
3. **Display names where a stable id is needed.** `sender` must equal the agent's current `AIMember.name`, and decisions return names. After a rename, history rows that still carry the old name belong to no current member, so they settle nothing. Look up the sender's current name by id when you build each `Message`, set `AIMember.ref` to that id, and map `Decision.responders` back with `room.by_name(name).member_ref`. Two AI members with the same name raise `ValueError`.
4. **Naive and aware timestamps mixed.** Mixing the two kinds in one call raises `ValueError`. The quieter version does not raise: naive values from two sources in different time zones (the new message in local time, history in UTC). Every gap is then off by hours, so the follow-up and people-talking windows never match, or always do. Convert everything to aware UTC in one function. `room-benchmark profile` reports messages that are earlier than the one before them and timestamps that look synthetic.
5. **The mention parser disagrees with the mention chips.** With `mentions=None` the router parses `@handle` from the text. Your UI may show a chip for a display name with a space in it, store an id token instead of the name, or treat a typed `@name` that was never picked from the menu as plain text. In each case the parser and your product disagree about who was mentioned, and rule 1 or rule 2 fires on the parser's reading. If your product has mention entities, pass `Message.mentions` and the question disappears. In `profile`, "carries structured mentions" should then be 100% and "mentions parsed from the text" 0%.
6. **Open runs listed room-wide.** `open_runs` filled from "agents that are busy in this room" sends every message written during a long task to that agent, by rule 4, with no model call. Scope it to the person who asked for the work, or to the task's own thread, and leave it empty when you cannot tell. The first scope, which is the template's, is still loose: every message the requester writes during the run goes to the agent, including an answer to another person. A colleague asks `Ines, are you joining at 3?`, Ines replies `yes` while her task runs, and rule 4 hands `yes` to the working agent with no model call, where the right answer is nobody. Few messages are decided before rule 4: one that mentions an AI member (rule 1), one addressed to everyone (it goes to the judge), one that mentions a person (rule 2: an entry in `Message.mentions.people`, or a typed `@name` when `mentions` is `None`), and one that quotes an AI member's message (rule 3, which sends it to that member). A quote-reply to another person's message does not stop rule 4, and neither does a person's name in the text (`Jonas, yes`). So when your product knows that a message replies to another person, do not list open runs on that message. If it can tell which messages belong to the task (a task thread, a reply to the agent's message), list the run only on those. If it cannot, check rule 4 in your labelled results before relying on it: the `rule 4` row of the "By deciding step" table that `room-benchmark run` prints gives the number of messages rule 4 decided and how many of them were unwanted replies, and `details.jsonl` (from `room-benchmark run --out`) names them: the rows of the rules-only router whose `decided_by` list holds `rule 4`; those whose `result` is `unwanted` are the unwanted replies.
7. **The judge can take longer than your reply budget.** The 3 seconds are a budget passed to your call, not a limit the library enforces, and some model adapters raise it on purpose (the bundled Anthropic adapter with `min_timeout=60` waits up to 60 seconds). If your product shows a typing indicator or has a reply deadline, wrap `decide_resolved` in your own timeout (section 5) and decide what happens when it expires.
8. **Acting on one decision twice.** The product keeps its own "reply when mentioned" trigger and also acts on the router's decision, so a mentioned agent answers twice. In the add-only stage, act only on responders your own trigger did not already start. In every stage, make the hand-off idempotent on (message id, member ref), because a retried webhook or a re-delivered event will call you again with the same message.

Two more that belong to the measuring step rather than the live path: do not route messages written by AI members or by other bots (the router raises for `sender_is_ai=True`, and a bot marked as a person is routed like one, which is how two agents start answering each other), and do not judge any number without the "always silent" row next to it.
