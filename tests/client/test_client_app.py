from datetime import datetime

import pytest

from google_play_scraper import AppNotFound, Availability, ParsingError
from tests.fixtures import app_html, app_record, fold, html_data, put


def app_with(play, *changes):
    record = app_record()
    for path, value in changes:
        put(record, path, value)
    return play.answer(app_html(record)).app("com.example.app")


def test_reads_every_field(play):
    app = app_with(play)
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
    assert app.offers_iap is True
    assert app.android_version == "7.0"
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
    assert app.released == "January 1, 2020"
    assert app.updated == datetime.fromtimestamp(1_600_000_000)
    assert app.version == "1.0.0"
    assert app.recent_changes == "Example changes"


@pytest.mark.parametrize("keep", [0, 1, 60, 141])
def test_a_folded_record_reads_the_same(play, keep):
    record = app_record()
    folded = fold(record, keep)
    folded[-1]["146"] = fold(record[145], 0)
    play.answer(app_html(record), app_html(folded))
    assert play.app("com.example.app") == play.app("com.example.app")


def test_requests_the_details_page_with_the_default_or_given_locale(play):
    page = app_html(app_record())
    play.answer(page, page)
    play.app("com.example.app")
    play.app("com.example.app", lang="pt", country="br")
    assert [request.path for request in play.requests] == ["/store/apps/details"] * 2
    assert play.requests[0].params == {"id": "com.example.app", "hl": "en", "gl": "us"}
    assert play.requests[1].params == {"id": "com.example.app", "hl": "pt", "gl": "br"}


def test_a_record_with_only_a_title_is_readable(play):
    app = play.answer(app_html([["Example App"]])).app("com.example.app")
    assert app.title == "Example App"
    assert app.installs is app.description is app.free is app.updated is None
    assert (app.ratings, app.price, app.screenshots) == (0, 0.0, [])
    assert app.offers_iap is False


def test_unusable_values_do_not_make_the_rest_unreadable(play):
    app = app_with(
        play,
        ([69, 0, 5, 2], "no link"),
        ([95, 0, 3, 2], ""),
        ([78, 0], [[None, None, None, [None, None, "https://example.test/a.png"]], None, ["x"]]),
        ([145, 0, 1, 0], "soon"),
        ([13, 0], 5),
        ([51, 1], [None, ["1", 1], None, ["3"]]),
        ([57, 0, 0, 0, 0, 1, 0, 0], "free"),
    )
    assert app.developer_website is app.icon is app.updated is app.installs is None
    assert [str(shot) for shot in app.screenshots] == ["https://example.test/a.png"]
    assert app.histogram == {"1": 1, "2": 0, "3": 0, "4": 0, "5": 0}
    assert (app.price, app.title) == (0.0, "Example App")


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


def test_the_legal_address_stands_in_for_a_missing_contact_address(play):
    legal = ["Example Corp", None, ["1 Example Way"]]
    assert app_with(play, ([69, 4], legal)).developer_address == "Example address"
    assert app_with(play, ([69, 2], None), ([69, 4], legal)).developer_address == "1 Example Way"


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


@pytest.mark.parametrize(
    "page",
    [
        '<div id="error-section">Страница не найдена.</div>',
        "<p>the requested URL was not found</p>",
        "<p>We're sorry</p>",
    ],
)
def test_an_error_page_is_a_missing_application(play, page):
    with pytest.raises(AppNotFound, match="com.example.app"):
        play.answer(page).app("com.example.app")


def test_http_404_is_a_missing_application(play):
    with pytest.raises(AppNotFound):
        play.answer(404).app("com.example.app")


@pytest.mark.parametrize(
    "page",
    ["<html></html>", html_data(ds5=[]), html_data(ds5=[None, [None, None, [[None]]]])],
)
def test_an_unknown_format_is_not_reported_as_a_missing_application(play, page):
    with pytest.raises(ParsingError):
        play.answer(page).app("com.example.app")


def test_an_empty_id_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.app("")
