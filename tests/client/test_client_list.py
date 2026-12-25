import pytest

from google_play_scraper import Age, Category, Collection, ParsingError
from tests.fixtures import EMPTY_PAGE, card, chart_rpc, fold, rpc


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
    assert (two.free, two.price_text) == (False, "$1.99")


def test_a_folded_card_reads_the_same(play):
    positional, folded = card("com.example.one"), fold(card("com.example.one"), 4)
    one, other = play.answer(chart_rpc([positional, folded])).list()
    assert one == other


def test_sends_the_chart_and_the_locale(play):
    play.answer(chart_rpc([]))
    play.list(
        Collection.TOP_PAID, Category.TOOLS, Age.SIX_EIGHT, num=7, lang="pt", country="br"
    )
    (request,) = play.requests
    assert (request.method, request.path) == ("POST", "/_/PlayStoreUi/data/batchexecute")
    assert request.params["rpcids"] == "vyAe2"
    assert (request.params["hl"], request.params["gl"]) == ("pt", "br")
    assert request.params["age"] == "AGE_RANGE2"
    body = request.body.decode()
    assert "topselling_paid" in body and "TOOLS" in body and "%2C7%5D" in body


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
