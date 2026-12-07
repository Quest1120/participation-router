"""elizaOS shouldRespond on the Room Benchmark (@elizaos/core 1.7.2 + @elizaos/plugin-bootstrap 1.7.2, MIT).

Every AI member is its own elizaOS agent and decides for itself: RESPOND, IGNORE or STOP. A small Node bridge
(adapters/elizaos/bridge.mjs) builds a real AgentRuntime per member (character name, bio = the description),
composes the state with elizaOS's own providers, applies its bypass rules (a platform @mention or a reply to the
agent responds without a model call), fills `shouldRespondTemplate` with `composePromptFromState`, calls the
same model as our judge (SiliconFlow DeepSeek flash, thinking off) and parses with `parseKeyValueXml`.
Members whose answer is RESPOND reply; several may (a pile-on counts). Setup, once:

    npm ci --ignore-scripts --prefix adapters/elizaos
    SILICONFLOW_API_KEY=... python -m participation_router.adapters.elizaos

The bridge is not part of the installed Python package. In a checkout of the repository it is found
by itself; anywhere else, set PARTICIPATION_ROUTER_ELIZAOS_DIR to a checkout's adapters/elizaos
folder (or pass `bridge_dir` to `NodeBridge`).
"""

from __future__ import annotations

import asyncio
import atexit
import json
import os
from pathlib import Path
import re
import subprocess
import threading

from participation_router.llm import (
    ANTHROPIC_DEFAULT_MODEL,
    ANTHROPIC_MIN_MAX_TOKENS,
    SILICONFLOW_BASE_URL,
    SILICONFLOW_DEFAULT_MODEL,
)
from participation_router.routers import Choice, _timed

#: Where the bridge lives in a checkout of the repository (this file is src/participation_router/adapters/elizaos.py).
BRIDGE_DIR = Path(__file__).resolve().parents[3] / "adapters" / "elizaos"
#: Environment variable that points at a checkout's adapters/elizaos when the package is installed elsewhere.
BRIDGE_DIR_ENV = "PARTICIPATION_ROUTER_ELIZAOS_DIR"
_TAG = "@@ELIZA@@ "
_CODE_SPAN = re.compile(r"`[^`]*`")


def platform_mention(text: str, handle: str) -> bool:
    """What a chat platform reports as a mention: a typed @handle, not inside `code` or an e-mail address."""
    return re.search(rf"(?<![\w.@])@{re.escape(handle)}(?![\w-])", _CODE_SPAN.sub(" ", text), re.I) is not None


def resolve_bridge_dir(bridge_dir: Path | str | None = None) -> Path:
    """The folder holding bridge.mjs: the argument, else $PARTICIPATION_ROUTER_ELIZAOS_DIR, else the checkout's.

    Raises FileNotFoundError with instructions when bridge.mjs is not there, which is the case for a
    package installed from a wheel: the Node bridge ships with the repository, not with the package."""
    source = "the bridge_dir argument"
    if bridge_dir is None:
        env = os.environ.get(BRIDGE_DIR_ENV)
        bridge_dir, source = (env, f"${BRIDGE_DIR_ENV}") if env else (BRIDGE_DIR, "the default location")
    path = Path(bridge_dir)
    if not (path / "bridge.mjs").is_file():
        raise FileNotFoundError(
            f"elizaOS bridge not found: {path / 'bridge.mjs'} does not exist ({source}). The Node bridge is in the "
            f"adapters/elizaos folder of the repository (https://github.com/Quest1120/participation-router) and is "
            f"not part of the installed package. Clone the repository, run "
            f"`npm ci --ignore-scripts --prefix adapters/elizaos` there, and set {BRIDGE_DIR_ENV} to that "
            f"adapters/elizaos folder (or pass bridge_dir=...).")
    return path


