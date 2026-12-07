"""Mention parsing fixes from the 2026-11-26 review: code fences, links, Chinese-glued and
full-width @, inch marks, more @all words, and mentions a host has already parsed."""

from datetime import datetime

from participation_router.router import AIMember, Message, Room, decide, parse_mentions

T = datetime(2026, 11, 26, 9, 0)
ROOM = Room(("Maya", "Here"), (AIMember("Assistant", "assistant", "", True),
                               AIMember("Coder", "coder", "", False)))


def test_fenced_block_with_inline_backticks_is_code():
    assert parse_mentions("```\nrun `@assistant` to test\n```") == []
    assert parse_mentions("~~~\n@assistant\n~~~\n@coder please") == ["coder"]
    assert parse_mentions("```py\n@assistant never closed") == []
    assert parse_mentions("``a `@assistant` b`` @coder") == ["coder"]
    # one-line ```code``` is inline code, not an unclosed fence that swallows the next lines
    assert parse_mentions("```hi @assistant```\n@coder do it") == ["coder"]
    assert parse_mentions("```\n@assistant\n~~~\n@coder") == []


def test_at_inside_a_link_is_not_a_mention():
    assert parse_mentions("看下这个链接 https://example.com/search?q=@assistant") == []
    assert parse_mentions("see www.example.com/?u=@assistant and @coder") == ["coder"]


def test_at_after_chinese_counts_after_latin_or_digit_does_not():
    assert parse_mentions("请@assistant 帮我看一下") == ["assistant"]
    assert parse_mentions("麻烦＠assistant，看下") == ["assistant"]
    assert parse_mentions("＠assistant 你好") == ["assistant"]
    assert parse_mentions("abc@assistant") == []
    assert parse_mentions("2@assistant") == []
    assert parse_mentions("联系maya@example.com") == []


def test_inch_marks_are_not_quotes():
    assert parse_mentions('replace the 5" pipe and @coder check the 3" valve') == ["coder"]
    assert parse_mentions('look at "@Assistant" for the syntax') == []


def test_more_at_all_words_go_to_judge_unless_a_member_has_that_name():
    d = decide(Message("m1", T, "Maya", False, "@channel standup moved to 10"), ROOM, [])
    assert d.decided_by == "needs judge" and d.signals["at_all"]
    d = decide(Message("m1", T, "Maya", False, "@全体成员 明天放假"), ROOM, [])
    assert d.signals["at_all"]
    # a person really named "Here" is a person mention, not @here
    d = decide(Message("m1", T, "Maya", False, "@here can you look"), ROOM, [])
    assert not d.signals["at_all"] and d.decided_by == "rule 2"
