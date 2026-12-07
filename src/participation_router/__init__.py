"""Participation Router: decide who acts on each message in a chat shared by people and AI members.

The names below are the public entry points; everything else is importable from its submodule
(`participation_router.router`, `.judge`, `.records`, `.llm`) as before.

    from participation_router import AIMember, Message, Room, decide, decide_resolved

`decide` runs the rules alone (no model). `decide_resolved` also asks a judge model, through a
`SideCall` you supply, for the cases the rules cannot settle. `decide_resolved` can also take a decision-model
call (`decision_call`), with the side call as its fallback. `build_record` turns a decision into
a loggable record. The `*_side_call` factories in `participation_router.llm` wrap common model APIs.
A host that already knows who a message mentions sets `Message.mentions` (a `Mentions`); `RouterConfig`,
passed as `config=`, replaces the rules' default time windows and @all words.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

from participation_router.decision import DecisionCall, DecisionReading, build_decision_request, read_decision
from participation_router.judge import JudgeVerdict, SideCall, decide_resolved, judge_inputs
from participation_router.llm import (
    anthropic_side_call,
    openai_side_call,
    side_call_from_spec,
    siliconflow_side_call,
    systemone_decision_call,
)
from participation_router.records import DecisionRecord, build_record, record_to_dict
from participation_router.router import (
    AIMember,
    Decision,
    Mentions,
    Message,
    Room,
    RouterConfig,
    decide,
    parse_mentions,
    validate_input,
)

try:
    __version__ = _version("participation-router")
except PackageNotFoundError:  # running from a source tree that was never installed
    __version__ = "0+unknown"

__all__ = [
    "AIMember",
    "Decision",
    "DecisionCall",
    "DecisionReading",
    "DecisionRecord",
    "JudgeVerdict",
    "Mentions",
    "Message",
    "Room",
    "RouterConfig",
    "SideCall",
    "__version__",
    "anthropic_side_call",
    "build_decision_request",
    "build_record",
    "decide",
    "decide_resolved",
    "judge_inputs",
    "openai_side_call",
    "parse_mentions",
    "read_decision",
    "record_to_dict",
    "side_call_from_spec",
    "siliconflow_side_call",
    "systemone_decision_call",
    "validate_input",
]
