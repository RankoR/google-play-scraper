from datetime import datetime, timezone

import httpx
import pytest

from google_play_scraper import (
    AppNotFound, Availability, DeveloperLegalInfo, HttpStatusError, NetworkError, ParsingError,
    QuotaExceeded,
)
from google_play_scraper.internal import details
from tests.fixtures import app_html, app_record, apps_rpc, fold, html_data, put, rpc, sale_offer

NO_ROUTE = httpx.ConnectError("no route")


def app_with(play, *changes):
    record = app_record()
    for path, value in changes:
        put(record, path, value)
    return play.answer(apps_rpc(record)).app("com.example.app")


def test_reads_every_field(play):
    app = app_with(play, ([10, 1], [1_577_910_896, 980_000_000]))
    assert app.app_id == "com.example.app"
    assert app.title == "Example App"
    assert app.summary == "Example summary"
    assert app.description == "Line one\r\nLine two"
    assert app.description_html == "Line one<br>Line two"
    assert str(app.icon) == "https://example.test/icon.png"
    assert str(app.header_image) == "https://example.test/header.png"
    assert [str(shot) for shot in app.screenshots] == ["https://example.test/shot.png"]
    assert str(app.video) == "https://example.test/video.mp4"
    assert (app.score, app.score_text) == (4.5, "4.5")
    assert (app.ratings, app.reviews) == (1234, 321)
    assert app.histogram == {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5}
    assert (app.installs, app.min_installs, app.max_installs) == ("1,000+", 1000, 5000)
    assert (app.price, app.currency, app.price_text, app.free) == (1.99, "USD", "$1.99", False)
    assert (app.available, app.availability) == (True, Availability.AVAILABLE)
    assert (app.offers_iap, app.in_app_price_range) == (True, "$0.99 - $9.99 per item")
    assert (app.contains_ads, app.in_play_pass, app.sale) == (True, True, None)
    assert (app.android_version, app.min_sdk, app.target_sdk) == ("7.0", 24, 36)
    assert (app.countries, app.wear_os) == (["de", "us"], "app")
    assert app.developer == "Example Developer"
    assert app.developer_id == "1000000000000000001"
    assert str(app.developer_url) == (
        "https://play.google.com/store/apps/developer?id=Example+Developer"
    )
    assert app.developer_email == "developer@example.test"
    assert str(app.developer_website) == "https://example.test/"
    assert app.developer_address == "Example address"
    assert str(app.privacy_policy) == "https://example.test/privacy"
    assert (app.genre, app.genre_id) == ("Tools", "TOOLS")
    assert app.content_rating == "Everyone"
    assert app.content_descriptors == "Violence, Blood"
    assert app.interactive_elements == "Users Interact"
    assert (app.chart_rank.rank, app.chart_rank.chart) == (12, "top free tools")
    assert app.is_government is True
    assert app.released == "January 1, 2020"
    assert app.released_at == datetime(2020, 1, 1, 20, 34, 56, tzinfo=timezone.utc)
    assert app.updated == datetime(2020, 9, 13, 12, 26, 40, tzinfo=timezone.utc)
    assert app.version == "1.0.0"
    assert app.recent_changes == "Example changes"
    assert app.from_web_page is False


@pytest.mark.parametrize("keep", [0, 1, 60, 141])
def test_a_folded_record_reads_the_same(play, keep):
    record = app_record()
    folded = fold(record, keep)
    folded[-1]["146"] = fold(record[145], 0)
    play.answer(apps_rpc(record), apps_rpc(folded))
    assert play.app("com.example.app") == play.app("com.example.app")


def test_sends_one_details_call_with_the_locale(play):
    play.answer(apps_rpc(app_record())).app("com.example.app", lang="pt", country="br")
    (request,) = play.requests
    assert (request.method, request.path) == ("POST", "/_/PlayStoreUi/data/batchexecute")
    assert request.params == {"rpcids": "Ws7gDc", "hl": "pt", "gl": "br"}
    (call,) = request.calls
    assert (call.rpc_id, call.tag) == ("Ws7gDc", "0")
    assert call.arguments[5] == [["com.example.app", 7]]
    options = call.arguments[3][0]
    assert {index: option for index, option in enumerate(options) if option is not None} == {
        7: [None, 2], 22: [1],
    }


