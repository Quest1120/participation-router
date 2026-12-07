"""Participation Router: the practice chats replay to their spec answers, and mention edges.

Pure logic, no DB/model/network — runs in CI. Judge cases replay as needs_judge (no model call);
chats A, B, C are the design's practice chats with the right decision and rule per message.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from participation_router.replay import load_messages, load_room, to_message
from participation_router.router import AIMember, Message, Room, decide, parse_mentions

CHATS = Path(__file__).resolve().parents[1] / "chats"


def _replay(stem: str):
    room = load_room(CHATS / f"{stem}.room.json")
    rows = load_messages(CHATS / f"{stem}.jsonl")
    history: list[Message] = []
    results = []
    for row in rows:
        msg = to_message(row)
        if msg.sender_is_ai:
            history.append(msg)
            continue
        dec = decide(msg, room, history)
        results.append((row, dec))
        history.append(msg)
    return results


def _check(stem: str):
    for row, dec in _replay(stem):
        if "expect" not in row:
            continue
        got = set(dec.responders)
        want = set(row["expect"])
        assert got == want, f"{row['id']}: responders {got} != {want} ({dec.reason})"
        assert dec.decided_by == row["expect_rule"], \
            f"{row['id']}: decided_by {dec.decided_by!r} != {row['expect_rule']!r}"


def test_chat_a_people_and_assistant():
    _check("chat_a")


def test_chat_b_all_unclear_go_to_judge():
    _check("chat_b")
    # every routed message in B is a judge case in R1
    assert all(dec.decided_by == "needs judge" for row, dec in _replay("chat_b") if "expect" in row)


def test_chat_c_several_ai_members():
    _check("chat_c")
    # C12 (@all + two named members) routes to both, not the default
    c12 = next(dec for row, dec in _replay("chat_c") if row["id"] == "C12")
    assert set(c12.responders) == {"Analyst", "Research Agent"}


def test_mentions_ignore_code_and_email():
    assert parse_mentions("hi @assistant") == ["assistant"]
    assert parse_mentions("type `@assistant` and your question") == []   # @ in code (A9)
    assert parse_mentions("email maya@example.com about it") == []  # email, not a mention
    assert parse_mentions("@all standup moves") == ["all"]
    assert parse_mentions("@Analyst and @research please") == ["analyst", "research"]


def test_mentions_end_at_unicode_punctuation_and_exclude_quotes():
    # Chinese comma / no space after the name: the handle ends at the punctuation
    assert parse_mentions("@Assistant，帮我看看") == ["assistant"]
    assert parse_mentions("@所有人，明天开会") == ["所有人"]
    # quoted and blockquoted examples are not live mentions
    assert parse_mentions('look at "@Assistant" for the syntax') == []
    assert parse_mentions("> @Assistant said this earlier") == []


def test_duplicate_mention_is_one_responder():
    room = Room(("Maya",), (AIMember("Analyst", "analyst", "", False),
                            AIMember("Assistant", "assistant", "", True)))
    msg = Message("m1", datetime(2026, 11, 12, 9, 0), "Maya", False,
                  "@analyst do X, and @analyst also do Y")
    dec = decide(msg, room, [])
    assert dec.responders == ["Analyst"]   # deduped in order, not a pile-on ["Analyst","Analyst"]


def test_chat_d_tours_every_rule_and_hand_over():
    _check("chat_d")
    # one scenario that fires every rule once (rule 1 twice: @mention + @all)
    fired = {dec.decided_by for row, dec in _replay("chat_d") if "expect" in row}
    assert fired == {"rule 1", "rule 2", "rule 3", "rule 4", "rule 5", "needs judge"}
    # the judge rows come from different rules (7 = new team, 6 = follow-up, 8 = else)
    reasons = {row["id"]: dec.reason for row, dec in _replay("chat_d")}
    assert "rule 7" in reasons["D1"] and "rule 6" in reasons["D12"] and "rule 8" in reasons["D10"]


def test_new_team_goes_to_the_judge():
    # Rule 7 no longer answers by itself: on chats we did not write it replied to chatter in every room.
    room = Room(("Maya",), (AIMember("Assistant", "assistant", "", True),))
    msg = Message("m1", datetime(2026, 11, 12, 9, 0), "Maya", False, "Can someone list the open bugs?")
    dec = decide(msg, room, [])   # no history: never had an AI reply
    assert dec.responders == [] and dec.decided_by == "needs judge" and "rule 7" in dec.reason
    assert dec.signals["team_has_ai_reply"] is False


def _talk(*lines, people=("Maya", "Tom", "Priya"), start_ai=True):
    """A room where people write one minute apart; returns the decision for the last line."""
    room = Room(people, (AIMember("Assistant", "assistant", "", True),))
    t0 = datetime(2026, 11, 12, 9, 0)
    hist = [Message("a0", t0, "Assistant", True, "earlier answer")] if start_ai else []
    msgs = [Message(f"m{i}", t0 + timedelta(minutes=30 + i), who, False, text) for i, (who, text) in enumerate(lines)]
    return decide(msgs[-1], room, hist + msgs[:-1])


def test_people_talking_aimed_at_a_person_is_nobody():
    # addresses another person: the name opens the message before a comma, or closes it after one
    # (an @Tom is rule 2, unless it is glued to the next word as in the Chinese case below)
    for text in ("Tom, did you push the fix too?", "looks good to me, tom?"):
        d = _talk(("Tom", "the deploy is done"), ("Maya", text))
        assert d.decided_by == "rule 5" and "addresses Tom" in d.reason, text
    # answers a message that addressed its sender
    d = _talk(("Tom", "Maya, can you send me the checklist"), ("Maya", "sure, sending it now"))
    assert d.decided_by == "rule 5" and "answers Tom" in d.reason
    # continues the exchange between the two, in either direction, over several turns
    d = _talk(("Tom", "Maya, can you send me the checklist"), ("Maya", "sure, sending it now"), ("Tom", "thanks!"))
    assert d.decided_by == "rule 5" and "exchange with Maya" in d.reason
    d = _talk(("Tom", "Maya, can you send me the checklist"), ("Maya", "sure, sending it now"), ("Tom", "thanks!"),
              ("Maya", "np"))
    assert d.decided_by == "rule 5" and "exchange with Tom" in d.reason
    # two lines in a row from the same person are still the same conversation
    d = _talk(("Tom", "Maya, can you send me the checklist"), ("Maya", "sure"), ("Maya", "sending it now"))
    assert d.decided_by == "rule 5" and "exchange with Tom" in d.reason
    # a name with no spaces around it (Chinese), and a Latin name glued to Chinese text
    d = _talk(("小李", "方案我发群里了"), ("王芳", "小李，你看一下第二页"), people=("小李", "王芳"))
    assert d.decided_by == "rule 5"
    d = _talk(("Tom", "方案我发群里了"), ("王芳", "@Tom你看一下第二页"), people=("Tom", "王芳"))
    assert d.decided_by == "rule 5"


def test_people_talking_put_to_the_room_goes_to_the_judge():
    # Someone else spoke a minute ago, but this is a question for the room: structure can't settle it.
    d = _talk(("Tom", "i got a 4 person tent"), ("Maya", "can someone find a campground 2 hrs from us"))
    assert d.decided_by == "needs judge" and "rule 5" in d.reason and d.responders == []
    assert d.signals["people_talking"] is True and d.signals["person_directed"] is None
    assert d.signals["judge_context"] == ["people_talking"]
    # in a new team both reasons are named
    d = _talk(("Tom", "hello"), ("Maya", "what's our refund policy"), start_ai=False)
    assert d.decided_by == "needs judge" and "rule 5" in d.reason and "rule 7" in d.reason
    assert d.signals["judge_context"] == ["people_talking", "new_team"]


def test_a_name_that_only_appears_is_not_an_address():
    """A name inside a sentence may be about the person, or an ordinary word: the judge reads it."""
    cases = [
        (("Max",), "what's the max file size we can upload?"),          # a common word
        (("Grace",), "is there a grace period on the invoice?"),
        (("Will",), "Will the deploy finish before 5?"),                 # even capitalised, at the start
        (("Hang",), "hang on, what's our refund policy?"),
        (("So Yeon",), "so, what is the capital of Peru?"),              # a two-letter first name is never used
        (("Max",), "see https://github.com/max/repo, how do I clone it?"),   # inside a link
        (("Maya",), "Maya said the logs are in S3. Can someone summarise what went wrong?"),   # about her
        (("Maya",), "tom did you see what maya wrote"),                  # no comma, no @: not settled by structure
        (("Ира",), "квартира уже готова, кто может посчитать смету?"),   # inside a longer word
        (("Léa",), "Léandre a fini, qui peut résumer ?"),
    ]
    for extra, text in cases:
        d = _talk(("Tom", "ok done"), ("Ana", text), people=("Ana", "Tom") + extra)
        assert d.decided_by == "needs judge", text
    d = _talk(("Tom", "ok done"), ("Ana", "Maya said the logs are in S3. Can someone summarise?"),
              people=("Ana", "Tom", "Maya"))
    assert d.signals["mentioned_names"] == ["Maya"]      # the judge is told the name appears


def test_an_answer_or_exchange_that_asks_something_goes_to_the_judge():
    # being addressed a moment ago does not make a question of one's own a reply to that person
    d = _talk(("Tom", "Ana, nice deck"), ("Ana", "what's the population of Peru?"), people=("Ana", "Tom"))
    assert d.decided_by == "needs judge"
    # merely being talked ABOUT is not being addressed
    d = _talk(("Tom", "Ana's deck looks great"), ("Ana", "thanks all"), people=("Ana", "Tom"))
    assert d.decided_by == "needs judge"
    # a third person in between ends the exchange
    d = _talk(("Tom", "Maya, can you take the review"), ("Maya", "sure"), ("Priya", "lunch anyone"), ("Tom", "ok"))
    assert d.decided_by == "needs judge"


def test_a_message_that_names_an_ai_member_is_never_settled_as_people_talking():
    room_people = ("Maya", "Tom")
    d = _talk(("Tom", "the chart is wrong"), ("Maya", "Tom, ask assistant to redo it"), people=room_people)
    assert d.decided_by == "needs judge"
    # a person who shares an AI member's name is not matched by name at all
    d = _talk(("Tom", "hi"), ("Maya", "Assistant, are you there"), people=("Maya", "Tom", "Assistant"))
    assert d.decided_by == "needs judge"


def test_people_talking_is_bounded_by_the_other_persons_message():
    """A person's own later lines do not keep an old exchange alive."""
    room = Room(("Ana", "Bob", "Carol"), (AIMember("Assistant", "assistant", "", True),))
    t0 = datetime(2026, 11, 12, 9, 0)
    hist = [Message("a0", t0 - timedelta(minutes=10), "Assistant", True, "earlier answer"),
            Message("m1", t0, "Bob", False, "Ana, did you push?"),
            Message("m2", t0 + timedelta(seconds=30), "Ana", False, "yes")]
    for k, secs in enumerate((200, 370, 540)):
        msg = Message(f"n{k}", t0 + timedelta(seconds=secs), "Ana", False, "summarize the PR for the notes")
        d = decide(msg, room, hist)
        assert d.decided_by == "needs judge" and "rule 5" not in d.reason, secs   # Bob's line is over 3 min old
        hist.append(msg)


