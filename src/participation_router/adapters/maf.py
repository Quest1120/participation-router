"""Microsoft Agent Framework group chat as a Room Benchmark router (fairness rules: benchmark section 6).

Pinned: agent-framework-core==1.26.0, agent-framework-orchestrations==1.4.2, agent-framework-openai==1.18.2
(adapters/maf/requirements.txt). Mode: GroupChatBuilder(orchestrator_agent=...), the prompt-based
selection mode of its docs ("Configure Group Chat with Agent-Based Orchestrator"); the orchestrator's
instructions are the docs' first line, without the docs' Researcher/Writer-specific guidelines. The
framework's own JSON prompt (terminate / reason / next_speaker / final_message) is untouched.
Participants are stub agents that only record being chosen; max_rounds=1 stops the chat right after
the first pick. The history goes in as the group chat's input messages, one per line, with the
speaker's name on every line. `terminate: true` on the first decision = nobody (the framework's own
way to stop), so "as shipped" can already stay silent; "+ nobody seat" adds one extra participant.

Run (practice chats only):
    SILICONFLOW_API_KEY=... \
        .venv/bin/python -m participation_router.adapters.maf
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from agent_framework import Agent, AgentResponse, BaseAgent, Message
from agent_framework.openai import OpenAIChatCompletionClient
from agent_framework.orchestrations import GroupChatBuilder

from participation_router import routers as base
from participation_router import scoring
from participation_router.llm import (
    ANTHROPIC_DEFAULT_MODEL,
    ANTHROPIC_MIN_MAX_TOKENS,
    SILICONFLOW_BASE_URL,
    SILICONFLOW_DEFAULT_MODEL,
)

ORCHESTRATOR_INSTRUCTIONS = "You coordinate a team conversation to solve the user's task."  # from the MAF docs
NOBODY_NAME, NOBODY_DESC = "nobody", "leave it to the people"   # rendered by MAF as "nobody: leave it to the people"


class _Stub(BaseAgent):
    """A participant that does nothing but record that the orchestrator picked it."""

    def __init__(self, name: str, description: str, picked: list[str]):
        super().__init__(name=name, description=description)
        self._picked = picked

    async def run(self, messages=None, *, stream=False, session=None, **kwargs):
        self._picked.append(self.name)
        return AgentResponse(messages=[Message(role="assistant", contents=["(ok)"], author_name=self.name)])


def _line(m) -> Message:
    extra = "".join([f" [attachments: {', '.join(m.attachments)}]" if m.attachments else "",
                     f" [quoting {m.quote_of}]" if m.quote_of else "",
                     f" [unfinished work by: {', '.join(m.open_runs)}]" if m.open_runs else ""])
    return Message(role="assistant" if m.sender_is_ai else "user", author_name=m.sender,
                   contents=[f"[{m.id} {m.ts:%H:%M}] {m.sender}: {m.text}{extra}"])


def _default_client():
    return OpenAIChatCompletionClient(model=SILICONFLOW_DEFAULT_MODEL, base_url=SILICONFLOW_BASE_URL,
                                      api_key=os.environ.get("SILICONFLOW_API_KEY", ""))


def _anthropic_client():
    # MAF's own Anthropic client (agent-framework-anthropic). Same settings as our Opus judge: see MODELS.
    from agent_framework.anthropic import AnthropicClient
    import anthropic
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    # Same budget as our Opus judge and the elizaOS bridge: 60 s and 2 retries (the SDK default is 600 s).
    sdk = anthropic.AsyncAnthropic(api_key=key, max_retries=2, timeout=60.0)
    return AnthropicClient(model=ANTHROPIC_DEFAULT_MODEL, anthropic_client=sdk)


#: model profile → (client factory, orchestrator default options, name suffix). The Anthropic options match
#: llm.anthropic_side_call: effort low, max_tokens >= 4000 (thinking counts against it), no sampling params.
MODELS = {
    "siliconflow": (_default_client, {"extra_body": {"enable_thinking": False}}, ""),
    "anthropic": (_anthropic_client, {"max_tokens": ANTHROPIC_MIN_MAX_TOKENS, "output_config": {"effort": "low"}},
                  " · Claude Opus 5.5"),
}


class MafGroupChat:
    uses_model = True

    def __init__(self, nobody_seat: bool = False, client_factory=None, profile: str = "siliconflow"):
        default_factory, self.options, suffix = MODELS[profile]
        self.nobody_seat = nobody_seat
        self.client_factory = client_factory or default_factory
        self.name = ("Microsoft Agent Framework group chat " + ("+ nobody seat" if nobody_seat else "(as shipped)")
                     + suffix)

    def reset(self) -> None:
        pass

    @base._timed
    async def choose(self, room, history, msg):
        picked: list[str] = []
        try:
            stubs = [_Stub(m.name, f"{m.description} (@{m.handle}" + (", the room's default member)" if m.default
                                                                       else ")"), picked) for m in room.ai_members]
            if self.nobody_seat:
                stubs.append(_Stub(NOBODY_NAME, NOBODY_DESC, picked))
            orchestrator = Agent(client=self.client_factory(), name="Orchestrator",
                                 description="Coordinates multi-agent collaboration by selecting speakers",
                                 instructions=ORCHESTRATOR_INSTRUCTIONS,
                                 default_options=dict(self.options))
            workflow = GroupChatBuilder(participants=stubs, orchestrator_agent=orchestrator, max_rounds=1).build()
            result = await workflow.run([_line(m) for m in [*history, msg]])
        except Exception as exc:  # model/network/parse failure: nobody, as our judge does
            return base.Choice([], 1, note=f"error:{type(exc).__name__}")
        if picked:
            first = picked[0]
            return base.Choice([] if first == NOBODY_NAME and self.nobody_seat else [first], 1, note=f"picked:{first}")
        state = str(getattr(result, "get_final_state", lambda: "")())
        return base.Choice([], 1, note="terminate" if "FAILED" not in state.upper() else "error:workflow_failed")


def routers(**kw) -> list:
    return [MafGroupChat(False, **kw), MafGroupChat(True, **kw)]


if __name__ == "__main__":
    chats = scoring.load_chats(Path("chats"))
    labels = scoring.load_labels(Path("benchmark/practice/labels.jsonl"))
    results = asyncio.run(scoring.run_routers(chats, labels, base.fixed_routers() + routers(), runs_with_model=3))
    print(scoring.report(results, labels, "Room Benchmark: practice chats, Microsoft Agent Framework group chat"))
