"""The decision-model judge's request and reading (`participation_router.decision`).

No model is called: requests are built and compared with golden hashes of the requests that were measured,
and readings are computed from hand-written answers.
"""

from __future__ import annotations

import ast
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import sys

import pytest

from participation_router import scoring
from participation_router.decision import (
    MEMBER_CRITERION,
    build_decision_request,
    member_questions,
    read_decision,
)
from participation_router.judge import JudgeVerdict, candidates, judge_inputs
from participation_router.router import AIMember, Message, Room, decide, history_before

ROOT = Path(__file__).resolve().parents[1]
GOLDEN_REQUESTS = ROOT / "tests/data/decision_requests.sha256.json"

SETS = {"practice": ROOT / "chats", "cap": ROOT / "benchmark/capability-library/chats",
        "solo": ROOT / "benchmark/solo-room/chats", "nq": ROOT / "benchmark/names-and-quotes/chats"}

ROOM = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "coordinates the team", True),
     AIMember("Analyst", "analyst", "analyses data")),
)
THREE = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "coordinates the team", True),
     AIMember("Analyst", "analyst", "analyses data"),
     AIMember("Writer", "writer", "drafts text")),
)
SOLO = Room(("Maya",), (AIMember("Assistant", "assistant", "general help", True),
                        AIMember("Analyst", "analyst", "analyses data")))
T0 = datetime(2026, 11, 12, 9, 0)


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


def _all_sets_present():
    if not all(folder.is_dir() for folder in SETS.values()):
        pytest.skip("the benchmark chats are in the repository, not in the source distribution")


def _unclear_message():
    """History with an old AI reply + a plain later message = rule 8 (unclear → needs judge)."""
    history = [Message("a1", T0, "Assistant", True, "Here is the summary you asked for.")]
    msg = Message("m1", T0 + timedelta(minutes=10), "Maya", False, "what did the last run show?")
    return msg, history


def _request(msg, room, history, **kw):
    h = history_before(msg, list(history))
    base = decide(msg, room, h)
    assert base.decided_by == "needs judge"
    return build_decision_request(msg, room, **judge_inputs(msg, room, h, base), **kw)


def _spread(room, given: dict) -> dict:
    """`given` plus the other offered options, sharing 1 − sum(given) evenly (judge order kept)."""
    rest = [c for c in candidates(room) if c not in given]
    share = (1.0 - sum(given.values())) / len(rest) if rest else 0.0
    return {c: given.get(c, share) for c in candidates(room)}


def _answers(probabilities, room=ROOM, yes: dict | None = None) -> dict:
    out = {"who": {"type": "choice", "probabilities": probabilities}}
    keys = {name: key for key, name in member_questions(room).items()}
    for name, p in (yes or {}).items():
        out[keys[name]] = {"type": "noul", "noul": p}
    return out


# ---------------------------------------------------------------- the request

def test_request_matches_the_measured_layout():
    _all_sets_present()
    golden = json.loads(GOLDEN_REQUESTS.read_text())
    got = {}
    for key, msg, room, h, base in judge_cases():
        req = build_decision_request(msg, room, **judge_inputs(msg, room, h, base))
        got[key] = hashlib.sha256(json.dumps(req, ensure_ascii=False).encode()).hexdigest()
    assert got == golden


def test_measured_layout_golden_covers_every_judge_context():
    _all_sets_present()
    contexts, quoted, attached, mentioned = set(), 0, 0, 0
    for _key, msg, _room, _h, base in judge_cases():
        contexts |= set(base.signals.get("judge_context") or [])
        quoted += msg.quote_of is not None
        attached += bool(msg.attachments)
        mentioned += bool(base.signals.get("mentioned_names"))
    assert contexts >= {"at_all", "people_talking", "follow_up", "new_team", "unclear", "solo_person"}
    assert quoted and attached and mentioned


def test_request_for_a_two_member_room():
    msg, history = _unclear_message()
    req = _request(msg, ROOM, history)
    assert list(req) == ["state", "questions"]
    assert list(req["questions"]) == ["who", "m0", "m1"]
    who = req["questions"]["who"]
    assert who["type"] == "choice"
    assert list(who["criteria"]) == ["Assistant", "Analyst", "a person", "nobody"]
    assert req["state"].endswith('from Maya:\n"""\nwhat did the last run show?\n"""')
    assert '"nobody" is common and valid: a shared chat' in who["instructions"]
    assert all(req["questions"][k]["type"] == "noul" for k in ("m0", "m1"))


def test_one_person_room_request_uses_the_solo_wording():
    msg = Message("m9", T0, "Maya", False, "hey there")
    req = _request(msg, SOLO, [])
    assert req["state"].startswith("A new message arrived in a chat between one person")
    assert '"nobody" is valid when no reply is wanted.' in req["questions"]["who"]["instructions"]


def test_without_per_member_only_the_choice_question_is_asked():
    msg, history = _unclear_message()
    req = _request(msg, ROOM, history, per_member=False)
    assert list(req["questions"]) == ["who"]


