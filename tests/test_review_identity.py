"""Member identity: a responder is always one current AI member of the room, resolvable to one ref."""

from datetime import datetime, timedelta

from participation_router.records import build_record
from participation_router.router import AIMember, Message, Room, decide

T0 = datetime(2026, 11, 26, 10, 0, 0)


def at(s):
    return T0 + timedelta(seconds=s)


WRITER = AIMember("Writer", "writer", default=True, ref="writer-id")
ANALYST = AIMember("Analyst", "analyst", ref="analyst-id")
ROOM = Room(("Alice", "Bob"), (WRITER, ANALYST))


def person(i, s, text, sender="Alice", **kw):
    return Message(i, at(s), sender, False, text, **kw)


def ai(i, s, sender, text="done"):
    return Message(i, at(s), sender, True, text)


# ---- duplicate identities are an explicit error, not a silent first-match

def test_mention_by_handle_is_logged_under_that_members_ref():
    msg = person("m1", 0, "@analyst 请查一下")
    dec = decide(msg, ROOM, [])
    assert dec.responders == ["Analyst"]
    assert build_record(msg, ROOM, [], dec).responders == ["analyst-id"]


# ---- a member who has left (or was renamed) is never a responder

def test_quote_of_a_member_who_left_chooses_nobody_by_rule_3():
    history = [person("m1", 0, "draft the memo"), ai("a1", 5, "DraftBot", "here is the draft")]
    msg = person("m2", 600, "改一下第二段", quote_of="a1")
    dec = decide(msg, ROOM, history)
    assert dec.signals["quoted_ai"] is None
    assert dec.decided_by != "rule 3"
    assert "DraftBot" not in dec.responders


def test_quote_of_a_current_member_uses_its_current_name():
    history = [person("m1", 0, "draft the memo"), ai("a1", 5, "writer", "here is the draft")]
    msg = person("m2", 600, "改一下第二段", quote_of="a1")
    dec = decide(msg, ROOM, history)
    assert (dec.decided_by, dec.responders) == ("rule 3", ["Writer"])
    assert build_record(msg, ROOM, history, dec).responders == ["writer-id"]


def test_open_run_of_a_member_who_left_is_dropped():
    msg = person("m1", 0, "ok continue", open_runs=("DraftBot",))
    dec = decide(msg, ROOM, [])
    assert dec.signals["open_ai"] == []
    assert dec.decided_by != "rule 4"


def test_open_runs_keep_only_current_members():
    msg = person("m1", 0, "ok continue", open_runs=("DraftBot", "Analyst"))
    dec = decide(msg, ROOM, [])
    assert (dec.decided_by, dec.responders, dec.mode) == ("rule 4", ["Analyst"], "continue_task")
    assert build_record(msg, ROOM, [], dec).responders == ["analyst-id"]


def test_follow_up_to_a_member_who_left_is_not_a_follow_up():
    history = [person("m1", 0, "summarise this"), ai("a1", 10, "DraftBot", "summary: ...")]
    dec = decide(person("m2", 30, "and the second part"), ROOM, history)
    assert dec.signals["follow_up_member"] is None
    assert "rule 6" not in dec.reason


def test_every_rule_responder_resolves_to_one_current_member():
    history = [person("m1", 0, "draft"), ai("a1", 5, "DraftBot"), ai("a2", 6, "Writer")]
    for msg in (person("m2", 600, "x", quote_of="a1"), person("m3", 600, "y", open_runs=("DraftBot",)),
                person("m4", 600, "z", quote_of="a2")):
        dec = decide(msg, ROOM, history)
        assert all(ROOM.by_name(n) for n in dec.responders)
        assert len(build_record(msg, ROOM, history, dec).responders) == len(dec.responders)


def test_follow_up_judge_still_sees_the_members_messages_when_sender_case_differs():
    import asyncio

    from participation_router.judge import decide_resolved
    history = [person("m1", 0, "summarise this"), ai("a1", 10, "writer", "summary: three points")]
    prompts = []

    async def side_call(prompt, **kw):
        prompts.append(prompt)
        return '{"who": "nobody", "confidence": 0.9}', None

    dec, _ = asyncio.run(decide_resolved(person("m2", 30, "and the second part"), ROOM, history, side_call=side_call))
    assert dec.signals["follow_up_member"] == "Writer"
    assert "summary: three points" in prompts[0]