def test_requests_exactly_the_fields_that_are_read(play):
    """A missing number loses its field without an error."""
    record = app_record()
    put(record, [12], [[[None, "Translated"]], "German", "English"])
    complete = play.answer(apps_rpc(record)).app("com.example.app")
    (requested,) = play.requests[0].calls[0].arguments[2]
    read = []
    for index in range(len(record)):
        changed = [None if position == index else field for position, field in enumerate(record)]
        page = [app_html(changed)] if index == 0 else []
        play.answer(apps_rpc(changed), *page)
        try:
            app = play.app("com.example.app")
        except ParsingError:
            app = None
        if app != complete:
            read.append(index + 1)
    assert requested == read


def test_a_record_with_only_a_title_is_readable(play):
    app = play.answer(apps_rpc([["Example App"]])).app("com.example.app")
    assert app.title == "Example App"
    assert app.installs is app.description is app.free is app.updated is None
    assert app.min_installs is app.max_installs is app.released is app.released_at is None
    assert app.score is app.ratings is app.reviews is app.histogram is app.price is None
    assert (app.screenshots, app.offers_iap) == ([], False)


def test_unusable_values_do_not_make_the_rest_unreadable(play):
    app = app_with(
        play,
        ([69, 0, 5, 2], "no link"),
        ([95, 0, 3, 2], ""),
        ([78, 0], [[None, None, None, [None, None, "https://example.test/a.png"]], None, ["x"]]),
        ([145, 0, 1, 0], "soon"),
        ([13], [5, "many", [7]]),
        ([51], [["good", "good"], [None, ["1", 1], None, ["3"], ["4", "x"], ["5", 0]], ["", "x"]]),
        ([57, 0, 0, 0, 0, 1, 0, 0], "free"),
    )
    assert app.developer_website is app.icon is app.updated is app.installs is None
    assert [str(shot) for shot in app.screenshots] == ["https://example.test/a.png"]
    assert app.min_installs is app.max_installs is None
    assert app.score is app.ratings is app.reviews is None
    assert app.histogram == {"1": 1, "5": 0}
    assert (app.price, app.free, app.title) == (None, None, "Example App")


def test_a_real_zero_stays_a_zero(play):
    zeros = [None, *(["0", 0] for _ in range(5))]
    changes = ([13], ["0+", 0, 0]), ([51], [["0.0", 0], zeros, ["0", 0], ["0", 0]])
    app = app_with(play, *changes)
    assert (app.min_installs, app.max_installs, app.score) == (0, 0, 0)
    assert (app.ratings, app.reviews) == (0, 0)
    assert app.histogram == {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}


def test_an_application_in_pre_registration(play):
    app = app_with(play, ([10], None), ([13], [None, None, 516_213]), ([18], [1]), ([51], None))
    assert app.availability == Availability.PRE_REGISTRATION
    assert app.released is app.released_at is app.installs is app.min_installs is None
    assert app.max_installs == 516_213
    assert app.ratings is app.reviews is app.histogram is None


@pytest.mark.parametrize("counts", [[], [None, None], [None, ["1"], ["2", None]], "none"])
def test_a_histogram_without_a_number_is_missing(play, counts):
    assert app_with(play, ([51, 1], counts)).histogram is None


def test_text_fields_are_plain_and_prefer_the_localized_description(play):
    app = app_with(
        play,
        ([12, 0, 0, 1], "Translated &amp; <b>bold</b><br>It&#39;s live"),
        ([73, 0, 1], "Fast &amp; reliable"),
        ([144, 1, 1], "What&#39;s new<br>Fixes"),
    )
    assert app.description_html == "Translated &amp; <b>bold</b><br>It&#39;s live"
    assert app.description == "Translated & bold\r\nIt's live"
    assert app.summary == "Fast & reliable"
    assert app.recent_changes == "What's new\r\nFixes"


def test_the_parts_of_the_content_rating_are_plain_text(play):
    app = app_with(play, ([9, 2, 1], "Mention d&#39;alcool"), ([9, 3, 1], "Chat &amp; more"))
    assert app.content_descriptors == "Mention d'alcool"
    assert app.interactive_elements == "Chat & more"
    app = app_with(play, ([9, 2, 1], " "), ([9, 3], None))
    assert app.content_descriptors is app.interactive_elements is None


