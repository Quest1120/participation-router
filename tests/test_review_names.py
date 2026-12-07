"""Review follow-up: how people and AI members are matched by @handle and by sender name."""
from datetime import datetime, timedelta

from participation_router.router import AIMember, Message, Room, collect_signals, decide

T0 = datetime(2026, 11, 26, 10, 0, 0)
ASSIST = AIMember("Assistant", "assistant", default=True)


def msg(i, sender, text, s=0, ai=False):
    return Message(f"m{i}", T0 + timedelta(seconds=s), sender, ai, text)


def quiet_room_decision(people, text, members=(ASSIST,)):
    room = Room(tuple(people), tuple(members))
    history = [msg(0, "Assistant", "done", s=0, ai=True)]     # an AI reply long ago: not a new team
    return decide(msg(1, people[-1], text, s=3600), room, history)


def test_first_name_at_mention_of_full_name_person_is_rule_2():
    d = quiet_room_decision(("Maya Chen", "Alice Wu"), "@Maya 帮我看下这个 PR")
    assert d.decided_by == "rule 2" and d.signals["mentioned_people"] == ["maya"]


def test_full_name_at_mention_parses_to_first_name_and_is_rule_2():
    d = quiet_room_decision(("Imre Solheim", "Tom"), "@Imre Solheim can you book the projector")
    assert d.decided_by == "rule 2"


def test_shared_first_name_still_counts_as_a_person():
    d = quiet_room_decision(("Maya Chen", "Maya Lin", "Tom"), "@Maya check this")
    assert d.decided_by == "rule 2" and d.responders == []


def test_first_name_equal_to_ai_handle_goes_to_the_ai_member():
    coder = AIMember("Coder", "coder")
    d = quiet_room_decision(("Coder Smith", "Tom"), "@coder look", members=(ASSIST, coder))
    assert d.decided_by == "rule 1" and d.responders == ["Coder"]
    assert d.signals["mentioned_people"] == []


def test_sender_name_case_and_spaces_do_not_make_a_second_person():
    room = Room(("Tom", "Maya"), (ASSIST,))
    history = [msg(0, "Tom", "pushing now")]
    s = collect_signals(msg(1, " tom", "and the docs too", s=10), room, history)
    assert s["people_talking"] is False


def test_exact_single_name_person_still_counts_when_an_ai_member_shares_the_display_name():
    # before the patch "@sam" called the person "Sam" (rule 2); deriving first names must not undo that
    d = quiet_room_decision(("Sam", "Tom"), "@sam can you check", members=(ASSIST, AIMember("Sam", "sambot")))
    assert d.decided_by == "rule 2" and d.signals["mentioned_people"] == ["sam"]


def test_first_name_equal_to_an_ai_display_name_goes_to_the_judge():
    d = quiet_room_decision(("Maya Chen", "Tom"), "@maya look", members=(ASSIST, AIMember("Maya", "helper")))
    assert d.decided_by == "needs judge" and d.signals["mentioned_people"] == []
