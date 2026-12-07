"""The benchmark with a decision-model judge: the reading is kept per message and run, saved and loaded."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import json
from pathlib import Path

import pytest

from participation_router import llm, routers, scoring
from participation_router.benchmark import main
from participation_router.decision import member_questions
from participation_router.judge import candidates
from participation_router.router import AIMember, Message, Room

ROOT = Path(__file__).resolve().parents[1]
ROOM = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "coordinates the team", True),
     AIMember("Analyst", "analyst", "analyses data"),
     AIMember("Writer", "writer", "drafts text")),
)
T0 = datetime(2026, 11, 12, 9, 0)


def _practice():
    return (scoring.load_chats(ROOT / "chats"),
            scoring.load_labels(ROOT / "benchmark" / "practice" / "labels.jsonl"))


def _spread(options: list[str], given: dict) -> dict:
    rest = [c for c in options if c not in given]
    share = (1.0 - sum(given.values())) / len(rest) if rest else 0.0
    return {c: given.get(c, share) for c in options}


async def _always_nobody(request, *, timeout):
    """A fake DecisionCall for any room: reads the offered options from the request, answers "nobody" 0.9."""
    questions = request["questions"]
    answers = {"who": {"type": "choice", "probabilities": _spread(list(questions["who"]["criteria"]), {"nobody": 0.9})}}
    answers.update({k: {"type": "noul", "noul": 0.25} for k in questions if k != "who"})
    return answers, None


def _unclear_message():
    history = [Message("a1", T0, "Assistant", True, "Here is the summary you asked for.")]
    return Message("m1", T0 + timedelta(minutes=10), "Maya", False, "what did the last run show?"), history


def _decision(who: dict | None = None, yes: dict | None = None, error: str | None = None):
    keys = {name: key for key, name in member_questions(ROOM).items()}

    async def call(request, *, timeout):
        if error is not None:
            return None, error
        answers = {"who": {"type": "choice", "probabilities": _spread(candidates(ROOM), who)}}
        answers.update({keys[name]: {"type": "noul", "noul": p} for name, p in (yes or {}).items()})
        return answers, None
    return call


def _choose(router):
    msg, history = _unclear_message()
    return asyncio.run(router.choose(ROOM, history, msg))


def test_decision_router_saves_the_reading_per_message(tmp_path):
    chats, labels = _practice()
    router = routers.ParticipationRouter(decision_call=_always_nobody)
    assert router.uses_model and router.name == "participation-router+decision"
    [res] = asyncio.run(scoring.run_routers(chats, labels, [router], runs_with_model=2))
    assert res.judge and set(res.judge) < set(res.per_message)          # the rules settle the other messages
    assert res.model_calls == 2 * len(res.judge)                         # one call per judged message and run
    for key, readings in res.judge.items():
        assert len(readings) == 2 == len(res.per_message[key])
        for reading in readings:
            assert reading["engine"] == "decision" and reading["fallback"] is None and reading["who"] == "nobody"
            assert reading["probabilities"]["nobody"] == 0.9 and reading["p_top"] == 0.9
            assert set(reading["yes"].values()) == {0.25} and reading["also"] == []
    scoring.save_results([res], tmp_path / "d.json")
    [loaded] = scoring.load_results(tmp_path / "d.json")
    assert loaded.judge == res.judge and loaded.per_message == res.per_message
    # The table reads per_message only: the same with and without the readings.
    with_readings = scoring.report([res], labels, "t")
    res.judge = {}
    assert scoring.report([res], labels, "t") == with_readings
    # details.jsonl rows carry the reading for judged messages only.
    rows = scoring.details([loaded], labels)
    assert sum("judge" in row for row in rows) == len(loaded.judge) < len(rows)


def test_also_lets_an_all_of_answer_score_right():
    choice = _choose(routers.ParticipationRouter(decision_call=_decision({"Analyst": 0.8}, yes={"Writer": 0.99})))
    assert choice.members == ["Analyst", "Writer"] and choice.model_calls == 1
    assert scoring.score({"kind": "all_of", "members": ["Analyst", "Writer"]}, choice.members) == "right"
    assert choice.judge["who"] == "Analyst" and choice.judge["also"] == ["Writer"]
    assert choice.judge["yes"] == {"Writer": 0.99}


def test_a_failed_decision_is_an_error_in_the_benchmark():
    choice = _choose(routers.ParticipationRouter(decision_call=_decision(error="timeout")))
    assert choice.note == "error:judge:timeout" and choice.members == [] and choice.model_calls == 1
    assert choice.judge["fallback"] == "timeout" and choice.judge["probabilities"] is None


def test_a_decision_that_fell_back_to_the_llm_counts_two_calls():
    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        return '{"who": "Analyst", "confidence": 0.9, "reason": "asks about the data run"}', None

    choice = _choose(routers.ParticipationRouter(side_call, decision_call=_decision(error="http_503")))
    assert choice.members == ["Analyst"] and choice.model_calls == 2 and not choice.note.startswith("error")
    assert choice.judge["engine"] == "decision+llm" and choice.judge["fallback"] == "http_503"


def test_a_request_that_cannot_be_built_is_not_counted_as_a_call():
    room = Room(ROOM.people, (*ROOM.ai_members[:2], AIMember("Nobody", "nobody", "drafts text")))
    sent = []

    async def decision_call(request, *, timeout):
        sent.append(request)
        return None, "http_500"

    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        return '{"who": "Analyst", "confidence": 0.9, "reason": "asks about the data run"}', None

    msg, history = _unclear_message()
    choice = asyncio.run(routers.ParticipationRouter(decision_call=decision_call).choose(room, history, msg))
    assert sent == [] and choice.model_calls == 0 and choice.note == "error:judge:reserved_member_name"
    choice = asyncio.run(routers.ParticipationRouter(side_call, decision_call=decision_call).choose(room, history, msg))
    assert sent == [] and choice.model_calls == 1 and choice.members == ["Analyst"]


def test_the_llm_judge_and_the_rules_only_router_keep_no_reading():
    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        return '{"who": "nobody", "confidence": 0.9, "reason": "chatter"}', None

    assert _choose(routers.ParticipationRouter(side_call)).judge is None
    assert _choose(routers.ParticipationRouter()).judge is None
    chats, labels = _practice()
    results = asyncio.run(scoring.run_routers(chats, labels, [routers.ParticipationRouter(side_call)], 1))
    assert results[0].judge == {}


def test_saved_results_without_readings_gain_only_the_deciding_step_of_this_librarys_router(tmp_path):
    chats, labels = _practice()
    results = asyncio.run(scoring.run_routers(chats, labels, routers.fixed_routers()))
    scoring.save_results(results, tmp_path / "r.json")
    saved = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    keys = {"name", "uses_model", "runs", "model_calls", "times_ms", "per_message"}
    assert set(saved[0]) == keys | {"decided_by"}        # this library's router also records the deciding step
    assert all(set(row) == keys for row in saved[1:])


def test_old_saved_results_still_load(tmp_path):
    old = [{"name": "r", "uses_model": True, "runs": 1, "model_calls": 1, "times_ms": [1.0],
            "per_message": {"chat_a\tm1": [[["Analyst"], "right"]]}}]
    (tmp_path / "old.json").write_text(json.dumps(old), encoding="utf-8")
    [r] = scoring.load_results(tmp_path / "old.json")
    assert r.judge == {} and r.per_message == {("chat_a", "m1"): [(["Analyst"], "right")]}


def _cli(tmp_path, *extra):
    return ["run", "--chats", str(ROOT / "chats"), "--labels", str(ROOT / "benchmark" / "practice" / "labels.jsonl"),
            "--no-baselines", "--runs", "1", *extra]


def test_cli_runs_a_decision_judge(tmp_path, monkeypatch, capsys):
    seen = {}

    def fake_spec(spec, provider=None, key_env=None):
        seen.update(spec=spec, provider=provider)
        return _always_nobody

    monkeypatch.setattr(llm, "decision_call_from_spec", fake_spec)
    code = main(_cli(tmp_path, "--judge", "decision:m", "--decision-provider", '{"zdr": true, "only": ["x"]}',
                     "--save", str(tmp_path / "d.json"), "--out", str(tmp_path / "out")))
    assert code == 0
    assert seen == {"spec": "decision:m", "provider": {"zdr": True, "only": ["x"]}}
    assert "participation-router+decision (decision:m)" in capsys.readouterr().out
    [saved] = json.loads((tmp_path / "d.json").read_text(encoding="utf-8"))
    assert saved["judge"] and all("probabilities" in r for rs in saved["judge"].values() for r in rs)
    rows = [json.loads(line) for line in (tmp_path / "out" / "details.jsonl").read_text(encoding="utf-8").splitlines()]
    assert any("judge" in row for row in rows)


def test_cli_passes_no_provider_unless_one_is_given(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(llm, "decision_call_from_spec",
                        lambda spec, provider=None, key_env=None: seen.update(provider=provider) or _always_nobody)
    assert main(_cli(tmp_path, "--judge", "decision:m")) == 0
    assert seen == {"provider": None}                # the adapter then asks for zero data retention
    assert main(_cli(tmp_path, "--judge", "decision:m", "--decision-provider", "{}")) == 0
    assert seen == {"provider": {}}


def test_cli_rejects_a_decision_spec_without_a_model(tmp_path, capsys):
    assert main(_cli(tmp_path, "--judge", "decision:")) == 2
    assert "--judge decision:" in capsys.readouterr().out


@pytest.mark.parametrize("value", ["[1]", "not json", '"zdr"'])
def test_cli_rejects_a_provider_that_is_not_an_object(tmp_path, value):
    with pytest.raises(SystemExit) as exc:
        main(_cli(tmp_path, "--judge", "decision:m", "--decision-provider", value))
    assert exc.value.code == 2


def test_cli_passes_the_decision_key_variable_only_when_named(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(llm, "decision_call_from_spec",
                        lambda spec, provider=None, key_env=None: seen.update(key_env=key_env) or _always_nobody)
    monkeypatch.setenv("MY_DECISION_KEY", "host-key")
    assert main(_cli(tmp_path, "--judge", "decision:m@https://decide.example.com/v1")) == 0
    assert seen == {"key_env": None}
    assert main(_cli(tmp_path, "--judge", "decision:m@https://decide.example.com/v1",
                     "--decision-key-env", "MY_DECISION_KEY")) == 0
    assert seen == {"key_env": "MY_DECISION_KEY"}


def test_cli_refuses_to_start_when_the_named_decision_key_is_not_set(tmp_path, monkeypatch, capsys):
    name = "abc_DEF_0123456789_looks_like_a_key"     # a key pasted by mistake can look like a variable name
    monkeypatch.delenv(name, raising=False)
    code = main(_cli(tmp_path, "--judge", "decision:m@https://decide.example.com/v1", "--decision-key-env", name))
    assert code == 2
    out = capsys.readouterr().out
    assert "named by --decision-key-env is not set" in out and name not in out


def _record_posts(monkeypatch, sent):
    def post(url, headers, body, timeout):
        sent.append((url, headers.get("Authorization")))
        return {"answers": {}}                         # no answers: the decision is an error, nothing else
    monkeypatch.setattr(llm, "_post", post)


def test_the_named_key_goes_only_to_the_base_url_and_openrouter_keeps_its_own(tmp_path, monkeypatch):
    sent = []
    _record_posts(monkeypatch, sent)
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-key")
    monkeypatch.setenv("MY_DECISION_KEY", "host-key")
    code = main(_cli(tmp_path, "--judge", "decision:m", "--judge", "decision:m@https://decide.example.com/v1",
                     "--decision-key-env", "MY_DECISION_KEY"))
    assert code == 0
    by_url = {url: auth for url, auth in sent}
    assert by_url == {"https://openrouter.ai/api/v1/systemone": "Bearer or-key",
                      "https://decide.example.com/v1/systemone": "Bearer host-key"}


def test_one_key_for_two_servers_is_refused(tmp_path, monkeypatch, capsys):
    sent = []
    _record_posts(monkeypatch, sent)
    monkeypatch.setenv("MY_DECISION_KEY", "host-key")
    code = main(_cli(tmp_path, "--judge", "decision:m@https://a.example.com/v1",
                     "--judge", "decision:m@https://b.example.com/v1", "--decision-key-env", "MY_DECISION_KEY"))
    assert code == 2 and sent == []
    assert "more than one base URL" in capsys.readouterr().out
    assert main(_cli(tmp_path, "--judge", "decision:m@https://a.example.com/v1",
                     "--judge", "decision:n@https://a.example.com/v1/", "--decision-key-env", "MY_DECISION_KEY")) == 0


@pytest.mark.parametrize("value", ["sk-abc123-not-a-name", "1KEY", "MY KEY", "", "K" + "abc123" * 11])
def test_cli_takes_a_variable_name_not_a_key(tmp_path, value, capsys):
    with pytest.raises(SystemExit) as exc:
        main(_cli(tmp_path, "--judge", "decision:m@https://decide.example.com/v1", "--decision-key-env", value))
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "the name of an environment variable" in err
    assert "abc123" not in err                      # a key pasted by mistake is not echoed back


def test_cli_rejects_a_decision_key_variable_without_a_decision_judge(tmp_path, capsys):
    assert main(_cli(tmp_path, "--decision-key-env", "MY_DECISION_KEY")) == 2
    assert main(_cli(tmp_path, "--judge", "openai:m", "--decision-key-env", "MY_DECISION_KEY")) == 2
    assert main(_cli(tmp_path, "--judge", "decision:m", "--decision-key-env", "MY_DECISION_KEY")) == 2
    assert "--judge decision:<model>@<base_url>" in capsys.readouterr().out


@pytest.mark.parametrize("base", ["http://decide.example.com/v1", "ftp://decide.example.com/v1"])
def test_cli_sends_a_named_key_only_over_https_or_to_this_machine(tmp_path, monkeypatch, capsys, base):
    sent = []
    _record_posts(monkeypatch, sent)
    monkeypatch.setenv("MY_DECISION_KEY", "host-key")
    assert main(_cli(tmp_path, "--judge", f"decision:m@{base}", "--decision-key-env", "MY_DECISION_KEY")) == 2
    assert sent == [] and "only over https" in capsys.readouterr().out
    for local in ("http://localhost:8000/v1", "http://127.0.0.1:8000/v1", "http://[::1]:8000/v1"):
        assert main(_cli(tmp_path, "--judge", f"decision:m@{local}", "--decision-key-env", "MY_DECISION_KEY")) == 0


def test_cli_rejects_an_empty_base_url(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MY_DECISION_KEY", "host-key")
    assert main(_cli(tmp_path, "--judge", "decision:m@", "--decision-key-env", "MY_DECISION_KEY")) == 2
    assert main(_cli(tmp_path, "--judge", "decision:m@")) == 2
    assert "no base URL after @" in capsys.readouterr().out