def test_a_machine_translation_is_marked_and_keeps_the_original(play):
    translation = [[[None, "Translated"]], "German (Germany)", "English (United States)"]
    app = app_with(play, ([12], translation))
    assert app.description == "Translated"
    origin = app.description_translation
    assert origin.source_language == "German (Germany)"
    assert origin.target_language == "English (United States)"
    assert origin.original_description == "Line one\r\nLine two"
    assert origin.original_description_html == "Line one<br>Line two"


@pytest.mark.parametrize("slot", [None, [], [[[None, " "]], "German", "English"]])
def test_a_description_by_the_developer_has_no_translation(play, slot):
    app = app_with(play, ([12], slot))
    assert app.description == "Line one\r\nLine two"
    assert app.description_translation is None


def test_a_translation_without_details_is_still_marked(play):
    origin = app_with(play, ([12, 0, 0, 1], "Translated"), ([72], None)).description_translation
    assert set(origin.model_dump().values()) == {None}


@pytest.mark.parametrize(
    "slot, expected",
    [
        (["$0.99 - $49.99 per item", [0]], True),
        ([None, [True]], True),
        ([1], True),
        ([0], False),
        (["  "], False),
        ([], False),
        (None, False),
    ],
)
def test_in_app_purchases(play, slot, expected):
    assert app_with(play, ([19], slot)).offers_iap is expected


def test_a_sale(play):
    app = app_with(play, ([57, 0, 0, 0, 0], sale_offer()))
    assert (app.price, app.currency, app.price_text, app.free) == (0.5, "USD", "$0.50", False)
    assert (app.sale.original_price, app.sale.original_price_text) == (1.99, "$1.99")
    assert app.sale.discount_percent == 75
    assert app.sale.ends == datetime(2027, 1, 15, 8, tzinfo=timezone.utc)


def test_a_sale_without_a_discount_and_an_end(play):
    offer = [None, [[500_000, "USD", "$0.50"], [1_990_000]]]
    sale = app_with(play, ([57, 0, 0, 0, 0], offer)).sale
    assert sale.model_dump(exclude_none=True) == {"original_price": 1.99}


def test_a_missing_badge_is_a_no(play):
    app = app_with(play, ([48], None), ([94], None), ([168], None), ([19], [None, [True]]))
    assert (app.contains_ads, app.in_play_pass, app.is_government) == (False, False, False)
    # The form for an application in pre-registration, without prices yet.
    assert (app.offers_iap, app.in_app_price_range) == (True, None)


@pytest.mark.parametrize(
    "status, available, availability",
    [
        ([2], True, "available"),
        ([1], False, "pre_registration"),
        ([1, None, ["Coming soon"]], False, "pre_registration"),
        ([], False, "unavailable"),
        ([3], None, None),
        (["?"], None, None),
        (7, None, None),
        (None, None, None),
    ],
)
def test_availability(play, status, available, availability):
    app = app_with(play, ([18], status))
    assert (app.available, app.availability) == (available, availability)


@pytest.mark.parametrize(
    "slot, expected",
    [
        ([[["1.0"]], [[[36]], [[[26, "8.0"]]]]], "8.0"),
        # The target SDK is not the required Android version.
        ([[None, []], [[[28, "9"]], [None, []]]], None),
        ([[["1.0"]], [[[36]], [[[26, "  "]]]]], None),
    ],
)
def test_android_version(play, slot, expected):
    assert app_with(play, ([140], slot)).android_version == expected


@pytest.mark.parametrize(
    "slot, target, minimum",
    [([[None, []], [[[33]], [None, []]]], 33, None), ([], None, None), (None, None, None)],
)
def test_api_levels_can_be_missing(play, slot, target, minimum):
    app = app_with(play, ([140], slot))
    assert (app.target_sdk, app.min_sdk) == (target, minimum)


def test_the_legal_identity_of_the_developer(play):
    app = app_with(play)
    assert app.developer_phone == "+10000000001"
    assert app.developer_legal == DeveloperLegalInfo(
        name="Example Corp",
        email="legal@example.test",
        address="1 Example Way\nExample City",
        phone="+10000000002",
    )


def test_the_legal_address_stands_in_for_a_missing_contact_address(play):
    app = app_with(play, ([69, 2], None), ([69, 3], None))
    assert app.developer_address == "1 Example Way\nExample City"
    assert app.developer_phone is None


