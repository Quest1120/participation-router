"""The judge prompt stays byte for byte what the released judge sends (golden sha256 hashes).

Every person message that the rules hand to the judge in the repository's chats is a case. For each,
a fake side call records the prompt `decide_resolved` sends, and its sha256 is compared with
tests/data/judge_prompts.sha256.json, which was generated from the code before the judge gained a
second engine. tests/data/decision_requests.sha256.json holds the hashes of the decision-model
requests measured on the same messages, for the request builder.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import pytest

from participation_router import scoring
from participation_router.judge import decide_resolved
from participation_router.router import decide, history_before

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_PROMPTS = ROOT / "tests/data/judge_prompts.sha256.json"

SETS = {"practice": ROOT / "chats", "cap": ROOT / "benchmark/capability-library/chats",
        "solo": ROOT / "benchmark/solo-room/chats", "nq": ROOT / "benchmark/names-and-quotes/chats"}


def judge_cases():
    """(key, msg, room, history_before_msg, base) for every person message the rules hand to the judge."""
    for name, folder in SETS.items():
        if not folder.is_dir():
            continue
        for chat, room, msgs in scoring.load_chats(folder):
            history = []
            for msg in msgs:
                if not msg.sender_is_ai:
                    h = history_before(msg, list(history))
                    base = decide(msg, room, h)
                    if base.decided_by == "needs judge":
                        yield f"{name}/{chat}/{msg.id}", msg, room, h, base
                history.append(msg)


def _recording_side_call(sink: list[str]):
    # arg names match the SideCall protocol, as a host's real function would have them.
    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        sink.append(prompt)
        return None, "recorded"
    return side_call


def llm_prompt_hashes() -> dict[str, str]:
    """sha256 of the prompt `decide_resolved` sends for each case (uses only the API that existed at dc93f8b)."""
    out = {}
    for key, msg, room, h, _base in judge_cases():
        prompts: list[str] = []
        asyncio.run(decide_resolved(msg, room, h, side_call=_recording_side_call(prompts)))
        assert len(prompts) == 1, key
        out[key] = hashlib.sha256(prompts[0].encode()).hexdigest()
    return out


def _golden() -> dict[str, str]:
    return json.loads(GOLDEN_PROMPTS.read_text())


def test_llm_prompts_are_byte_identical_to_the_released_judge():
    if not all(folder.is_dir() for folder in SETS.values()):
        pytest.skip("the benchmark chats are in the repository, not in the source distribution")
    assert llm_prompt_hashes() == _golden()


def test_practice_prompts_are_byte_identical():
    golden = {k: v for k, v in _golden().items() if k.startswith("practice/")}
    assert golden
    got = {k: v for k, v in llm_prompt_hashes().items() if k.startswith("practice/")}
    assert got == golden


def test_judge_inputs_with_build_judge_prompt_is_what_decide_resolved_sends():
    from participation_router.judge import build_judge_prompt, judge_inputs
    golden = _golden()
    seen = 0
    for key, msg, room, h, base in judge_cases():
        prompt = build_judge_prompt(msg, room, **judge_inputs(msg, room, h, base))
        assert hashlib.sha256(prompt.encode()).hexdigest() == golden[key], key
        seen += 1
    assert seen >= sum(k.startswith("practice/") for k in golden)
