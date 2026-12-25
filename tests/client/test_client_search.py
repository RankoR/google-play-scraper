import httpx
import pytest

from google_play_scraper import HttpStatusError, NetworkError, ParsingError, QuotaExceeded
from tests.fixtures import (
    app_record, apps_rpc, card, empty_rpc, featured_section, html_data, image, next_page_rpc,
    no_results_html, notices, put, rejected_rpc, rpc, search_html, search_rpc, search_section,
)

REFUSED = rejected_rpc("lGYRle", 3)


def ids(apps):
    return [app.app_id for app in apps]


def section_of(*app_ids, token=None):
    return search_section([card(app_id) for app_id in app_ids], token)


@pytest.mark.parametrize("price, code", [("all", 0), ("free", 1), ("paid", 2)])
def test_sends_the_term_the_price_and_the_locale(play, price, code):
    play.answer(empty_rpc("lGYRle"))
    play.search("a term", price=price, lang="pt", country="br")
    (request,) = play.requests
    assert request.params == {"rpcids": "lGYRle", "hl": "pt", "gl": "br"}
    (call,) = request.calls
    assert call.rpc_id == "lGYRle"
    page = [[8, [50, 50]], None, None, [12]]
    query = [[], page, ["a term"], 4, [None, 1], None, None, [2, code], [1]]
    assert call.arguments == [query, [1]]


def test_follows_the_pages_up_to_the_limit(play):
    play.answer(
        search_rpc(section_of("com.example.one", token="PAGE_2")),
        next_page_rpc(section_of("com.example.two", token="PAGE_3")),
        next_page_rpc(section_of("com.example.three", "com.example.four", token="PAGE_4")),
    )
    apps = play.search("example", num=3, lang="pt", country="br")
    assert ids(apps) == ["com.example.one", "com.example.two", "com.example.three"]
    second, third = play.requests[1:]
    assert second.params == {"rpcids": "qnKhOb", "hl": "pt", "gl": "br"}
    page = [[8, [50, 50]], None, None, [12]]
    assert second.calls[0].arguments == [[None, page, None, "PAGE_2"], [1]]
    assert third.calls[0].arguments == [[None, page, None, "PAGE_3"], [1]]


def test_a_full_first_page_needs_no_second_request(play):
    play.answer(search_rpc(section_of("com.example.one", token="PAGE_2")))
    assert ids(play.search("example", num=1)) == ["com.example.one"]


def test_ends_without_a_token(play):
    play.answer(
        search_rpc(section_of("com.example.one", token="PAGE_2")),
        next_page_rpc(section_of("com.example.two", token="")),
    )
    assert len(play.search("example", num=9)) == 2


@pytest.mark.parametrize(
    "last", [section_of("com.example.one", token="PAGE_3"), section_of(token="PAGE_3")]
)
def test_ends_when_a_page_adds_nothing(play, last):
    play.answer(search_rpc(section_of("com.example.one", token="PAGE_2")), next_page_rpc(last))
    assert ids(play.search("example", num=9)) == ["com.example.one"]


def test_ends_when_a_token_repeats(play):
    play.answer(
        search_rpc(section_of("com.example.one", token="SAME")),
        next_page_rpc(section_of("com.example.two", token="SAME")),
    )
    assert len(play.search("example", num=9)) == 2


@pytest.mark.parametrize(
    "answer, error",
    [
        (500, HttpStatusError),
        (429, QuotaExceeded),
        (next_page_rpc(search_section([["moved"]])), ParsingError),
        (next_page_rpc(put(section_of(token="PAGE_3"), [22, 0], None)), ParsingError),
        (rpc("qnKhOb", []), ParsingError),
    ],
)
def test_a_failed_next_page_is_an_error(play, answer, error):
    play.answer(search_rpc(section_of("com.example.one", token="PAGE_2")), answer)
    with pytest.raises(error):
        play.search("example")