class NodeBridge:
    """One long-lived `node bridge.mjs`; one JSON line in, one tagged JSON line out."""

    def __init__(self, bridge_dir: Path | str | None = None):
        self.dir, self.proc, self.lock = resolve_bridge_dir(bridge_dir), None, threading.Lock()
        atexit.register(self.close)

    def _ask(self, req: dict) -> dict:
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self.proc = subprocess.Popen(["node", "bridge.mjs"], cwd=self.dir, text=True, stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                             env={**os.environ, "LOG_LEVEL": "fatal"})
            self.proc.stdin.write(json.dumps(req) + "\n")
            self.proc.stdin.flush()
            for line in self.proc.stdout:
                if line.startswith(_TAG):
                    return json.loads(line[len(_TAG):])
            raise RuntimeError("bridge exited")

    async def ask(self, req: dict) -> dict:
        return await asyncio.to_thread(self._ask, req)

    def close(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.kill()


class ElizaShouldRespond:
    """Each AI member runs elizaOS's shouldRespond on the message; those that answer RESPOND reply."""

    name = "elizaOS shouldRespond"
    uses_model = True

    def __init__(self, bridge: NodeBridge | None = None, model: str = SILICONFLOW_DEFAULT_MODEL,
                 base_url: str = SILICONFLOW_BASE_URL, profile: str = "siliconflow"):
        self.bridge = bridge or NodeBridge()
        if profile == "anthropic":   # strong-model ceiling: same settings as our Opus judge (llm.anthropic_side_call)
            self.model = {"provider": "anthropic", "name": ANTHROPIC_DEFAULT_MODEL, "effort": "low",
                          "min_max_tokens": ANTHROPIC_MIN_MAX_TOKENS}
            self.name = "elizaOS shouldRespond · Claude Opus 5.5"
        else:
            self.model = {"name": model, "base_url": base_url, "extra_body": {"enable_thinking": False}}

    def reset(self) -> None:
        pass

    def request(self, room, history, msg) -> dict:
        quoted = next((m for m in history if m.id == msg.quote_of), None)
        return {
            "room": {"people": list(room.people), "ai": [{"name": m.name, "handle": m.handle,
                                                          "description": m.description} for m in room.ai_members]},
            "messages": [{"id": m.id, "sender": m.sender, "is_ai": m.sender_is_ai, "text": m.text,
                          "ts": m.ts.isoformat(), "attachments": list(m.attachments)} for m in [*history, msg]],
            "agents": [{"name": m.name, "mention": platform_mention(msg.text, m.handle),
                        "reply": bool(quoted and quoted.sender_is_ai and quoted.sender == m.name)}
                       for m in room.ai_members],
            "model": self.model,
        }

    @_timed
    async def choose(self, room, history, msg):
        try:
            out = await self.bridge.ask(self.request(room, history, msg))
            results = out["results"]
        except Exception as exc:  # bridge missing, crashed or answered nonsense: an error, not a choice
            return Choice([], 0, note=f"error:bridge:{type(exc).__name__}")
        members = [r["name"] for r in results if r.get("respond")]
        calls = sum(1 for r in results if r.get("called_model"))
        note = ", ".join(f"{r['name']}:{r.get('decision')}" + (f"({r['error']})" if r.get("error") else "")
                         for r in results)
        if any(r.get("decision") == "ERROR" for r in results):   # a member's model call failed
            note = "error:agent " + note
        return Choice(members, calls, note=note)


def routers(**kw) -> list:
    """elizaOS shouldRespond can stay silent by itself (IGNORE / STOP), so it needs no nobody seat."""
    return [ElizaShouldRespond(**kw)]


if __name__ == "__main__":
    from participation_router import routers as core_routers
    from participation_router import scoring

    chats = scoring.load_chats(Path("chats"))
    labels = scoring.load_labels(Path("benchmark/practice/labels.jsonl"))
    res = asyncio.run(scoring.run_routers(chats, labels, core_routers.fixed_routers() + routers(), runs_with_model=3))
    print(scoring.report(res, labels, "Room Benchmark: practice chats (elizaOS shouldRespond adapter)"))
