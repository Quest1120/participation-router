"""The package's public surface: top-level names, `__all__`, and `__version__`."""

from __future__ import annotations

import importlib
import importlib.metadata

import participation_router
from participation_router import judge, llm, records, router


def test_top_level_names_are_the_submodule_objects():
    assert participation_router.decide is router.decide
    assert participation_router.Room is router.Room
    assert participation_router.AIMember is router.AIMember
    assert participation_router.Message is router.Message
    assert participation_router.Decision is router.Decision
    assert participation_router.decide_resolved is judge.decide_resolved
    assert participation_router.JudgeVerdict is judge.JudgeVerdict
    assert participation_router.SideCall is judge.SideCall
    assert participation_router.build_record is records.build_record
    assert participation_router.side_call_from_spec is llm.side_call_from_spec


def test_all_lists_only_names_that_exist():
    assert sorted(participation_router.__all__) == participation_router.__all__
    for name in participation_router.__all__:
        assert hasattr(participation_router, name), name


def test_version_is_the_installed_metadata_version():
    try:
        expected = importlib.metadata.version("participation-router")
    except importlib.metadata.PackageNotFoundError:
        expected = "0+unknown"
    assert participation_router.__version__ == expected


def test_version_falls_back_when_the_package_is_not_installed(monkeypatch):
    def missing(name):
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing)
    try:
        assert importlib.reload(participation_router).__version__ == "0+unknown"
    finally:
        monkeypatch.undo()
        importlib.reload(participation_router)


def test_quickstart_names_import_from_the_top_level():
    from participation_router import AIMember, Message, Room, build_record, decide, decide_resolved  # noqa: F401


def test_decision_judge_names_are_the_submodule_objects():
    from participation_router import decision
    assert participation_router.DecisionCall is decision.DecisionCall
    assert participation_router.DecisionReading is decision.DecisionReading
    assert participation_router.build_decision_request is decision.build_decision_request
    assert participation_router.read_decision is decision.read_decision
    assert participation_router.judge_inputs is judge.judge_inputs


def test_systemone_decision_call_is_the_llm_object():
    assert participation_router.systemone_decision_call is llm.systemone_decision_call