@pytest.mark.parametrize(
    "refused",
    [REFUSED, "not an answer", search_rpc(search_section([["moved"]], "PAGE_2")), 404, 500],
)
def test_a_refused_call_falls_back_to_the_search_page(play, refused):
    cards = section_of("com.example.card", token="PAGE_2")
    page = search_html(featured_section(app_record()), cards)
    next_page = next_page_rpc(section_of("com.example.featured", "com.example.next"))
    play.answer(refused, page, next_page)
    apps = play.search("a term", price="paid", lang="pt", country="br")
    assert ids(apps) == ["com.example.featured", "com.example.card", "com.example.next"]
    request = play.requests[1]
    assert (request.method, request.path) == ("GET", "/store/search")
    assert request.params == {"q": "a term", "c": "apps", "price": "2", "hl": "pt", "gl": "br"}


@pytest.mark.parametrize(
    "answer, error",
    [(429, QuotaExceeded), (503, QuotaExceeded), (httpx.ConnectError("no route"), NetworkError)],
)
def test_a_rate_limit_or_a_lost_connection_does_not_cause_another_request(play, answer, error):
    play.answer(answer)
    with pytest.raises(error):
        play.search("example")
    assert len(play.requests) == 1


def test_a_failed_search_page_is_an_error(play):
    play.answer(REFUSED, 500)
    with pytest.raises(HttpStatusError):
        play.search("example")


def test_the_featured_result_precedes_the_others(play):
    record = app_record()
    page = search_rpc(featured_section(record), search_section([card("com.example.other")]))
    featured, other = play.answer(page).search("example")
    assert featured.app_id == "com.example.featured"
    assert featured.title == "Example App"
    assert featured.developer == "Example Developer"
    assert featured.developer_id == "1000000000000000001"
    assert (featured.score, featured.price_text, featured.free) == (4.5, "$1.99", False)
    assert featured.summary == "Example summary"
    assert featured.description == "Line one\r\nLine two"
    assert featured.description_html == "Line one<br>Line two"
    assert str(featured.icon) == "https://example.test/icon.png"
    assert (other.app_id, other.free) == ("com.example.other", True)
    assert (other.summary, other.description) == (None, "Example description")


def test_the_featured_result_equals_the_overview_of_the_details(play):
    record = app_record()
    play.answer(search_rpc(featured_section(record, "com.example.app")), apps_rpc(record))
    (featured,) = play.search("example")
    assert featured.model_dump().items() <= play.app("com.example.app").model_dump().items()


@pytest.mark.parametrize(
    "sent, kept",
    [
        (["shot", "header"], ["shot"]),
        (["header", "shot", "header"], ["header", "shot"]),
        (["header", "shot"], ["header", "shot"]),
        ([], []),
    ],
)
def test_the_header_image_that_google_appends_is_no_screenshot(play, sent, kept):
    entries = [card("com.example.one"), card("com.example.two")]
    for entry in entries:
        entry[2] = [image(f"https://example.test/{name}.png") for name in sent]
    first, second = ([entry] for entry in entries)
    play.answer(search_rpc(search_section(first, "NEXT")), next_page_rpc(search_section(second)))
    for app in play.search("example"):
        assert [shot.path for shot in app.screenshots] == [f"/{name}.png" for name in kept]


def test_the_featured_result_and_cards_can_share_a_section(play):
    section = featured_section(app_record())
    section[22] = search_section([card("com.example.other")])[22]
    apps = play.answer(search_rpc(section)).search("example")
    assert ids(apps) == ["com.example.featured", "com.example.other"]


def test_the_id_of_the_featured_result_can_come_from_its_link(play):
    page = search_rpc(featured_section(app_record(), app_id=None, link_id="com.example.link"))
    assert ids(play.answer(page).search("example")) == ["com.example.link"]


def test_a_featured_result_without_an_id_is_skipped(play):
    section = featured_section(app_record(), app_id=None)
    put(section, [23, 17, 0, 0, 4, 2], "/store/apps/details?hl=en")
    page = search_rpc(section, section_of("com.example.other"))
    assert ids(play.answer(page).search("example")) == ["com.example.other"]