def test_a_developer_with_little_or_no_legal_data(play):
    app = app_with(play, ([69, 4], ["Example Corp"]))
    assert app.developer_legal == DeveloperLegalInfo(name="Example Corp")
    app = app_with(play, ([69, 4], [None, ["legal@example.test"]]))
    assert app.developer_legal is None
    app = app_with(play, ([69, 4], None), ([69, 2], None))
    assert app.developer_legal is app.developer_address is None


@pytest.mark.parametrize(
    "link, expected",
    [
        ("/store/apps/dev?id=123", "https://play.google.com/store/apps/dev?id=123"),
        ("https://example.test/dev", "https://example.test/dev"),
        ("", None),
        (7, None),
        (None, None),
    ],
)
def test_the_developer_link_is_complete(play, link, expected):
    app = app_with(play, ([68, 1, 4, 2], link))
    assert (app.developer_url and str(app.developer_url)) == expected


def test_the_developer_link_does_not_replace_a_missing_id(play):
    assert app_with(play, ([68, 2], None)).developer_id is None


def test_a_missing_application(play):
    with pytest.raises(AppNotFound, match="com.example.app"):
        play.answer(apps_rpc(5)).app("com.example.app")
    assert len(play.requests) == 1


@pytest.mark.parametrize(
    "refused",
    [apps_rpc(3), apps_rpc([[None]]), apps_rpc(), rpc("Ws7gDc", []), "not an answer", 400, 404],
)
def test_a_refused_call_falls_back_to_the_details_page(play, refused):
    record = app_record()
    play.answer(refused, app_html(record), apps_rpc(record))
    from_page = play.app("com.example.app", lang="pt", country="br")
    page = play.requests[1]
    assert (page.method, page.path) == ("GET", "/store/apps/details")
    assert page.params == {"id": "com.example.app", "hl": "pt", "gl": "br"}
    assert from_page.from_web_page is True
    from_call = play.app("com.example.app")
    assert from_page.model_copy(update={"from_web_page": False}) == from_call


@pytest.mark.parametrize("page", ['<div id="error-section">Страница не найдена.</div>', 404])
def test_an_error_page_is_a_missing_application(play, page):
    with pytest.raises(AppNotFound, match="com.example.app"):
        play.answer(apps_rpc(3), page).app("com.example.app")


@pytest.mark.parametrize(
    "page",
    [
        "<html></html>",
        html_data(ds5=[]),
        html_data(ds5=[None, [None, None, [[None]]]]),
        # The words of the error page prove nothing: reviews and descriptions have them too.
        html_data(ds6=[None, [None, None, app_record()]], ds7=["Network not found, 1 star"]),
        "<h1>We're sorry...</h1><p>your computer may be sending automated queries</p>",
    ],
)
def test_an_unknown_format_is_not_reported_as_a_missing_application(play, page):
    with pytest.raises(ParsingError):
        play.answer(apps_rpc(3), page).app("com.example.app")


@pytest.mark.parametrize("answer, error", [(429, QuotaExceeded), (NO_ROUTE, NetworkError)])
def test_a_rate_limit_or_a_lost_connection_does_not_cause_another_request(play, answer, error):
    with pytest.raises(error):
        play.answer(answer).app("com.example.app")
    assert len(play.requests) == 1


@pytest.mark.parametrize("app_id", ["", " ", "com.example app", "com.example.app\n", None])
def test_an_invalid_id_is_rejected_without_a_request(play, app_id):
    with pytest.raises(ValueError, match="app_id"):
        play.app(app_id)


def test_an_unexpected_exception_is_a_parsing_error_with_its_cause(play, monkeypatch):
    def fail(record):
        raise KeyError("future")

    monkeypatch.setattr(details, "read_permissions", fail)
    with pytest.raises(ParsingError, match="com.example.app.*future") as raised:
        play.answer(apps_rpc(app_record()), app_html(app_record())).app("com.example.app")
    assert isinstance(raised.value.__cause__, KeyError)
    assert raised.value.__cause__.__traceback__ is not None


def test_an_http_error_keeps_the_answer_for_debugging(play):
    with pytest.raises(HttpStatusError) as raised:
        play.answer(400, httpx.Response(500, content="details of the failure")).app("a.b")
    assert raised.value.__cause__.response.text == "details of the failure"