def test_question_keys_are_ascii_and_map_back_to_members():
    room = Room(("Maya", "Tom"), (AIMember("文案", "copy", "writes copy", True),
                                  AIMember('Ana "the" Bot', "ana", "answers questions")))
    assert member_questions(room) == {"m0": "文案", "m1": 'Ana "the" Bot'}
    msg = Message("m1", T0, "Maya", False, "what did the last run show?")
    req = build_decision_request(msg, room)
    assert all(key.isascii() for key in req["questions"])
    assert list(req["questions"]["who"]["criteria"])[:2] == ["文案", 'Ana "the" Bot']


def test_member_without_description_gets_the_default_criterion():
    room = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", "", True),
                                  AIMember("Analyst", "analyst", "analyses data")))
    msg = Message("m1", T0, "Maya", False, "what did the last run show?")
    req = build_decision_request(msg, room)
    assert req["questions"]["who"]["criteria"]["Assistant"] == MEMBER_CRITERION
    assert req["questions"]["who"]["criteria"]["Analyst"] == "analyses data"
    assert "()" not in req["questions"]["m0"]["instructions"]


def test_a_member_named_like_a_non_member_option_is_refused():
    room = Room(("Maya", "Tom"), (AIMember("Assistant", "assistant", "", True), AIMember(" Nobody ", "nb", "")))
    msg = Message("m1", T0, "Maya", False, "what did the last run show?")
    with pytest.raises(ValueError, match="reserved_member_name"):
        build_decision_request(msg, room)


def _imports(path: Path) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out |= ({f"{node.module}.{a.name}" for a in node.names} if node.module == "participation_router"
                    else {node.module})
    return out


def _outside(path: Path, allowed: set[str]) -> set[str]:
    return {m for m in _imports(path) if m.split(".")[0] not in sys.stdlib_module_names and m not in allowed}


def test_decision_module_imports_only_the_standard_library_and_the_core():
    src = ROOT / "src/participation_router"
    assert _outside(src / "decision.py", {"participation_router.judge", "participation_router.router"}) == set()
    assert _outside(src / "judge.py", {"participation_router.router", "participation_router.decision"}) == set()


# ---------------------------------------------------------------- the reading

def test_the_top_option_decides_with_no_threshold():
    r = read_decision(_answers({"Analyst": 0.3, "Assistant": 0.25, "a person": 0.25, "nobody": 0.2}), ROOM)
    assert r.verdict.who == "Analyst" and r.verdict.fallback_reason is None
    assert r.p_top == 0.3 and r.p_margin == pytest.approx(0.05) and r.n_options == 4
    assert r.verdict.confidence == 0.3


@pytest.mark.parametrize(("probabilities", "expected"), [
    ({"Assistant": 0.4, "Analyst": 0.0, "a person": 0.2, "nobody": 0.4}, "nobody"),
    ({"Assistant": 0.4, "Analyst": 0.4, "a person": 0.1, "nobody": 0.1}, "Analyst"),
    ({"Assistant": 0.1, "Analyst": 0.1, "a person": 0.4, "nobody": 0.4}, "nobody"),
])
def test_a_tie_goes_to_the_later_option(probabilities, expected):
    r = read_decision(_answers(probabilities), ROOM)
    assert r.verdict.who == expected and r.verdict.fallback_reason is None
    assert r.p_margin == 0.0


@pytest.mark.parametrize("probabilities", [{"Analyst": 0.9}, {"nobody": 0.0}])
def test_an_answer_missing_an_option_is_a_failure(probabilities):
    r = read_decision(_answers(probabilities), ROOM)
    assert r.verdict.fallback_reason == "option_mismatch"
    assert r.verdict.who == "nobody" and r.verdict.confidence == 0.0
    assert r.verdict.probabilities is None and r.also == []


def test_an_option_that_was_not_offered_is_a_failure():
    probabilities = {"Assistant": 0.1, "Analyst": 0.6, "a person": 0.1, "nobody": 0.1, "Bob": 0.1}
    r = read_decision(_answers(probabilities), ROOM)
    assert r.verdict.fallback_reason == "option_mismatch" and r.verdict.who == "nobody"


def test_all_zero_probabilities_are_a_failure():
    r = read_decision(_answers({label: 0.0 for label in candidates(ROOM)}), ROOM)
    assert r.verdict.fallback_reason == "malformed_answer" and r.verdict.who == "nobody"


@pytest.mark.parametrize(("total", "ok"), [(0.97, False), (1.03, False), (0.985, True), (1.015, True)])
def test_probabilities_must_sum_to_about_one(total, ok):
    probabilities = {"Assistant": 0.1, "Analyst": total - 0.3, "a person": 0.1, "nobody": 0.1}
    r = read_decision(_answers(probabilities), ROOM)
    if ok:
        assert r.verdict.fallback_reason is None and r.verdict.who == "Analyst"
    else:
        assert r.verdict.fallback_reason == "malformed_answer" and r.verdict.who == "nobody"


def test_a_missing_choice_question_is_a_failure():
    r = read_decision({"m0": {"type": "noul", "noul": 0.9}}, ROOM)
    assert r.verdict.fallback_reason == "missing_question:who" and r.verdict.who == "nobody"


