"""Aurelio Labs semantic-router (MIT, pinned semantic-router==1.1.2) as a Room Benchmark router.

How it is used: the library's own `IndexedRouter`, with its own `OpenAIEncoder` pointed at SiliconFlow's
OpenAI-compatible /embeddings (Qwen/Qwen3-Embedding-0.6B, the benchmark's embedding model). One `Route`
per AI member, named by the member's name. Utterances come only from what every router gets, by one
fixed template, the same for every member and never tuned on any chat:

    [description, name, f"{name}: {description}", f"@{handle}"]    (no description: [name, f"@{handle}"])

It routes the new message's text only (the library embeds one query, so a transcript would dilute it;
this is a declared departure from "same input"), with `limit=1` and
the library defaults: top_k=5, mean aggregation, confidence_threshold=None, no `fit()`.

Silence: in 1.x "by default the best route always wins"; its README gets a "none of these" answer by
calibrating with `fit()` on labelled queries and then setting a threshold. Calibrating on the practice
chats would be leakage, so we ship the defaults, and so it cannot stay silent by itself. Two routers:
  "Aurelio Semantic Router (as shipped)"   the top route, always
  "Aurelio Semantic Router + nobody seat"  one more Route, "nobody: leave it to the people", built by the
                                           same template from ("nobody", "leave it to the people");
                                           choosing it means [].
A message with no text (a bare file) cannot be embedded (the encoder rejects ""), so it gets [].
Model calls: one embedding call per message, plus one per chat to embed the routes.

    SILICONFLOW_API_KEY=... python -m participation_router.adapters.aurelio   # practice chats only
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from semantic_router import IndexedRouter, Route
from semantic_router.encoders import OpenAIEncoder

from participation_router.llm import SILICONFLOW_BASE_URL
from participation_router.routers import Choice, _timed

EMBED_MODEL = "Qwen/Qwen3-Embedding-0.6B"
NOBODY = "nobody: leave it to the people"


def utterances(name: str, description: str, handle: str | None = None) -> list[str]:
    d = description.strip()
    out = [d, name, f"{name}: {d}"] if d else [name]
    return out + [f"@{handle}"] if handle else out


def siliconflow_encoder() -> OpenAIEncoder:
    # Never hand OpenAIEncoder a missing key: it would fall back to OPENAI_API_KEY and send that key
    # to SiliconFlow. A missing key is an error (scored as an error, not as a choice).
    key = os.environ.get("SILICONFLOW_API_KEY", "").strip()
    if not key:
        raise RuntimeError("SILICONFLOW_API_KEY is not set")
    return OpenAIEncoder(name=EMBED_MODEL, openai_base_url=SILICONFLOW_BASE_URL, openai_api_key=key)


class AurelioSemanticRouter:
    uses_model = True

    def __init__(self, nobody_seat: bool = False, encoder_factory=siliconflow_encoder):
        self.nobody_seat = nobody_seat
        self.name = "Aurelio Semantic Router + nobody seat" if nobody_seat else "Aurelio Semantic Router (as shipped)"
        self._make_encoder = encoder_factory
        self._router: IndexedRouter | None = None
        self._room = None
        self.errors = 0                     # calls that failed and fell back to nobody

    def reset(self) -> None:
        self._router, self._room = None, None

    def _build(self, room) -> IndexedRouter:
        routes = [Route(name=m.name, utterances=utterances(m.name, m.description, m.handle)) for m in room.ai_members]
        if self.nobody_seat:
            routes.append(Route(name=NOBODY, utterances=utterances("nobody", "leave it to the people")))
        return IndexedRouter(encoder=self._make_encoder(), routes=routes)   # embeds the utterances (sync)

    @_timed
    async def choose(self, room, history, msg):
        calls = 0
        try:
            if self._router is None or self._room is not room:
                calls += 1
                self._router = await asyncio.to_thread(self._build, room)
                self._room = room
            if not msg.text.strip():
                return Choice([], calls, note="no text to embed")
            calls += 1
            pick = await self._router.acall(msg.text, limit=1)
        except Exception as exc:  # network, missing key, bad response: nobody replies
            self.errors += 1
            return Choice([], calls, note=f"error:{type(exc).__name__}")
        if pick.name is None:
            return Choice([], calls, note="no route")
        if pick.name == NOBODY:
            return Choice([], calls, note=f"nobody seat {pick.confidence:.3f}")
        return Choice([pick.name], calls, note=f"{pick.confidence:.3f}")


def routers(**kw) -> list:
    return [AurelioSemanticRouter(nobody_seat=False, **kw), AurelioSemanticRouter(nobody_seat=True, **kw)]


if __name__ == "__main__":
    import sys

    from participation_router import routers as core
    from participation_router import scoring

    chats = scoring.load_chats(Path("chats"))
    labels = scoring.load_labels(Path("benchmark/practice/labels.jsonl"))
    ours = routers()
    results = asyncio.run(scoring.run_routers(chats, labels, core.fixed_routers() + ours, runs_with_model=3))
    print(f"model errors (fell back to nobody): {[r.errors for r in ours]}", file=sys.stderr)
    print(scoring.report(results, labels, "Room Benchmark, practice chats: Aurelio semantic-router 1.1.2"))