def test_name_edges_and_question_marks_in_other_scripts():
    cases = [
        (("Ana", "Bob", "Tom"), "nos vemos mañana"),              # not Ana
        (("Ana", "Bob", "Tom"), "@tomás look"),                   # not Tom
    ]
    for people, text in cases:
        d = _talk(("Bob", "ok done"), ("Ana", text), people=people)
        assert d.decided_by == "needs judge" and d.signals["mentioned_names"] == [], text
    # an AI member called "Research Assistant" does not make the word "research" its name
    room = Room(("Ana", "Bob"), (AIMember("Research Assistant", "research-bot", "", True),))
    t0 = datetime(2026, 11, 12, 9, 0)
    hist = [Message("a0", t0, "Research Assistant", True, "x"),
            Message("m1", t0 + timedelta(minutes=30), "Bob", False, "hm")]
    msg = Message("m2", t0 + timedelta(minutes=31), "Ana", False, "Bob, did you finish the research doc")
    d = decide(msg, room, hist)
    assert d.decided_by == "rule 5"
    # an Arabic question mark is a question mark
    d = _talk(("Ana", "Bob, can you review"), ("Bob", "sure"), ("Ana", "ما هي عاصمة بيرو؟"), people=("Ana", "Bob"))
    assert d.decided_by == "needs judge"
