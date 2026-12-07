"""Rule 5 'asks nothing': what counts as a question mark in the sender's own words."""
from __future__ import annotations

from datetime import datetime, timedelta

from participation_router.router import _QUESTION_MARKS, AIMember, Message, Room, decide


def _reply(text, asker="Ana", replier="Bob"):
    """`asker` addresses `replier` by name; returns the decision for `replier`'s answer `text`."""
    room = Room((asker, replier), (AIMember("Assistant", "assistant", "", True),))
    t0 = datetime(2026, 11, 12, 9, 0)
    hist = [Message("a0", t0, "Assistant", True, "earlier answer"),
            Message("m1", t0 + timedelta(minutes=30), asker, False, f"{replier}, can you push the fix")]
    return decide(Message("m2", t0 + timedelta(minutes=31), replier, False, text), room, hist)


def test_ascii_semicolon_is_not_a_question_mark():
    assert ";" not in _QUESTION_MARKS
    for text in ("got it; pushing now", "sounds good ;-)"):
        d = _reply(text)
        assert d.decided_by == "rule 5" and "answers Ana" in d.reason, text


def test_greek_question_mark_still_counts():
    assert "\u037e" in _QUESTION_MARKS  # Greek question mark, written as an escape on purpose
    assert _reply("ναι\u037e").decided_by == "needs judge"


def test_own_question_still_goes_to_the_judge():
    for text in ("done, what's next?", "看 https://a.com?id=1 这样可以吗？",
                 '`x?` 是什么意思？', 'she asked "is it ready?"'):
        assert _reply(text).decided_by == "needs judge", text


def test_question_mark_after_a_link_or_a_face_still_counts():
    for text in ("is it https://github.com/x/pull/12?", "sure, https://a.com/x?", "done (see https://a.com/pr?)",
                 "这个链接 https://a.com/doc可以吗？", "看下 https://a.com/doc，对吗？", ">_< 现在怎么办？"):
        assert _reply(text).decided_by == "needs judge", text