@pytest.mark.parametrize("answers", [None, {}, [], "x"])
def test_no_answers_is_a_failure(answers):
    r = read_decision(answers, ROOM)
    assert r.verdict.fallback_reason == "no_answers" and r.verdict.who == "nobody"
    assert r.n_options == 4


def test_a_non_choice_answer_is_a_failure():
    r = read_decision({"who": {"type": "refusal"}}, ROOM)
    assert r.verdict.fallback_reason == "unexpected_type" and r.verdict.who == "nobody"


@pytest.mark.parametrize("bad", [float("nan"), -0.1, 1.5, "abc", True])
def test_malformed_probabilities_are_a_failure(bad):
    probabilities = {"Assistant": 0.1, "Analyst": bad, "a person": 0.1, "nobody": 0.1}
    r = read_decision(_answers(probabilities), ROOM)
    assert r.verdict.fallback_reason == "malformed_answer" and r.verdict.who == "nobody"


@pytest.mark.parametrize("who", [{"type": "choice", "probabilities": {}},
                                 {"type": "choice", "probabilities": [0.5, 0.5]},
                                 {"type": "choice"}])
def test_empty_or_non_mapping_probabilities_are_a_failure(who):
    r = read_decision({"who": who}, ROOM)
    assert r.verdict.fallback_reason == "malformed_answer"


def test_also_adds_other_members_at_the_threshold():
    answers = _answers(_spread(THREE, {"Analyst": 0.8}), THREE,
                       yes={"Assistant": 0.975, "Analyst": 0.999, "Writer": 0.9749})
    r = read_decision(answers, THREE)
    assert r.verdict.who == "Analyst" and r.also == ["Assistant"]


@pytest.mark.parametrize("top", ["a person", "nobody"])
def test_also_is_empty_when_the_pick_is_a_person_or_nobody(top):
    answers = _answers(_spread(THREE, {top: 0.8}), THREE, yes={"Assistant": 0.99, "Analyst": 0.99, "Writer": 0.99})
    r = read_decision(answers, THREE)
    assert r.verdict.who == top and r.also == []


def test_a_missing_or_malformed_yes_answer_never_adds_a_member():
    answers = _answers(_spread(THREE, {"Analyst": 0.8}), THREE)
    answers["m0"] = {"type": "score", "noul": 0.99}      # not a yes/no answer
    answers["m2"] = {"type": "noul", "noul": "x"}        # not a probability; m1 (the pick) is missing
    r = read_decision(answers, THREE)
    assert r.verdict.who == "Analyst" and r.also == [] and r.yes == {}


def test_the_reading_carries_the_probabilities():
    probabilities = _spread(ROOM, {"Analyst": 0.9})
    r = read_decision(_answers(probabilities, yes={"Assistant": 0.2, "Analyst": 0.95}), ROOM)
    assert r.probabilities == probabilities and r.verdict.probabilities == probabilities
    assert r.yes == {"Assistant": 0.2, "Analyst": 0.95} and r.verdict.member_yes == r.yes
    assert JudgeVerdict("Analyst", 0.9) == r.verdict          # the new fields are not compared


@pytest.mark.parametrize("probabilities", [
    {"Assistant": True, "Analyst": 0.0, "a person": 0.0, "nobody": 0.0},
    {"Assistant": -0.1, "Analyst": 0.9, "a person": 0.1, "nobody": 0.1},
    {"Assistant": 1.5, "Analyst": -0.5, "a person": 0.0, "nobody": 0.0},
    {"Assistant": "0.1", "Analyst": "0.7", "a person": "0.1", "nobody": "0.1"},
    {"Assistant": b"0.1", "Analyst": 0.7, "a person": 0.1, "nobody": 0.1},
    {"Assistant": 0.1, "Analyst": 0.7, "a person": 0.1, "nobody": 10**400},
])
def test_a_bad_value_is_a_failure_even_when_the_values_sum_to_one(probabilities):
    r = read_decision(_answers(probabilities), ROOM)
    assert r.verdict.fallback_reason == "malformed_answer" and r.verdict.who == "nobody"


def test_also_follows_room_order_not_answer_order():
    answers = _answers(_spread(THREE, {"Analyst": 0.8}), THREE, yes={"Writer": 0.99, "Assistant": 0.98})
    r = read_decision(answers, THREE)
    assert r.verdict.who == "Analyst" and r.also == ["Assistant", "Writer"]


@pytest.mark.parametrize("m2", [None, {"type": "noul", "noul": "x"}, {"type": "noul", "noul": 10**400},
                                {"type": "noul"}, "0.99"])
def test_a_missing_or_malformed_yes_answer_of_another_member_adds_nobody(m2):
    answers = _answers(_spread(THREE, {"Analyst": 0.8}), THREE, yes={"Assistant": 0.5, "Analyst": 0.99})
    if m2 is not None:
        answers["m2"] = m2                                  # m2 is Writer, a member other than the pick
    r = read_decision(answers, THREE)
    assert r.verdict.who == "Analyst" and r.verdict.fallback_reason is None
    assert r.also == [] and "Writer" not in r.yes
