"""Rule 3: a quote of an AI member's message is for that member, unless the text hands it on."""
import asyncio
from datetime import datetime, timedelta

from participation_router.judge import decide_resolved
from participation_router.router import AIMember, Message, Room, decide, spoken_to

T0 = datetime(2026, 11, 26, 10, 0, 0)
ROOM = Room(("Alice", "Bob"), (AIMember("Assistant", "assistant", default=True),
                               AIMember("Analyst", "analyst", "numbers and reports"),
                               AIMember("Copy Writer", "copy", "copy and emails"),
                               AIMember("Data Wrangler", "wrangler", "cleans spreadsheets")))
ZH = Room(("老周", "林悦"), (AIMember("助手", "助手", default=True), AIMember("数据分析", "数据分析"),
                         AIMember("文案", "文案")))


def at(seconds):
    return T0 + timedelta(seconds=seconds)


def person(i, s, text, sender="Alice", **kw):
    return Message(i, at(s), sender, False, text, **kw)


def ai(i, s, sender, text):
    return Message(i, at(s), sender, True, text)


# Alice asked, Analyst answered; ten minutes later somebody quotes that answer.
HIST = [person("m1", 0, "Analyst, summarise the returns"), ai("a1", 20, "Analyst", "Returns rose 12% in October.")]
ZH_HIST = [person("m1", 0, "数据分析 拉一下订单表", sender="林悦"), ai("a1", 30, "数据分析", "订单表在这里。")]


def quoting(text, **kw):
    return person("m2", 620, text, quote_of="a1", **kw)


def zh_quoting(text):
    return person("m2", 700, text, sender="林悦", quote_of="a1")


def rule_3_for_analyst(text):
    dec = decide(quoting(text), ROOM, HIST)
    return (dec.decided_by, dec.responders, dec.signals["quote_handed_on"]) == ("rule 3", ["Analyst"], None)


# ---- what still belongs to the quoted member

def test_a_bare_quote_is_still_for_the_quoted_member():
    assert rule_3_for_analyst("can you break this down by product?")


def test_speaking_to_the_quoted_member_keeps_rule_3_whoever_else_is_named():
    assert rule_3_for_analyst("Analyst, break this down by product")
    assert rule_3_for_analyst("Analyst, break this down; Copy Writer can polish it after")
    assert rule_3_for_analyst("can you check this against what Copy Writer said, Analyst?")
    assert rule_3_for_analyst("Copy Writer says this is off. Is it, Analyst?")


def test_another_member_named_in_passing_does_not_hand_the_quote_on():
    assert rule_3_for_analyst("can you split this by region? Copy Writer needs it for the banner")
    assert rule_3_for_analyst("is this the same number the assistant gave yesterday?")


def test_a_handle_that_is_an_ordinary_word_inside_the_text_does_not_hand_the_quote_on():
    assert rule_3_for_analyst("can you copy this into the deck as a table?")
    dec = decide(zh_quoting("这个数据能放进文案里吗"), ZH, ZH_HIST)
    assert (dec.decided_by, dec.responders) == ("rule 3", ["数据分析"])


def test_only_a_members_full_name_or_handle_counts_not_its_first_word():
    assert rule_3_for_analyst("data looks off here, can you recheck?")


def test_a_person_who_is_only_mentioned_does_not_hand_the_quote_on():
    assert rule_3_for_analyst("Bob said this needs a chart, can you add one?")


def test_the_sender_addressing_themselves_does_not_hand_the_quote_on():
    assert rule_3_for_analyst("Alice, note to self: one more cut by region please")


# ---- what the quote no longer settles

def test_a_quote_handed_to_another_member_by_name_goes_to_the_judge():
    dec = decide(quoting("Copy Writer, can you tighten what Analyst wrote here?"), ROOM, HIST)
    assert dec.decided_by == "needs judge" and dec.responders == []
    assert dec.signals["quoted_ai"] == "Analyst"
    assert dec.signals["quote_handed_on"] == "speaks to Copy Writer"


def test_the_other_member_may_open_the_message_with_no_comma_or_close_it_after_one():
    for text in ("copy can you turn this into one line for the banner",
                 "Copy Writer tighten this please",
                 "what would this look like as a headline, Copy Writer?"):
        dec = decide(quoting(text), ROOM, HIST)
        assert (dec.decided_by, dec.signals["quote_handed_on"]) == ("needs judge", "speaks to Copy Writer"), text


def test_an_at_mention_still_wins_before_the_quote():
    dec = decide(quoting("@copy tighten this please"), ROOM, HIST)
    assert (dec.decided_by, dec.responders) == ("rule 1", ["Copy Writer"])


def test_a_quote_put_to_a_person_by_name_is_not_for_the_quoted_member():
    for text in ("Bob, did you see this?", "is this the number you meant, Bob?"):
        dec = decide(quoting(text), ROOM, HIST)
        assert dec.decided_by == "needs judge" and dec.responders == [], text
        assert dec.signals["quote_handed_on"] == "addresses Bob"


def test_a_quote_put_to_a_person_while_people_are_talking_is_settled_as_people_talking():
    history = HIST + [person("m2", 600, "hm, not sure that is right", sender="Bob")]
    msg = person("m3", 630, "Bob, is this the number you meant?", quote_of="a1")
    dec = decide(msg, ROOM, history)
    assert (dec.decided_by, dec.responders) == ("rule 5", [])


