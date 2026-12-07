"""A terminal group chat with local coding agents: the router decides, for every line you type, whether an agent
should answer and which one.

    python examples/local_agents.py --demo                 # a scripted chat; no model, no agent is run
    python examples/local_agents.py                        # type lines yourself; prints who should act
    python examples/local_agents.py --judge siliconflow    # also ask a judge model when the rules can't decide
    python examples/local_agents.py --run                  # and actually run the chosen agent's command

Each AI member of the room is a local command-line agent. The router never calls an agent: it returns a decision,
and this script is the host that acts on it. With --run it passes the recent chat to the chosen agent's command
(`claude -p` for Claude Code, `codex exec` for the Codex CLI; edit AGENTS for your own) and adds the reply to the
history, so the next decision sees it. Without --run nothing but the router runs.

--run starts real agents in the current directory with their own default permissions, and puts what people typed
into their prompts. Try it in a scratch checkout, and only with chat text you would type into the agent yourself.

Lines are typed as `Name: message`; a line with no `Name:` is sent as the first person in PEOPLE. Type `quit` to
stop. See docs/INTEGRATING.md for what each field means.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timedelta
import shutil
import subprocess
import sys

from participation_router import AIMember, Message, Room, decide_resolved, side_call_from_spec

PEOPLE = ("Maya", "Tom")

# One entry per local agent: the router sees the name, handle and description; only this script uses `command`.
AGENTS = {
    "Claude": {
        "handle": "claude",
        "description": "Claude Code: reads, explains and edits the code in this repository",
        "default": True,                     # the room's general assistant (turns on the new-team hint, rule 7)
        "command": ["claude", "-p"],
    },
    "Codex": {
        "handle": "codex",
        "description": "Codex CLI: runs commands and tests, reviews a change before it is merged",
        "command": ["codex", "exec"],
    },
}

RECENT_LINES = 12          # how much of the chat an agent is shown when it is asked to answer
AGENT_TIMEOUT = 600        # seconds

DEMO = [  # (seconds after the start, sender, text); a scripted chat for --demo and CI. Agent lines are canned
    (0, "Maya", "@claude what does decide() return when nobody should answer?"),
    (40, "Claude", "An empty responders list with mode 'silent', plus the rule and reason that decided it."),
    (70, "Maya", "and does it ever raise?"),            # a follow-up with no @: the judge checks it (rule 6)
    (150, "Tom", "Maya, are you joining the review at 3?"),
    (200, "Maya", "yes, see you there"),               # people talking to each other: nobody (rule 5)
    (600, "Tom", "@codex run the tests on this branch"),
    (660, "Codex", "All 244 tests pass on this branch."),
    (900, "Maya", "@Tom did you push the fix first?"),  # only a person is @-mentioned: nobody (rule 2)
    (1500, "Maya", "can someone explain why the CI job is slow?"),
]


def build_room() -> Room:
    members = tuple(AIMember(name, a["handle"], a["description"], default=a.get("default", False))
                    for name, a in AGENTS.items())
    return Room(people=PEOPLE, ai_members=members)


def parse_line(line: str) -> tuple[str, str]:
    """'Tom: hi' → ('Tom', 'hi'); a line with no known sender is sent as the first person."""
    name, sep, text = line.partition(":")
    if sep and name.strip() in PEOPLE:
        return name.strip(), text.strip()
    return PEOPLE[0], line.strip()


def run_agent(name: str, history: list[Message]) -> str | None:
    """Ask one local agent to answer the chat so far; None if it gave no answer. This is the host's job, not the
    router's."""
    transcript = "\n".join(f"{m.sender}: {m.text}" for m in history[-RECENT_LINES:])
    prompt = (f"You are {name}, one of several AI members in a team chat. The recent chat follows. "
              f"Answer its last message in a few sentences.\n\n{transcript}")
    command = AGENTS[name]["command"]
    if shutil.which(command[0]) is None:
        print(f"  ({command[0]} is not installed; edit AGENTS in this file)")
        return None
    try:
        # stdin=DEVNULL: the agent must not read the chat lines this script is reading from stdin.
        done = subprocess.run([*command, prompt], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=AGENT_TIMEOUT)
    except subprocess.TimeoutExpired:
        print(f"  ({name} gave no answer within {AGENT_TIMEOUT} s)")
        return None
    except OSError as exc:
        print(f"  ({name} could not start: {exc})")
        return None
    if done.returncode != 0 or not done.stdout.strip():
        print(f"  ({name} exited with {done.returncode}: {done.stderr.strip()[:200]})")
        return None
    return done.stdout.strip()


async def route(sender: str, text: str, when: datetime, room: Room, history: list[Message], *,
                side_call, run: bool) -> None:
    msg = Message(f"m{len(history) + 1}", when, sender, False, text)
    decision, _verdict = await decide_resolved(msg, room, history, side_call=side_call)
    history.append(msg)
    who = "(judge)" if decision.decided_by == "needs judge" else ", ".join(decision.responders) or "nobody"
    print(f"  → {who:<14} {decision.decided_by:<12} {decision.reason}")
    if not run:
        return
    for name in decision.responders:
        reply = run_agent(name, history)
        if reply is None:                    # no answer: nothing goes into history, so no rule sees a fake reply
            continue
        print(f"{name}: {reply}")
        history.append(Message(f"m{len(history) + 1}", datetime.now(), name, True, reply))


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--demo", action="store_true", help="route a scripted chat and exit")
    parser.add_argument("--judge", metavar="SPEC",
                        help="judge model, e.g. siliconflow, openai:<model>, openai:<model>@<base_url>, anthropic")
    parser.add_argument("--run", action="store_true", help="run the chosen agent's command and show its reply")
    args = parser.parse_args()
    if args.demo and args.run:
        parser.error("--demo plays a scripted chat with canned agent replies; use --run without --demo")

    room = build_room()
    side_call = side_call_from_spec(args.judge) if args.judge else None
    if side_call is None:
        print("(rules only: messages the rules can't settle show as 'needs judge'; add --judge to resolve them)")
    history: list[Message] = []

    if args.demo:
        start = datetime(2026, 11, 12, 10, 0)
        for seconds, sender, text in DEMO:
            when = start + timedelta(seconds=seconds)
            if sender in AGENTS:                 # an agent's canned reply: context for later decisions, not routed
                print(f"{sender}: {text}")
                history.append(Message(f"m{len(history) + 1}", when, sender, True, text))
                continue
            print(f"{sender}: {text}")
            await route(sender, text, when, room, history, side_call=side_call, run=args.run)
        return

    print(f"People: {', '.join(PEOPLE)}. AI members: "
          + ", ".join(f"{m.name} (@{m.handle})" for m in room.ai_members) + ". Type 'quit' to stop.")
    for line in sys.stdin:
        if line.strip().lower() in {"quit", "exit"}:
            break
        if not line.strip():
            continue
        sender, text = parse_line(line)
        await route(sender, text, datetime.now(), room, history, side_call=side_call, run=args.run)


if __name__ == "__main__":
    asyncio.run(main())
