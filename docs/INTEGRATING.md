# Integrating the router

This page is for adding the router to your own product or agent setup. You give it the room, the history and a new message. It tells you whether any AI member should act, and which one. It never calls an agent, never sends a message and never stores anything. Acting on the decision is your code's job.

```
person writes ──► your host ──► decide / decide_resolved ──► Decision ──► your host
                    │                     │                                 │
                    │            (judge only when the rules                 ├─ responders == [] → stay quiet
                    │             can't settle it: your model call)         └─ else → run those agents,
                    └──── history: the room's earlier messages ◄──────────────────── append their replies
```

- [1. Install](#1-install)
- [2. Input: room, history, message](#2-input-room-history-message)
- [3. Output: the decision](#3-output-the-decision)
- [4. The judge's model call and API keys](#4-the-judges-model-call-and-api-keys)
- [5. Wrapping local agents (Claude Code, Codex, your own)](#5-wrapping-local-agents-claude-code-codex-your-own)
- [6. Checklist for a host](#6-checklist-for-a-host)
- [7. Adapting an existing product](#7-adapting-an-existing-product)

## 1. Install

```bash
pip install "git+https://github.com/Quest1120/participation-router"            # rules + OpenAI-compatible adapters, no dependencies
pip install "participation-router[anthropic] @ git+https://github.com/Quest1120/participation-router"   # + the Anthropic adapter
```

Python 3.10+. The core package has no runtime dependencies.

```python
from participation_router import AIMember, Message, Room, decide, decide_resolved
```

The names exported from `participation_router` are the public interface, and `tests/test_public_api.py` guards it. Everything else can still change before 1.0.

## 2. Input: room, history, message

### `Room`

| Field | Type | Meaning |
|---|---|---|
| `people` | `tuple[str, ...]` | Display names of the people in the room. Used to tell `@Maya` (a person) from `@analyst` (an AI member), and, while people are trading messages (another person wrote in the last 3 minutes, rule 5), `Maya, …` (talking to a person) from a question to the room. A first name reaches a full name: `@Maya` matches "Maya Chen". |
| `ai_members` | `tuple[AIMember, ...]` | The AI members in the room **now**. Only these can be chosen. If one has left, its old messages stay in history but settle nothing. |

### `AIMember`

| Field | Type | Meaning |
|---|---|---|
| `name` | `str` | The name its messages carry as `sender`, and the name returned in `Decision.responders`. Matched case-insensitively. |
| `handle` | `str` | The `@handle` without the `@`, e.g. `"analyst"`. It must be unique in the room, ignoring case. |
| `description` | `str` | One line about what this member is for. **Only the judge reads it**, so write it the way you would brief a person: "works with spreadsheets, numbers and charts". A vague description makes vague picks. |
| `default` | `bool` | The room's general assistant, at most one. Only a room with a default member gets the "new team" hint (rule 7). When one person is alone in the room, the default member also takes the messages the judge can't place. |
| `ref` | `str` | Optional stable id that survives renames. Decision records store it. |

### `Message`

| Field | Type | Meaning |
|---|---|---|
| `id` | `str` | Unique within the room. |
| `ts` | `datetime` | When it was sent. Use either aware or naive datetimes for every message in a room, never a mix. The rules use time gaps: 3 minutes for "people trading messages", 120 seconds for a follow-up, 10 minutes for "what did that AI message answer". |
| `sender` | `str` | A person's name, or an AI member's `name`. |
| `sender_is_ai` | `bool` | `True` for an AI member's message. **Only people's messages are routed.** AI messages go into history. |
| `text` | `str` | The message text as the user typed it, `@` mentions included. |
| `quote_of` | `str \| None` | The `id` of the message this one replies to or quotes, if your chat has replies or quotes. Put the quoted message in `history`, or the quote can't be resolved. |
| `attachments` | `tuple[str, ...]` | File names attached to the message. The judge sees the names. |
| `open_runs` | `tuple[str, ...]` | Names of AI members that are **working right now on this message's exchange** (a tool call or a long task in progress). List a member only on messages that continue its task: from the person who asked, or in that task's thread. Never list it on every message while it is busy. Rule 4 sends such a message to that member without asking the judge, so an unrelated "brb, lunch" would be swept into its task. Leave it empty if your agents always answer in one go. |

### `history`

A list of the room's earlier messages, oldest first, people's and AI members' alike.

- **Pass enough of it.** About the last 50 messages works, as long as the message being quoted is also in the list. The rules only look back a few messages and minutes, but one signal looks at the whole list. If it holds no AI message at all and the room has a default member, the room is treated as a new team that has never had an AI reply (rule 7).
- If your store already holds the new message, passing it inside `history` is fine. The copy with the same `id` is ignored.
- After an agent answers, **append its reply to your history** with `sender_is_ai=True`. The follow-up and quote rules depend on it, and so does the new-team signal. If an agent fails, append nothing; never record a placeholder as its reply.

Input the router cannot route correctly raises at once: `TypeError` for wrong types, `ValueError` for an AI-written message, a room with no AI members, an empty or `@`-prefixed handle, two handles that differ only in case, two AI members with the same name (ignoring case and surrounding spaces; decisions list members by name), or mixed aware/naive timestamps. Call `validate_input(msg, room, history)` yourself if you want the check without a decision.

## 3. Output: the decision

`decide(msg, room, history)` runs the eight rules only: no I/O and no model, and the same input always gives the same answer. `await decide_resolved(msg, room, history, side_call=...)` runs the same rules and, when they hand over, asks the judge. It returns `(decision, verdict)`.

### `Decision`

| Field | Values | Meaning |
|---|---|---|
| `responders` | `list[str]` | AI member names that should act, possibly several. `[]` means **nobody**: stay quiet. |
| `mode` | `"reply"`, `"continue_task"`, `"silent"` | `continue_task`: the member already has open work in this exchange and should carry on (rule 4). |
| `decided_by` | `"rule N"`, `"needs judge"`, `"judge"` | Which step decided. `"needs judge"` only comes from `decide`, or from `decide_resolved` with no `side_call` or `decision_call`. Treat it as "unresolved", not as nobody. |
| `reason` | `str` | A short sentence a person can read: why it went this way. Show it in a debug panel or log it. |
| `model_tier` | `"balanced"`, `"inherit"`, `"cheap"`, `None` | An optional hint for your own model choice. `inherit` means "keep the model the task started on". Ignore it if you choose models some other way. |
| `signals` | `dict` | The structural facts the rules saw (`mentioned_ai`, `quoted_ai`, `people_talking`, `new_team`, `solo_person`, …). Useful for logs and for a UI tip, e.g. showing how to @-mention when `new_team` is true (it is always false in a room with no default member). |

### `JudgeVerdict` (second item from `decide_resolved`, `None` when no judge ran)

`who` (a member name, `"a person"` or `"nobody"`), `confidence` (0–1), `reason` (the model's one-sentence evidence) and `fallback_reason` (why the model's answer was not used, e.g. `unsure` or `llm_error:TimeoutError`, otherwise `None`). Below 0.6 confidence the judge counts as unsure and nobody acts.

Two more fields are set only when the decision model's answer is the one used (see [A decision model instead of an LLM](#a-decision-model-instead-of-an-llm)): `probabilities`, the choice question's probability for every option, and `member_yes`, each AI member's yes probability. Both are `None` otherwise, including when an escalation replaced the decision model's answer with the LLM's, and neither is compared, so verdicts compare as before.

There is one exception. When the room's one person is writing with nobody else around (`signals["solo_person"]`), an unsure verdict or a `"a person"` answer goes to the room's default member instead, and `signals["fallback_used"]` is set. Errors and unparsable replies still end in nobody.

To log decisions, `build_record(msg, room, history, decision, judge=verdict)` builds a `DecisionRecord`, and `record_to_dict(record, **your_columns)` turns it into a row. See the README's [Decision records](../README.md#decision-records).

## 4. The judge's model call and API keys

The judge needs one small, fast model call, about 1 in 2 messages on our practice chats. Pass it as `side_call`: an async function that never raises.

```python
async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout) -> tuple[str | None, str | None]:
    ...   # (text, None) on success, (None, "why it failed") on failure
```

`max_tokens` is 200 and `timeout` is 3 seconds; respect both. The other three arguments are labels for your own metering. Any failure (an error you return, a timeout, a reply that isn't valid JSON, an unknown name) ends in **nobody acting**, with the reason recorded. A judge outage never makes an agent speak. A minimal function looks like this:

```python
async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
    try:
        text = await my_llm(prompt, max_tokens=max_tokens, timeout=timeout)   # your own client
    except Exception as exc:
        return None, f"llm_error:{type(exc).__name__}"
    return text, None
```

The bundled adapters read the key from an environment variable when they are called. They never take the key as an argument, so it stays out of your code:

| Adapter | Environment variable | Notes |
|---|---|---|
| `openai_side_call("<model>")` | `OPENAI_API_KEY` | Any OpenAI-compatible endpoint. Change it with `base_url=` and `api_key_env="MY_VAR"`. |
| `openai_side_call("<model>", base_url="http://localhost:11434/v1", api_key_env=None)` | none | A local server that needs no key (Ollama, vLLM, LM Studio). |
| `siliconflow_side_call()` | `SILICONFLOW_API_KEY` | DeepSeek-V4.1-Flash with thinking off, the judge our benchmark runs used. |
| `anthropic_side_call(min_timeout=60)` | `ANTHROPIC_API_KEY` | Needs the `anthropic` extra. Claude Opus 5.5, effort low. It is slower than the judge's 3-second budget, so without `min_timeout` it mostly returns `timeout` and nobody acts. We used it as a ceiling, not as the default. |
| `side_call_from_spec("openai:<model>@<base_url>")` | as above | The string form the command line's `--judge` takes. The `openai:` form always reads `OPENAI_API_KEY`, so set it to any value for a server that needs none. |

```bash
export OPENAI_API_KEY=...        # or put it in your secret manager / .env loader; never commit it
```

If the variable is missing, the call returns `(None, "missing_env:OPENAI_API_KEY")`. You see that in `verdict.fallback_reason`, and nobody acts.

If your product already meters its model calls, pass your own function instead of an adapter, so cost, budgets and vendor rules stay in one place. The judge sends the message text and the last few lines of the chat to that model, so pick a provider your users' data may go to.

### A decision model instead of an LLM

The judge can also be a decision model: a model that answers typed questions with probabilities instead of text ([`docs/JUDGE.md`](JUDGE.md#optional-a-decision-model-as-the-judge)). Pass it as `decision_call`; the `side_call`, if you pass one too, becomes its fallback.

```python
async def decision_call(request, *, timeout) -> tuple[dict | None, str | None]:
    ...   # (answers, None) on success, (None, "why it failed") on failure

decision, verdict = await decide_resolved(msg, room, history, decision_call=decision_call, side_call=side_call)
```

- `request` is `{"state", "questions"}`, built by the library (`build_decision_request`). Your call adds the model name and any provider routing, sends it, and returns the response's answers object, keyed by question (`who`, `m0`, `m1`, …), unchanged: the option probabilities under `who` → `probabilities` and each yes probability under `mK` → `noul`, as numbers (an example is in [Reading the answer](JUDGE.md#reading-the-answer)). The library reads it (`read_decision`).
- `timeout` is 2 seconds; respect it. Return `(None, reason)` on any failure and never raise. A failure that comes back fast falls back to the `side_call` with the rest of the 3-second budget when at least 1 second is left; a timeout leaves less than that, so nobody acts on that message.
- `escalate_below` (0 to 1, default 0 = never) also asks the `side_call` when the decision's top probability is below it.
- The reading is on `decision.signals["decision"]`; the extra responders, if any, follow the pick in `responders`. Use `responders[0]` if you answer with one member.

As with the side call, the library makes no model call and keeps no policy of its own. These stay in your `decision_call` and around the call to `decide_resolved`:

- **Redaction**: the request holds the message text and the recent lines, as the LLM prompt does. Remove what must not leave your system before you send it.
- **Metering**: count and bill the call where you count your other model calls.
- **Vendor policy**: send only to a provider your users' data may go to; when your rules forbid sending, return `(None, "<your reason>")` without sending.
- **A hard limit on the whole step**: the 3-second budget is measured from the start of the decision call and includes whatever else your calls do. If they can overrun, wrap the whole `decide_resolved` call in your own timeout.

To try it without writing the call, `participation_router.llm.systemone_decision_call("<model>", provider={"zdr": True})` is a ready-made `decision_call` for a System One endpoint: the name this code uses for a server that takes `POST <base_url>/systemone` with `{"model", "state", "questions"}` and answers each question with probabilities ([`JUDGE.md`](JUDGE.md#optional-a-decision-model-as-the-judge) shows the request and the answer). The default `base_url` is OpenRouter's, and there it reads `OPENROUTER_API_KEY`; `base_url` points it at another server with the same API, such as the model's own host, and there it sends a key only from the variable you name in `api_key_env` (the OpenRouter key is never sent elsewhere). It does not follow redirects, so a key is not resent to another address. In `room-benchmark run` the same is `--judge decision:<model>@<base_url> --decision-key-env <VAR>`. It does none of the four things above, and it does not return the response's token usage, so a host that meters calls writes its own.

## 5. Wrapping local agents (Claude Code, Codex, your own)

The router doesn't care what an AI member is. To route between agents you already run locally, do four things.

1. **Describe each agent as an `AIMember`.** Give it a name, a handle people will type and a one-line description of what it is good at. The description is all the judge knows about it.
2. **Turn your chat into `Message`s.** Every line people type and every agent answer becomes a `Message`. An agent's answer gets `sender=<its name>` and `sender_is_ai=True`.
3. **Ask the router on every person's message.** Use `decide_resolved` with a `side_call`, or `decide` alone if you'd rather treat `"needs judge"` as "stay quiet".
4. **Run the chosen agents yourself and record their replies.** This is your code: a subprocess, an HTTP call, a queue. While an agent is still working, put its name in `open_runs` on the messages that continue its task, from the person who asked or in its thread. Don't put it on every message (see [`open_runs`](#message)).

Whatever any person in the room types ends up in the prompt of the agent you run. Treat chat text as untrusted input: an agent that acts on a shared chat should have only the permissions every participant may use, with its tools sandboxed.

[`examples/local_agents.py`](../examples/local_agents.py) does exactly this in a terminal, with Claude Code (`claude -p`) and the Codex CLI (`codex exec`) as the two AI members. The examples aren't in the installed package, so run it from a clone (see the README's [Install](../README.md#install)). `--run` starts the real agents in the current directory with their own default permissions, so try it in a scratch checkout.

```bash
python examples/local_agents.py --demo                    # a scripted chat; prints each decision, runs nothing
python examples/local_agents.py --judge siliconflow       # type lines yourself; the judge settles unclear ones
python examples/local_agents.py --judge openai:<model> --run   # also run the chosen agent and show its reply
```

```
Maya: @claude what does decide() return when nobody should answer?
  → Claude         rule 1       @-mentioned: Claude
Tom: Maya, are you joining the review at 3?
  → nobody         rule 5       people talking to each other (addresses Maya)
Maya: @Tom did you push the fix first?
  → nobody         rule 2       people only: @tom
```

To add another agent, add an entry to `AGENTS` in that file with its name, handle, description and the command that runs it with a prompt as its last argument. An agent behind an HTTP API or an agent framework works the same way: only the `run_agent` function changes.

## 6. Checklist for a host

- [ ] Route only people's messages. Append every AI reply to history with `sender_is_ai=True`.
- [ ] Keep `Room.ai_members` up to date: the members in the room **now**, each with a real description and a unique handle.
- [ ] Pass enough history, plus the quoted message when `quote_of` is set.
- [ ] Set `open_runs` only on messages that continue a running agent's task, if your agents work in the background.
- [ ] Treat chat text as untrusted when it reaches an agent's prompt, and limit what that agent may do.
- [ ] Treat `responders == []` as a normal, successful outcome, and `"needs judge"` as unresolved.
- [ ] Give the judge a cheap, fast model and a 3-second timeout. Check `verdict.fallback_reason` in your logs.
- [ ] If you copy `router.py` and `judge.py` into your code base, copy `decision.py` too.
- [ ] Log `decided_by`, `reason` and the verdict, so a wrong call can be explained and turned into a test chat (see [`chats/`](../chats) for the format).

## 7. Adapting an existing product

This page lists the fields. For an existing chat product, the work is the adapter that fills them from your own
messages, and measuring the result on your own chats.

- [`ADAPTING.md`](ADAPTING.md): what each field is mapped from and what goes wrong when it is mapped loosely,
  `Message.mentions` for mentions your product has already resolved, `RouterConfig` for your own time windows, a
  staged rollout (record only, add only, full), failure behaviour and a list of integration pitfalls.
- [`examples/adapter_template.py`](../examples/adapter_template.py): a runnable adapter with the three functions
  to replace marked.
- [`skills/participation-router-integration/SKILL.md`](../skills/participation-router-integration/SKILL.md): the
  steps as an Agent Skill for a coding agent.