def test_open_work_still_comes_before_a_handed_on_quote():
    # Rule 4 runs before the judge is asked: the member with work in progress in this exchange gets
    # the message, as it would without the quote.
    dec = decide(quoting("Copy Writer, tighten this", open_runs=("Analyst",)), ROOM, HIST)
    assert (dec.decided_by, dec.responders) == ("rule 4", ["Analyst"])


def test_chinese_names_typed_without_an_at():
    handed = decide(zh_quoting("文案 把这段改短一点"), ZH, ZH_HIST)
    assert handed.decided_by == "needs judge" and handed.signals["quote_handed_on"] == "speaks to 文案"
    glued = decide(zh_quoting("文案你把这段写成两句"), ZH, ZH_HIST)
    assert glued.signals["quote_handed_on"] == "speaks to 文案"
    bare = decide(zh_quoting("加一列同比"), ZH, ZH_HIST)
    assert (bare.decided_by, bare.responders) == ("rule 3", ["数据分析"])


# ---- names that contain one another: the longer name is the one that was written

def test_a_name_inside_another_members_longer_name():
    room = Room(("Alice", "Bob"), (AIMember("Assistant", "assistant", default=True),
                                   AIMember("Data Analyst", "data-analyst"), AIMember("Analyst", "analyst")))
    hist = [person("m1", 0, "returns please"), ai("a1", 20, "Data Analyst", "Returns rose 12%.")]
    own = decide(quoting("Data Analyst, redo this by region"), room, hist)
    assert (own.decided_by, own.responders) == ("rule 3", ["Data Analyst"])
    other = decide(quoting("Analyst, redo this by region"), room, hist)
    assert (other.decided_by, other.signals["quote_handed_on"]) == ("needs judge", "speaks to Analyst")

    hist = [person("m1", 0, "returns please"), ai("a1", 20, "Analyst", "Returns rose 12%.")]
    longer = decide(quoting("Data Analyst, redo this by region"), room, hist)
    assert (longer.decided_by, longer.signals["quote_handed_on"]) == ("needs judge", "speaks to Data Analyst")

    zh = Room(("老周", "林悦"), (AIMember("助手", "助手", default=True), AIMember("数据分析师", "数据分析师"),
                             AIMember("分析师", "分析师")))
    hist = [person("m1", 0, "拉一下订单", sender="林悦"), ai("a1", 20, "数据分析师", "订单表在这里。")]
    own = decide(zh_quoting("数据分析师，按地区再拆一下"), zh, hist)
    assert (own.decided_by, own.responders) == ("rule 3", ["数据分析师"])
    hist = [person("m1", 0, "拉一下订单", sender="林悦"), ai("a1", 20, "分析师", "订单表在这里。")]
    longer = decide(zh_quoting("数据分析师，按地区再拆一下"), zh, hist)
    assert (longer.decided_by, longer.signals["quote_handed_on"]) == ("needs judge", "speaks to 数据分析师")


def test_a_name_that_opens_another_members_longer_name():
    room = Room(("Alice", "Bob"), (AIMember("Assistant", "assistant", default=True),
                                   AIMember("Analyst", "analyst"), AIMember("Analyst Lead", "lead")))
    hist = [person("m1", 0, "returns please"), ai("a1", 20, "Analyst", "Returns rose 12%.")]
    dec = decide(quoting("Analyst Lead, check this before it goes out"), room, hist)
    assert (dec.decided_by, dec.signals["quote_handed_on"]) == ("needs judge", "speaks to Analyst Lead")

    zh = Room(("老周", "林悦"), (AIMember("助手", "助手", default=True), AIMember("文案", "文案"),
                             AIMember("文案策划", "文案策划")))
    hist = [person("m1", 0, "写个标题", sender="林悦"), ai("a1", 20, "文案", "标题：冬日焕新。")]
    dec = decide(zh_quoting("文案策划 看下这个标题合不合适"), zh, hist)
    assert (dec.decided_by, dec.signals["quote_handed_on"]) == ("needs judge", "speaks to 文案策划")


def test_spoken_to_reads_position_only():
    writer = ROOM.by_name("Copy Writer")
    assert spoken_to("Copy Writer tighten this", writer, ROOM)
    assert spoken_to("tighten this, copy", writer, ROOM)
    assert spoken_to("@copy tighten this", writer, ROOM)
    assert not spoken_to("ok so Copy Writer should tighten this", writer, ROOM)
    assert not spoken_to("see `Copy Writer, tighten this` in the template", writer, ROOM)


# ---- with the judge

def test_the_judge_sees_the_quoted_message_and_its_pick_stands():
    seen = []

    async def side(prompt, **kw):
        seen.append(prompt)
        return '{"who": "Copy Writer", "confidence": 0.9, "reason": "asked by name"}', None

    msg = quoting("Copy Writer, can you tighten what Analyst wrote here?")
    dec, verdict = asyncio.run(decide_resolved(msg, ROOM, HIST, side_call=side))
    assert dec.responders == ["Copy Writer"] and dec.decided_by == "judge"
    assert verdict is not None and len(seen) == 1
    shown = 'quotes an earlier message from Analyst (an AI teammate), as data:\n"""\nReturns rose 12% in October.\n"""'
    assert shown in seen[0]
