import pytest

from google_play_scraper import Age, Category, Collection, ParsingError
from tests.fixtures import EMPTY_PAGE, card, chart_rpc, fold, image, rpc


def test_reads_the_cards(play):
    first = card("com.example.one", "One", "Listed &amp; great<br><b>App</b>")
    second = card("com.example.two", "Two")
    second[8][1][0] = [1_990_000, "USD", "$1.99"]
    one, two = play.answer(chart_rpc([first, second])).list()
    assert (one.app_id, one.title) == ("com.example.one", "One")
    assert str(one.icon) == "https://example.test/icon.png"
    assert (one.developer, one.developer_id) == ("Example Developer", None)
    assert (one.score, one.score_text) == (4.2, "4.2")
    assert (one.free, one.price_text) == (True, "")
    assert one.description == "Listed & great\r\nApp"
    assert one.description_html == "Listed &amp; great<br><b>App</b>"
    assert one.summary is None
    assert (one.genre, one.installs, one.content_rating) == ("Tools", "1,000+", "Everyone")
    assert str(one.header_image) == "https://example.test/header.png"
    assert [str(shot) for shot in one.screenshots] == [
        "https://example.test/shot-1.png", "https://example.test/shot-2.png",
    ]
    assert str(one.video) == "https://example.test/video"
    assert (two.free, two.price_text) == (False, "$1.99")


def test_a_card_with_only_an_id_and_a_title_is_readable(play):
    bare = [["com.example.bare", 7], None, [], "Bare", [], "", {"13": []}]
    (app,) = play.answer(chart_rpc([bare])).list()
    values = app.model_dump(exclude={"app_id", "title", "screenshots"}).values()
    assert set(values) == {None}
    assert app.screenshots == []


def test_a_chart_keeps_the_header_image_among_the_screenshots(play):
    entry = card("com.example.one")
    entry[2] = [image("https://example.test/header.png")]
    (app,) = play.answer(chart_rpc([entry])).list()
    assert app.screenshots == [app.header_image]


def test_a_folded_card_reads_the_same(play):
    positional, folded = card("com.example.one"), fold(card("com.example.one"), 4)
    one, other = play.answer(chart_rpc([positional, folded])).list()
    assert one == other


def test_sends_the_chart_and_the_locale(play):
    play.answer(chart_rpc([]))
    play.list(Collection.TOP_PAID, Category.TOOLS, num=7, lang="pt", country="br")
    (request,) = play.requests
    assert (request.method, request.path) == ("POST", "/_/PlayStoreUi/data/batchexecute")
    assert request.params == {"rpcids": "vyAe2", "hl": "pt", "gl": "br"}
    (call,) = request.calls
    assert (call.rpc_id, call.tag) == ("vyAe2", "generic")
    assert call.arguments == [
        [None, [[8, [20, 7]], None, None, [113]], [2, "topselling_paid", "TOOLS"]]
    ]


def test_the_new_charts_and_categories_have_the_values_of_google():
    charts = [Collection.TOP_NEW_FREE, Collection.TOP_NEW_PAID, Collection.TRENDING]
    assert charts == ["topselling_new_free", "topselling_new_paid", "movers_shakers"]
    assert Category.ANDROID_AUTO == "ANDROID_AUTO_PROJECTED"
    assert [category for category in Category if category.startswith("FAMILY_")] == [
        "FAMILY_ACTION", "FAMILY_BRAINGAMES", "FAMILY_CREATE", "FAMILY_EDUCATION",
        "FAMILY_MUSICVIDEO", "FAMILY_PRETEND",
    ]


def test_sends_plain_values_for_the_chart(play):
    play.answer(chart_rpc([])).list("topselling_new_chart", "NEW_CATEGORY")
    assert play.requests[0].calls[0].arguments[0][2] == [2, "topselling_new_chart", "NEW_CATEGORY"]


@pytest.mark.parametrize(
    "age, code",
    [(Age.FIVE_UNDER, 2), (Age.SIX_EIGHT, 3), (Age.NINE_UP, 4), ("AGE_RANGE2", 3)],
)
def test_sends_the_age_range_inside_the_call(play, age, code):
    play.answer(chart_rpc([])).list(category=Category.FAMILY, age=age)
    (request,) = play.requests
    assert "age" not in request.params
    assert request.calls[0].arguments[0][2] == [2, "topselling_free", "FAMILY", code]


def test_an_unknown_age_range_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="AGE_RANGE9"):
        play.list(age="AGE_RANGE9")


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.list(num=num) == []


def test_skips_a_card_without_an_id_or_a_title(play, caplog):
    cards = [card(None), card("com.example.untitled", None), card("com.example.one"), "x"]
    assert [app.app_id for app in play.answer(chart_rpc(cards)).list()] == ["com.example.one"]
    assert len(caplog.records) == 3


@pytest.mark.parametrize("answer", [[EMPTY_PAGE]])
def test_an_empty_chart_has_no_applications(play, answer):
    assert play.answer(rpc("vyAe2", answer)).list() == []


@pytest.mark.parametrize(
    "body",
    [
        "not an answer",
        rpc("vyAe2", []),
        rpc("vyAe2", [[]]),
        rpc("vyAe2", [[None, [[["unknown"]]]]]),
        chart_rpc([["moved"], ["moved"]]),
    ],
)
def test_an_unknown_format_is_an_error(play, body):
    with pytest.raises(ParsingError):
        play.answer(body).list()
