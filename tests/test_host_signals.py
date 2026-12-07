"""Host signals: mentions the host already resolved (`Message.mentions`) and its own windows (`RouterConfig`).

Pure logic, no model and no network. A fake side call stands in for the judge where one is needed.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict
from datetime import datetime, timedelta
import json
from pathlib import Path

import pytest

import participation_router
from participation_router import replay, routers, scoring
from participation_router.baselines import mention_followup_baseline
from participation_router.judge import decide_resolved, judge_inputs
from participation_router.records import build_record
from participation_router.router import (
    AT_ALL_HANDLES,
    FOLLOWUP_WINDOW_S,
    AIMember,
    Mentions,
    Message,
    Room,
    RouterConfig,
    collect_signals,
    decide,
    message_mentions,
    validate_input,
)

CHATS = Path(__file__).resolve().parents[1] / "chats"
T0 = datetime(2026, 11, 12, 9, 0)
ROOM = Room(
    ("Maya", "Tom"),
    (AIMember("Assistant", "assistant", "coordinates the team", True, ref="member-1"),
     AIMember("Analyst", "analyst", "analyses data", ref="member-2")),
)


def person(mid: str, seconds: float, sender: str, text: str, mentions: Mentions | None = None) -> Message:
    return Message(mid, T0 + timedelta(seconds=seconds), sender, False, text, mentions=mentions)


def ai(mid: str, seconds: float, sender: str, text: str) -> Message:
    return Message(mid, T0 + timedelta(seconds=seconds), sender, True, text)


# ---------------------------------------------------------------- structured mentions

@pytest.mark.parametrize("entry", ["analyst", "ANALYST", "Analyst", "member-2", "Member-2"])
def test_a_structured_ai_mention_is_rule_1_without_an_at_in_the_text(entry):
    d = decide(person("m1", 0, "Maya", "can you chart unit sales by region", Mentions(ai=(entry,))), ROOM, [])
    assert (d.decided_by, d.responders, d.mode) == ("rule 1", ["Analyst"], "reply")
    assert d.signals["mentioned_ai"] == ["Analyst"]


def test_structured_mentions_replace_an_at_handle_written_in_the_text():
    d = decide(person("m1", 0, "Maya", "@assistant look at this", Mentions(ai=("analyst",))), ROOM, [])
    assert (d.decided_by, d.responders) == ("rule 1", ["Analyst"])


def test_empty_mentions_turn_text_parsing_off():
    text = "@assistant please help, @all and @Tom too"
    assert decide(person("m1", 0, "Maya", text), ROOM, []).decided_by == "rule 1"
    d = decide(person("m1", 0, "Maya", text, Mentions()), ROOM, [])
    assert d.decided_by != "rule 1" and d.responders == []
    assert (d.signals["mentioned_ai"], d.signals["mentioned_people"], d.signals["at_all"]) == ([], [], False)


def test_people_only_mentions_are_rule_2_and_keep_the_hosts_labels():
    d = decide(person("m1", 0, "Maya", "can you take this one", Mentions(people=("User-17", "user-17", "Tom"))),
               ROOM, [])
    assert (d.decided_by, d.responders, d.mode) == ("rule 2", [], "silent")
    assert d.signals["mentioned_people"] == ["user-17", "tom"]      # lowercased, once each, in order


def test_everyone_goes_to_the_judge_as_an_at_all():
    d = decide(person("m1", 0, "Maya", "status by noon please", Mentions(everyone=True)), ROOM, [])
    assert d.decided_by == "needs judge" and d.signals["judge_context"] == ["at_all"]
    # an @all with people named as well is still the judge's
    both = decide(person("m1", 0, "Maya", "status by noon", Mentions(people=("tom",), everyone=True)), ROOM, [])
    assert both.signals["judge_context"] == ["at_all"]


def test_an_ai_entry_that_matches_no_current_member_is_ignored():
    gone = decide(person("m1", 0, "Maya", "what is the status", Mentions(ai=("former-member",))), ROOM, [])
    assert gone.decided_by != "rule 1" and gone.signals["mentioned_ai"] == []
    mixed = decide(person("m1", 0, "Maya", "what is the status", Mentions(ai=("former-member", "analyst"))), ROOM, [])
    assert (mixed.decided_by, mixed.responders) == ("rule 1", ["Analyst"])


def test_ai_entries_are_deduplicated_in_order_and_rule_1_beats_people_and_everyone():
    mentions = Mentions(ai=("member-2", "assistant", "Analyst", "ASSISTANT"), people=("tom",), everyone=True)
    d = decide(person("m1", 0, "Maya", "both of you, please", mentions), ROOM, [])
    assert (d.decided_by, d.responders) == ("rule 1", ["Analyst", "Assistant"])


def test_a_ref_wins_over_another_members_handle_or_name():
    room = Room(("Maya",), (AIMember("Assistant", "assistant", "", True, ref="analyst"),
                           AIMember("Analyst", "analyst-bot", "", ref="member-2")))
    assert message_mentions(person("m1", 0, "Maya", "hi", Mentions(ai=("analyst",))), room).ai == ("Assistant",)


def test_message_mentions_reads_the_text_only_when_the_host_gave_none():
    text = "@analyst and @Tom, see @all"
    parsed = message_mentions(person("m1", 0, "Maya", text), ROOM)
    assert (parsed.ai, parsed.people, parsed.everyone, parsed.any) == (("Analyst",), ("tom",), True, True)
    given = message_mentions(person("m1", 0, "Maya", text, Mentions()), ROOM)
    assert (given.ai, given.people, given.everyone, given.any) == ((), (), False, False)


def test_mention_only_router_goes_by_structured_mentions():
    router = routers.MentionOnly()
    msg = person("m1", 0, "Maya", "@assistant chart this", Mentions(ai=("member-2",)))
    assert asyncio.run(router.choose(ROOM, [], msg)).members == ["Analyst"]
    by_text = person("m2", 0, "Maya", "@assistant chart this")
    assert asyncio.run(router.choose(ROOM, [], by_text)).members == ["Assistant"]


# ---------------------------------------------------------------- the mention + follow-up baseline

def test_baseline_honours_a_structured_mention_on_a_history_message():
    asked = person("m1", 0, "Maya", "summarise the launch plan", Mentions(ai=("member-1",)))
    history = [asked, ai("a1", 30, "Assistant", "Here is the summary.")]
    follow = person("m2", 90, "Maya", "and the risks?")
    assert mention_followup_baseline(asked, ROOM, []).responders == ["member-1"]
    assert mention_followup_baseline(follow, ROOM, history).mode == "assess_followup"
    # the same history without the host's mention has no request to follow up
    plain = [person("m1", 0, "Maya", "summarise the launch plan"), history[1]]
    assert mention_followup_baseline(follow, ROOM, plain).mode == "silent"


def test_baseline_ignores_a_text_handle_when_the_history_message_has_structured_mentions():
    history = [person("m1", 0, "Maya", "@assistant summarise the launch plan", Mentions()),
               ai("a1", 30, "Assistant", "Here is the summary.")]
    assert mention_followup_baseline(person("m2", 90, "Maya", "and the risks?"), ROOM, history).mode == "silent"


def test_any_structured_mention_on_the_new_message_closes_the_baselines_follow_up():
    history = [person("m1", 0, "Maya", "@assistant summarise the launch plan"),
               ai("a1", 30, "Assistant", "Here is the summary.")]
    follow = person("m2", 90, "Maya", "and the risks?", Mentions(ai=("former-member",)))
    assert mention_followup_baseline(follow, ROOM, history).mode == "silent"


def test_baseline_follow_up_window_follows_the_config():
    history = [person("m1", 0, "Maya", "@assistant summarise the launch plan"),
               ai("a1", 30, "Assistant", "Here is the summary.")]
    late = person("m2", 30 + FOLLOWUP_WINDOW_S + 1, "Maya", "and the risks?")
    assert mention_followup_baseline(late, ROOM, history).mode == "silent"
    wide = RouterConfig(followup_window_s=FOLLOWUP_WINDOW_S + 1)
    assert mention_followup_baseline(late, ROOM, history, config=wide).mode == "assess_followup"


# ---------------------------------------------------------------- config: windows

FOLLOW_HISTORY = [person("m1", 0, "Maya", "@assistant summarise the launch plan"),
                  ai("a1", 30, "Assistant", "Here is the summary.")]


def test_rule_6_window_is_the_configured_one_at_the_boundary():
    at_edge = person("m2", 30 + 120, "Maya", "and the risks?")
    past_edge = person("m2", 30 + 121, "Maya", "and the risks?")
    assert "within 120s (rule 6)" in decide(at_edge, ROOM, FOLLOW_HISTORY).reason
    assert decide(past_edge, ROOM, FOLLOW_HISTORY).reason == "unclear (rule 8)"

    wide = RouterConfig(followup_window_s=121)
    d = decide(past_edge, ROOM, FOLLOW_HISTORY, config=wide)
    assert d.reason == "follow-up to Assistant within 121s (rule 6)" and d.signals["judge_context"] == ["follow_up"]
    assert decide(person("m2", 30 + 122, "Maya", "and the risks?"), ROOM, FOLLOW_HISTORY,
                  config=wide).reason == "unclear (rule 8)"

    narrow = RouterConfig(followup_window_s=60)
    assert decide(person("m2", 90, "Maya", "and the risks?"), ROOM, FOLLOW_HISTORY, config=narrow).reason.endswith(
        "within 60s (rule 6)")
    assert decide(person("m2", 91, "Maya", "and the risks?"), ROOM, FOLLOW_HISTORY,
                  config=narrow).reason == "unclear (rule 8)"


def test_rule_5_gap_is_the_configured_one_at_the_boundary():
    history = [*FOLLOW_HISTORY, person("m2", 1000, "Tom", "Maya, did you push the fix?")]
    at_edge = person("m3", 1180, "Maya", "yes, just now")
    past_edge = person("m3", 1181, "Maya", "yes, just now")
    assert decide(at_edge, ROOM, history).decided_by == "rule 5"
    assert decide(past_edge, ROOM, history).signals["people_talking"] is False

    wide = decide(past_edge, ROOM, history, config=RouterConfig(people_talking_gap_s=181))
    assert (wide.decided_by, wide.reason) == ("rule 5", "people talking to each other (answers Tom)")
    narrow = decide(at_edge, ROOM, history, config=RouterConfig(people_talking_gap_s=179))
    assert narrow.signals["people_talking"] is False and narrow.decided_by == "needs judge"


def test_asker_gap_is_the_configured_one():
    # Maya wrote 700 s before the AI message: by default too long ago to be the person it answered, so
    # anyone may follow it up; with a longer gap she is its asker and Tom's message is not a follow-up.
    history = [person("m1", 0, "Maya", "remind us about the review"),
               ai("a1", 700, "Assistant", "Reminder: the review starts in ten minutes.")]
    tom = person("m2", 730, "Tom", "which room is it in?")
    assert decide(tom, ROOM, history).signals["follow_up_member"] == "Assistant"
    d = decide(tom, ROOM, history, config=RouterConfig(asker_gap_s=700))
    assert d.signals["follow_up_member"] is None and d.reason == "unclear (rule 8)"
    assert decide(tom, ROOM, history, config=RouterConfig(asker_gap_s=699)).signals["follow_up_member"] == "Assistant"


def test_exchange_lookback_is_the_configured_one():
    lines = ["Maya, did you see the build?", "yes", "ok good", "fixing it", "thanks", "nearly there", "great"]
    history = [ai("a0", 0, "Assistant", "The build finished.")]
    history += [person(f"m{i}", 1000 + 10 * i, "Tom" if i % 2 == 0 else "Maya", text) for i, text in enumerate(lines)]
    msg = person("m9", 1000 + 10 * len(lines), "Maya", "pushed")
    # the line that addressed Maya is seven back: outside the default six
    assert decide(msg, ROOM, history).decided_by == "needs judge"
    d = decide(msg, ROOM, history, config=RouterConfig(exchange_lookback=7))
    assert (d.decided_by, d.reason) == ("rule 5", "people talking to each other (exchange with Tom)")


# ---------------------------------------------------------------- config: @all words

def test_custom_at_all_handles_replace_the_default_set():
    config = RouterConfig(at_all_handles=frozenset({"Team", "equipo"}))
    team = person("m1", 0, "Maya", "@team standup moves to 10")
    assert decide(team, ROOM, []).signals["at_all"] is False
    d = decide(team, ROOM, [], config=config)
    assert d.signals["at_all"] is True and d.signals["judge_context"] == ["at_all"]
    assert decide(person("m2", 0, "Maya", "@EQUIPO standup moves to 10"), ROOM, [], config=config).signals["at_all"]
    # the default words are not added to a custom set
    everyone = person("m3", 0, "Maya", "@all standup moves to 10")
    assert decide(everyone, ROOM, []).signals["at_all"] is True
    assert decide(everyone, ROOM, [], config=config).signals["at_all"] is False


def test_at_all_handles_do_not_apply_to_structured_mentions():
    config = RouterConfig(at_all_handles=frozenset({"team"}))
    msg = person("m1", 0, "Maya", "@team standup moves to 10", Mentions())
    assert decide(msg, ROOM, [], config=config).signals["at_all"] is False


# ---------------------------------------------------------------- config reaches every entry point

def _side_call(sink: list):
    async def side_call(prompt, *, max_tokens, purpose, module, tier, timeout):
        sink.append(prompt)
        return '{"who": "Assistant", "confidence": 0.95, "reason": "a follow-up"}', None
    return side_call


def test_decide_resolved_and_judge_inputs_take_the_config():
    late = person("m2", 30 + 200, "Maya", "and the risks?")
    config = RouterConfig(followup_window_s=300)
    prompts: list = []
    d, verdict = asyncio.run(decide_resolved(late, ROOM, FOLLOW_HISTORY, side_call=_side_call(prompts), config=config))
    assert (d.decided_by, d.responders, verdict.who) == ("judge", ["Assistant"], "Assistant")
    base = decide(late, ROOM, FOLLOW_HISTORY, config=config)
    assert "within 300s (rule 6)" in base.reason
    assert judge_inputs(late, ROOM, FOLLOW_HISTORY, base, config=config)["followup_member"] == "Assistant"
    # without the config the same message is rule 8, and the judge is not told of a follow-up
    assert judge_inputs(late, ROOM, FOLLOW_HISTORY, decide(late, ROOM, FOLLOW_HISTORY))["followup_member"] is None


def test_participation_router_and_build_record_take_the_config():
    late = person("m2", 30 + 200, "Maya", "and the risks?")
    config = RouterConfig(followup_window_s=300)
    prompts: list = []
    rules_only = asyncio.run(routers.ParticipationRouter(config=config).choose(ROOM, FOLLOW_HISTORY, late))
    assert (rules_only.members, rules_only.note) == ([], "needs judge")
    judged = asyncio.run(routers.ParticipationRouter(_side_call(prompts), config=config)
                         .choose(ROOM, FOLLOW_HISTORY, late))
    assert judged.members == ["Assistant"] and len(prompts) == 1

    base = decide(late, ROOM, FOLLOW_HISTORY, config=config)
    assert build_record(late, ROOM, FOLLOW_HISTORY, base).baseline_mode == "silent"
    assert build_record(late, ROOM, FOLLOW_HISTORY, base, config=config).baseline_mode == "assess_followup"


# ---------------------------------------------------------------- chat files

def _write_chat(folder: Path, name: str, lines: list[dict]) -> Path:
    room = {"people": ["Maya", "Tom"],
            "ai_members": [{"name": "Assistant", "handle": "assistant", "default": True},
                           {"name": "Analyst", "handle": "analyst"}]}
    (folder / f"{name}.room.json").write_text(json.dumps(room), encoding="utf-8")
    (folder / f"{name}.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    return folder / name


def test_chat_file_mentions_load_into_the_message_and_route(tmp_path, capsys):
    lines = [
        {"id": "m1", "ts": "2026-11-12T09:00:00", "sender": "Maya", "text": "chart unit sales by region",
         "mentions": {"ai": ["analyst"]}, "expect": ["Analyst"], "expect_rule": "rule 1"},
        {"id": "a1", "ts": "2026-11-12T09:01:00", "sender": "Analyst", "sender_is_ai": True, "text": "Here it is."},
        {"id": "m2", "ts": "2026-11-12T09:20:00", "sender": "Maya", "text": "@assistant can you take the deck",
         "mentions": {"ai": [], "people": ["Tom"], "everyone": False}, "expect": [], "expect_rule": "rule 2"},
        {"id": "m3", "ts": "2026-11-12T09:40:00", "sender": "Tom", "text": "@assistant draft the summary",
         "expect": ["Assistant"], "expect_rule": "rule 1"},
    ]
    stem = _write_chat(tmp_path, "with_mentions", lines)
    [(chat, _room, messages)] = scoring.load_chats(tmp_path)
    assert chat == "with_mentions"
    assert [m.mentions for m in messages] == [Mentions(ai=("analyst",)), None, Mentions(people=("Tom",)), None]
    assert replay.run(stem) == 0
    assert "3/3 routed messages match" in capsys.readouterr().out


def test_practice_chats_carry_no_mentions_object():
    for _chat, _room, messages in scoring.load_chats(CHATS):
        assert all(m.mentions is None for m in messages)


@pytest.mark.parametrize("mentions, needle", [
    ({"ai": ["analyst"], "users": ["Tom"]}, "'users'"),
    ({"ai": "analyst"}, '"ai" must be a list of strings'),
    ({"people": [17]}, '"people" must be a list of strings'),
    ({"everyone": "yes"}, '"everyone" must be true or false'),
    (["analyst"], "must be an object"),
])
def test_a_bad_mentions_object_in_a_chat_file_names_the_chat_and_message(tmp_path, mentions, needle):
    line = {"id": "m7", "ts": "2026-11-12T09:00:00", "sender": "Maya", "text": "hello", "mentions": mentions}
    stem = _write_chat(tmp_path, "broken_chat", [line])
    for load in (lambda: scoring.load_chats(tmp_path), lambda: replay.run(stem)):
        with pytest.raises(ValueError) as err:
            load()
        assert "broken_chat" in str(err.value) and "'m7'" in str(err.value) and needle in str(err.value)


# ---------------------------------------------------------------- validation

@pytest.mark.parametrize("mentions", [
    "assistant", ("assistant",), {"ai": ["assistant"]},
    Mentions(ai="assistant"), Mentions(people="Tom"), Mentions(ai=(1,)), Mentions(everyone="yes"),
])
def test_bad_mentions_raise_type_error_on_the_message_and_in_history(mentions):
    bad = person("m1", 0, "Maya", "hello", mentions)
    with pytest.raises(TypeError, match="'m1'.*[Mm]entions"):
        decide(bad, ROOM, [])
    with pytest.raises(TypeError, match="'m1'.*[Mm]entions"):
        decide(person("m2", 10, "Maya", "hello again"), ROOM, [bad])
    with pytest.raises(TypeError):
        asyncio.run(decide_resolved(bad, ROOM, []))


def test_a_list_of_entries_is_accepted_like_a_tuple():
    d = decide(person("m1", 0, "Maya", "chart this", Mentions(ai=["analyst"], people=["Tom"])), ROOM, [])
    assert (d.decided_by, d.responders) == ("rule 1", ["Analyst"])


@pytest.mark.parametrize("config", [
    {"followup_window_s": 60}, 120, "default",
    RouterConfig(followup_window_s="120"), RouterConfig(people_talking_gap_s=True),
    RouterConfig(exchange_lookback=2.5), RouterConfig(at_all_handles="all"),
    RouterConfig(at_all_handles=frozenset({1})),
])
def test_a_bad_config_raises_type_error(config):
    msg = person("m1", 0, "Maya", "hello")
    with pytest.raises(TypeError, match="config|RouterConfig"):
        decide(msg, ROOM, [], config=config)
    with pytest.raises(TypeError):
        validate_input(msg, ROOM, [], config=config)
    with pytest.raises(TypeError):
        asyncio.run(decide_resolved(msg, ROOM, [], config=config))


@pytest.mark.parametrize("field", ["followup_window_s", "asker_gap_s", "people_talking_gap_s", "exchange_lookback"])
@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_windows_raise_value_error(field, value):
    msg = person("m1", 0, "Maya", "hello")
    with pytest.raises(ValueError, match=f"RouterConfig.{field} must be greater than 0"):
        decide(msg, ROOM, [], config=RouterConfig(**{field: value}))
    with pytest.raises(ValueError):
        asyncio.run(decide_resolved(msg, ROOM, [], config=RouterConfig(**{field: value})))


def test_fractional_windows_are_valid():
    d = decide(person("m2", 30 + 90.5, "Maya", "and the risks?"), ROOM, FOLLOW_HISTORY,
               config=RouterConfig(followup_window_s=90.5))
    assert d.reason.endswith("within 90.5s (rule 6)")


# ---------------------------------------------------------------- defaults are unchanged

def test_config_defaults_are_the_module_constants():
    config = RouterConfig()
    assert (config.followup_window_s, config.asker_gap_s, config.people_talking_gap_s, config.exchange_lookback) == (
        120, 600, 180, 6)
    assert config.at_all_handles == AT_ALL_HANDLES
    assert Message("m1", T0, "Maya", False, "hello").mentions is None


def test_top_level_exports():
    assert participation_router.Mentions is Mentions
    assert participation_router.RouterConfig is RouterConfig


def _as_bytes(decision) -> bytes:
    return json.dumps(asdict(decision), sort_keys=True, ensure_ascii=False).encode("utf-8")


def test_practice_chat_decisions_are_byte_identical_with_and_without_a_default_config():
    chats = scoring.load_chats(CHATS)
    assert [name for name, _room, _messages in chats] == ["chat_a", "chat_b", "chat_c", "chat_d"]
    compared = 0
    for _name, room, messages in chats:
        history: list[Message] = []
        for msg in messages:
            if not msg.sender_is_ai:
                plain = decide(msg, room, history)
                configured = decide(msg, room, history, config=RouterConfig())
                assert _as_bytes(plain) == _as_bytes(configured), msg.id
                assert collect_signals(msg, room, history) == collect_signals(msg, room, history, config=RouterConfig())
                assert mention_followup_baseline(msg, room, history) == mention_followup_baseline(
                    msg, room, history, config=RouterConfig())
                compared += 1
            history.append(msg)
    assert compared > 20
