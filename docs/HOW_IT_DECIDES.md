# How a decision is made

The router reads the *shape* of the conversation first: who was @-mentioned, which message was quoted, who is mid-task, whether two people are talking to each other. Those rules settle the messages whose structure is clear with no model call: 17 of 38 messages (45%) on our own four practice chats (`room-benchmark profile chats` prints the count), and almost none on Social AI Ambient Bench, where people rarely @-mention and never quote (see [Results so far](../benchmark/RESULTS.md#results-so-far)). When structure can't decide, it asks a small judge model one multiple-choice question.

Only people's messages are routed; AI members' messages are context. The router collects structural signals from the room and the recent history, then runs eight ordered rules. **The first rule that matches decides.**

| # | Rule | Outcome |
|---|---|---|
| 1 | An AI member is @-mentioned | That member replies (several named → all of them). An `@all` that names no member goes to the judge (an announcement wants no reply; a request does). |
| 2 | Only people are @-mentioned (by full name or by first name: `@Maya` reaches "Maya Chen") | No AI acts |
| 3 | The message quotes a message of an AI member that is still in the room | That member replies. Not when the text hands the quoted message to someone else: it speaks to another AI member by name (the name or handle opens the message, as in `Writer, tighten what Analyst wrote here` or `文案 把这段改短`, or closes it after a comma) or addresses a person by name (`Dana, did you see this?`). The quote then settles nothing and the later rules run; if the message reaches the judge, it is shown the quoted message. A name that merely appears in the text hands nothing on, and neither does anything else once the text speaks to the quoted member itself |
| 4 | An AI member has open work in this exchange | That member continues its task, on the same model |
| 5 | People are trading messages (within 3 min, no AI between) | Aimed at one of them → nobody: it addresses a person by name (`@Tom`, `Tom, …`, `…, Tom?`), or it answers / continues an exchange in which one addressed the other and asks nothing itself. Anything else may be a question put to the room → the judge. A name that merely appears ("Maya said…", "the max size") settles nothing |
| 6 | The person the AI just answered writes again within 120 s of that reply, with nobody else in between | The judge checks whether it is meant for that member. Someone else writing after the reply is not a follow-up: the judge sees the recent lines and decides (rule 7 or 8). An AI message that answered nobody (no person wrote in the 10 minutes before it: a reminder, a report) may be followed up by anyone |
| 7 | The chat has never had an AI reply (a new team) | The judge, told that a question here need not name an AI member. Signals carry `new_team`, so a host can show a tip on how to @-mention |
| 8 | Anything else | The judge |

Mentions are parsed carefully: an `@` inside `` `code` `` or a fenced code block, a blockquote, a link, a quoted example or an email address is not a call; `@all`, `@everyone`, `@here`, `@channel`, `@所有人`, `@全体成员` and `@全员` are recognised (unless a member of the room has that name); a handle ends at any punctuation, so `@Assistant，帮我` works, and so do an `@` written straight after Chinese text (`请@assistant 看一下`) and the full-width `＠`.

Only AI members that are in the room now are chosen: a quote of, a follow-up to, or open work by a member that has left (or was renamed) settles nothing, and the message goes on to the later rules. `history` is the messages before the new one; if a host passes the new message inside it, that copy (same `id`) is ignored, so message ids must be unique within a room.

## The judge

For an `@all`, rule 5 (when not aimed at a person) and rules 6 to 8 the judge gets **one multiple-choice question**: given the room's AI members (name and description), "a person" and "nobody", who should take this message? It answers with JSON — a choice, a confidence and a one-sentence reason.

- Confidence below **0.6** → *unsure* → nobody acts.
- **One person in the room** (the room's only person is writing, and nobody else wrote moments ago): the judge is told so, in place of the rule 5 and rule 7 lines. It may still answer "nobody" (a thank-you, a note to self, "don't reply"). If it answers "a person" or is unsure, the default member takes the message, since there is nobody else to ask. Signals carry `solo_person`, `fallback_member` and, when it happened, `fallback_used`.
- Any failure (timeout, refusal, malformed JSON, an unknown name, an exception) → nobody acts, with the reason recorded. **A judge outage never makes an agent speak.**
- The message and the recent context are fenced as data, so text in the chat that looks like instructions is classified, not followed.
- The judge sees what a person labelling the chat sees: the names of attached files, and the message this one quotes (author and a capped excerpt), even when that message is older than the recent lines.
- The judge never calls a model itself: you pass in your own async model call (`side_call`), so metering, budgets and vendor policy stay yours.

The judge can also be a decision model (`decision_call`): a model asked the same choice, plus a yes/no question per AI member, that answers with probabilities and no written reason. The top option decides, other members whose yes probability reaches 0.975 are added after the pick, and the LLM call becomes the fallback when the decision model gives no answer. See [`docs/JUDGE.md`](JUDGE.md#optional-a-decision-model-as-the-judge).

The rubric and the reasoning behind it are in [`docs/JUDGE.md`](JUDGE.md).

## Model tier

The router does not choose models. Each decision only carries an optional tier hint for whatever model router you already have: `balanced` for addressed replies, `inherit` when an agent continues its own task (switching models mid-task loses context and cache), `cheap` for a judge pick. Richer tier rules (e.g. one tier up for long attachments) are not in v0.1 yet.
