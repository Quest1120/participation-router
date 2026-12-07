# Labelling instructions (Room Benchmark)

Thank you for helping! You get one file, `room-benchmark-label.en.html`. It holds about 20 group chats. Each
chat has a few people and a few AI members. For every message a person sent, you answer one question:

> **When this message was sent, which AI should reply? Or should no AI reply?**

There are about 270 messages, and it takes roughly 1 to 2 hours. **Please work on your own: do not discuss it
with anyone and do not look at anyone else's answers.**

Many of the chats are in Chinese, or in Chinese and English mixed. Only the page's own instructions are in
English; the chats are shown as they were written.

## Using the page

Open the file in a browser (double-click it). It needs no internet connection and sends nothing anywhere.

The chat is shown **one message at a time**: you see only what happened before the message you are judging, and
what comes after it appears once you have chosen your answer. This is closer to the real situation: when a
message has just been sent, nobody knows what will happen next.

- An answer cannot be changed once it is confirmed. If you clicked wrong, say so in the note of the next
  message. If it was the last message, there is a box for it on the page you see when you have finished.
- Your name or code name may use English letters, digits and hyphens only.
- Your progress is kept in this browser on this computer. You can close the page part-way, open it again and
  type the same name to go on. Please use an ordinary window, not a private or incognito one: closing that kind
  of window loses all your progress, and the page cannot tell.
- Keep only one window open at a time, and do not share a browser with anyone else.
- If the top of the page says "This browser cannot keep your progress right now", please do not start (if you
  have started, do not go on) and tell the person who sent you the page.
- Keep to the same page file once you have started. If you are sent a new page file, ask the person who sent it
  first, because a different file may start again from the first message.
- When you have finished, the page gives you a file (`your-name.jsonl`). Send it back to the person who sent you
  the page.

## The three kinds of answer

| Choice on the page | Meaning |
|---|---|
| No AI should reply | No AI should reply. **Choose this too when a person should answer.** |
| One AI should reply | Tick every AI you would accept. Ticking several means any one of them may reply, but not more than one. |
| All of these AIs should reply | Every AI you tick should reply. Only when the message clearly asks several AIs to do something together. |

If you are unsure, still choose the answer you find most reasonable, and write a few words on why in the note.

## How to decide

Think like a **normal member of the team**: how would you want the AIs in this group to behave?

1. **Most messages need no AI reply.** Small talk, people talking to each other, announcements, “got it”, “lol”, “👍”: the AIs should not jump in.
2. **If a person should answer, choose “No AI should reply”.** For example “Who is free for the 3pm meeting?” or “@Tom can you take a look?”
3. **Use the context.** Who just asked what, which AI just answered, whether this person is following up on the same thing, and whether so much time has passed that the topic has changed.
4. **Pick the AI whose job fits best.** Looking things up goes to the research one, working out numbers to the analysis one, writing to the writing one. If none clearly fits, pick the one marked “general assistant”.
5. **Mentioning an AI is not calling it.** “Analyst's chart earlier was nice” is talking about it, not calling it. The @ in “use it like `@assistant`” or “send the email to a@example.com” does not count as calling either.
6. **Respect corrections and requests to stop.** “I wasn't asking you”, “stop replying”, “never mind, no need”: choose “No AI should reply” for all of these.

You do not need to think about how any system works. Go with your own judgement.

## When you have finished

Send the `.jsonl` file back. We compare your answers with those of a second labeller: where the two agree, that
is the reference answer; where they differ, we talk it through together, and what cannot be settled is marked
open and not scored.