def test_duplicates_and_unreadable_cards_do_not_count(play):
    cards = [
        card("com.example.featured", "Duplicate"),
        card(None),
        card("com.example.one"),
        card("com.example.one", "Duplicate"),
        card("com.example.two"),
        card("com.example.three"),
    ]
    page = search_rpc(featured_section(app_record()), search_section(cards))
    apps = play.answer(page).search("example", num=3)
    assert ids(apps) == ["com.example.featured", "com.example.one", "com.example.two"]
    assert apps[0].title == "Example App"


def test_sections_keep_their_order(play):
    page = search_rpc(
        section_of("com.example.first"),
        featured_section(app_record()),
        section_of("com.example.last"),
    )
    apps = play.answer(page).search("example")
    assert ids(apps) == ["com.example.first", "com.example.featured", "com.example.last"]


def test_other_data_of_the_search_page_is_ignored(play):
    sections = [section_of("com.example.one")]
    page = html_data(ds4=[[None, sections]], ds7=[[None, [section_of("com.example.other")]]])
    assert ids(play.answer(REFUSED, page).search("example")) == ["com.example.one"]


def test_an_unreadable_featured_result_does_not_hide_the_cards(play):
    page = search_rpc(
        featured_section([[None]]), search_section([card("com.example.other")])
    )
    assert ids(play.answer(page).search("example")) == ["com.example.other"]


def test_results_below_a_notice_are_read(play):
    page = search_rpc(notices("Showing results for"), search_section([card("com.example.one")]))
    assert ids(play.answer(page).search("exmaple")) == ["com.example.one"]


def test_a_search_page_with_only_a_notice_is_empty(play):
    page = no_results_html(notices("No results for example", "Here are some apps"))
    assert play.answer(REFUSED, page).search("example") == []


def test_an_empty_list_of_results_is_empty(play):
    assert play.answer(search_rpc(section_of())).search("example") == []


def test_an_unknown_section_next_to_readable_ones_does_no_harm(play, caplog):
    page = search_rpc(["unknown"], section_of("com.example.one"))
    assert ids(play.answer(page).search("example")) == ["com.example.one"]
    assert len(caplog.records) == 1


@pytest.mark.parametrize("term", ["", "  "])
def test_an_empty_term_is_rejected_without_a_request(play, term):
    with pytest.raises(ValueError, match="term"):
        play.search(term)


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.search("example", num=num) == []
    assert play.requests == []


MOVED = [None] * 22 + [["moved"]]
NOTICE = notices("Showing results for")


@pytest.mark.parametrize(
    "sections",
    [
        [],
        [["unknown"]],
        [put(section_of(), [22, 0], None)],
        [section_of(), ["unknown"]],
        [section_of(), featured_section([[None]])],
        [search_section([["moved"]])],
        [MOVED],
        [NOTICE, MOVED],
        [NOTICE, [None] * 30 + section_of("com.example.one")],
        [NOTICE, featured_section([[None]])],
        [put([], [25], section_of("com.example.one")[22])],
        # A featured result does not make up for unreadable cards.
        [featured_section(app_record()), search_section([["moved"]])],
    ],
)
def test_an_unknown_format_is_an_error(play, sections):
    play.answer(REFUSED, no_results_html(*sections))
    with pytest.raises(ParsingError):
        play.search("example")


def test_a_notice_does_not_prove_that_a_page_is_empty(play):
    page = [None, [NOTICE], None, [], 0, ["TRACKING"], [section_of("com.example.one")]]
    with pytest.raises(ParsingError):
        play.answer(REFUSED, html_data(ds4=[page])).search("example")


def test_a_page_without_data_is_an_error(play):
    with pytest.raises(ParsingError):
        play.answer(REFUSED, "<html></html>").search("example")
