import pytest

from google_play_scraper import ParsingError
from tests.fixtures import (
    app_record, card, featured_section, html_data, notice_section, search_html, search_section,
)


def ids(apps):
    return [app.app_id for app in apps]


def test_requests_the_search_page(play):
    for price, code in [("all", "0"), ("free", "1"), ("paid", "2"), ("unknown", "0")]:
        play.answer(search_html(search_section([])))
        play.search("a term", price=price, lang="pt", country="br")
        request = play.requests[-1]
        assert (request.method, request.path) == ("GET", "/store/search")
        assert request.params == {
            "q": "a term", "c": "apps", "price": code, "hl": "pt", "gl": "br",
        }


def test_the_featured_result_precedes_the_others(play):
    record = app_record()
    page = search_html(featured_section(record), search_section([card("com.example.other")]))
    featured, other = play.answer(page).search("example")
    assert featured.app_id == "com.example.featured"
    assert featured.title == "Example App"
    assert featured.developer == "Example Developer"
    assert (featured.score, featured.price_text, featured.free) == (4.5, "$1.99", False)
    assert featured.summary == "Example summary"
    assert featured.description == "Line one\r\nLine two"
    assert featured.description_html == "Line one<br>Line two"
    assert str(featured.icon) == "https://example.test/icon.png"
    assert (other.app_id, other.free) == ("com.example.other", True)
    assert (other.summary, other.description) == (None, "Example description")


def test_the_featured_result_and_cards_can_share_a_section(play):
    section = featured_section(app_record())
    section[22] = search_section([card("com.example.other")])[22]
    apps = play.answer(search_html(section)).search("example")
    assert ids(apps) == ["com.example.featured", "com.example.other"]


def test_the_id_of_the_featured_result_can_come_from_its_link(play):
    page = search_html(featured_section(app_record(), app_id=None, link_id="com.example.link"))
    assert ids(play.answer(page).search("example")) == ["com.example.link"]


def test_duplicates_and_unreadable_cards_do_not_count(play):
    cards = [
        card("com.example.featured", "Duplicate"),
        card(None),
        card("com.example.one"),
        card("com.example.one", "Duplicate"),
        card("com.example.two"),
        card("com.example.three"),
    ]
    page = search_html(featured_section(app_record()), search_section(cards))
    apps = play.answer(page).search("example", num=3)
    assert ids(apps) == ["com.example.featured", "com.example.one", "com.example.two"]
    assert apps[0].title == "Example App"


def test_sections_keep_their_order_and_other_data_is_ignored(play):
    sections = [
        search_section([card("com.example.first")]),
        featured_section(app_record()),
        search_section([card("com.example.last")]),
    ]
    page = html_data(
        ds4=[[None, sections]], ds7=[[None, [search_section([card("com.example.x")])]]]
    )
    apps = play.answer(page).search("example")
    assert ids(apps) == ["com.example.first", "com.example.featured", "com.example.last"]


def test_an_unreadable_featured_result_does_not_hide_the_cards(play):
    page = search_html(
        featured_section([[None]]), search_section([card("com.example.other")])
    )
    assert ids(play.answer(page).search("example")) == ["com.example.other"]


def test_results_below_a_notice_are_read(play):
    page = search_html(
        notice_section("Showing results for"), search_section([card("com.example.one")])
    )
    assert ids(play.answer(page).search("exmaple")) == ["com.example.one"]


@pytest.mark.parametrize(
    "page", [search_html(notice_section()), search_html(search_section([]))]
)
def test_a_search_without_results_is_empty(play, page):
    assert play.answer(page).search("example") == []


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.search("example", num=num) == []
    assert play.requests == []


MOVED = [None] * 22 + [["moved"]]


@pytest.mark.parametrize(
    "page",
    [
        "<html></html>",
        search_html(),
        search_html([["unknown"]]),
        search_html(search_section([["moved"]])),
        search_html(MOVED),
        search_html(notice_section(), MOVED),
        search_html(notice_section(), featured_section([[None]])),
        # A featured result does not make up for unreadable cards.
        search_html(featured_section(app_record()), search_section([["moved"]])),
    ],
)
def test_an_unknown_format_is_an_error(play, page):
    with pytest.raises(ParsingError):
        play.answer(page).search("example")
