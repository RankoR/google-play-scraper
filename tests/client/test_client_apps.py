import gc
import tracemalloc

import httpx
import pytest

from google_play_scraper import (
    AppDetails, AppNotFound, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
)
from google_play_scraper.internal import details
from google_play_scraper.internal.extractor import at
from tests.fixtures import app_html, app_record, apps_rpc, batch_rpc, put


def ids(count):
    return [f"com.example.app{index}" for index in range(count)]


def record(title):
    changed = app_record()
    put(changed, [0, 0], title)
    return changed


def outcomes(results):
    """The type of each error, or `None` for an application with details."""
    return [None if isinstance(result, AppDetails) else type(result) for result in results]


def test_splits_the_applications_into_batches_and_keeps_their_order(play):
    play.respond_with(lambda request: apps_rpc(
        *(record(call.arguments[5][0][0].title()) for call in request.calls)
    ))
    wanted = ids(120)
    apps = play.apps(iter(wanted), lang="pt", country="br")
    assert [len(request.calls) for request in play.requests] == [50, 50, 20]
    assert [call.tag for call in play.requests[2].calls] == [str(tag) for tag in range(20)]
    assert play.requests[0].params == {"rpcids": "Ws7gDc", "hl": "pt", "gl": "br"}
    assert [app.app_id for app in apps] == wanted
    assert [app.title for app in apps] == [app_id.title() for app_id in wanted]


def test_answers_are_matched_by_their_tag_and_fail_one_by_one(play):
    third, first = ([None, [None, None, record(title)]] for title in ("Third", "First"))
    play.answer(batch_rpc("Ws7gDc", {2: third, 1: 5, 0: first}))
    one, two, three = play.apps(ids(3))
    assert (one.app_id, one.title) == ("com.example.app0", "First")
    assert isinstance(two, AppNotFound) and "com.example.app1" in str(two)
    assert (three.app_id, three.title) == ("com.example.app2", "Third")


def test_no_applications_need_no_request(play):
    assert play.apps([]) == []
    assert play.requests == []


def test_an_application_can_be_requested_twice(play):
    play.answer(apps_rpc(record("One"), record("One")))
    first, second = play.apps(["com.example.app"] * 2)
    assert first == second


def test_only_refused_calls_fall_back_to_pages(play):
    play.answer(apps_rpc(3, record("Called"), 13), app_html(record("A")), app_html(record("B")))
    apps = play.apps(ids(3))
    assert [app.title for app in apps] == ["A", "Called", "B"]
    assert [app.from_web_page for app in apps] == [True, False, True]
    assert [request.params.get("id") for request in play.requests] == [
        None, "com.example.app0", "com.example.app2",
    ]


def test_a_call_without_an_answer_falls_back_to_its_page(play):
    play.answer(apps_rpc(record("Called")), app_html(record("Page")))
    assert [app.title for app in play.apps(ids(2))] == ["Called", "Page"]


def test_a_page_decides_what_exists_after_a_refused_request(play):
    play.answer(400, 404, "<html></html>", app_html(record("Page")))
    assert outcomes(play.apps(ids(3))) == [AppNotFound, ParsingError, None]


def test_a_refused_batch_does_not_change_the_next_one(play):
    def respond(request):
        if request.method == "GET":
            return app_html(record("Page"))
        return 500 if len(request.calls) == 50 else apps_rpc(record("Called"))

    apps = play.respond_with(respond).apps(ids(51))
    assert [app.title for app in apps] == ["Page"] * 50 + ["Called"]
    assert [request.method for request in play.requests] == ["POST"] * 2 + ["GET"] * 50


@pytest.mark.parametrize(
    "failure, error", [(429, QuotaExceeded), (httpx.ReadTimeout("timed out"), NetworkError)]
)
def test_a_failed_page_costs_no_result_of_any_batch(play, failure, error):
    good = [app_record()] * 49
    play.answer(apps_rpc(3, *good), apps_rpc(3, *good), failure)
    assert outcomes(play.apps(ids(100))) == ([error] + [None] * 49) * 2
    assert [request.method for request in play.requests] == ["POST", "POST", "GET"]


def test_an_unreadable_batch_costs_no_result_of_the_others(play):
    pages = [app_html(record("Page")) for _ in range(50)]
    play.answer(apps_rpc(*[app_record()] * 50), "not an answer", apps_rpc(app_record()), *pages)
    apps = play.apps(ids(101))
    assert [app.from_web_page for app in apps] == [False] * 50 + [True] * 50 + [False]


def test_pages_still_answer_when_google_refuses_every_batch(play):
    play.respond_with(lambda request: 400 if request.method == "POST" else app_html(app_record()))
    assert outcomes(play.apps(ids(300))) == [None] * 300
    assert len(play.requests) == 306


def test_a_blocked_client_stops_after_three_refused_requests(play):
    apps = play.respond_with(lambda request: 403).apps(ids(200))
    assert len(play.requests) == 3
    assert outcomes(apps) == [HttpStatusError] * 200


def test_only_refusals_in_a_row_count_and_a_missing_page_is_an_answer(play):
    page = app_html(record("Page"))
    play.answer(400, 500, 404, 500, page, 500, page)
    assert outcomes(play.apps(ids(6))) == [
        HttpStatusError, AppNotFound, HttpStatusError, None, HttpStatusError, None,
    ]


def test_stops_after_ten_pages_without_readable_data(play):
    apps = play.respond_with(lambda request: "<html>Something else</html>").apps(ids(200))
    assert outcomes(apps) == [ParsingError] * 200
    assert [request.method for request in play.requests] == ["POST"] * 4 + ["GET"] * 10


def test_unreadable_pages_leave_the_results_of_the_batches(play):
    batch = apps_rpc(*[3] * 20, *[app_record()] * 30)
    play.answer(batch, *["<html></html>"] * 10)
    assert outcomes(play.apps(ids(50))) == [ParsingError] * 20 + [None] * 30


def test_a_readable_page_or_a_missing_application_resets_the_count_of_unreadable_ones(play):
    unreadable = ["<html></html>"] * 9
    readable = app_html(app_record())
    missing = '<div id="error-section"></div>'
    pages = [*unreadable, readable, *unreadable, 404, *unreadable, missing, *unreadable]
    play.answer("not an answer", *pages)
    nine = [ParsingError] * 9
    assert outcomes(play.apps(ids(39))) == [
        *nine, None, *nine, AppNotFound, *nine, AppNotFound, *nine,
    ]


def test_an_http_error_between_unreadable_pages_does_not_reset_their_count(play):
    unreadable = "<html></html>"
    play.answer("not an answer", *[unreadable] * 5, 500, *[unreadable] * 5)
    expected = [ParsingError] * 5 + [HttpStatusError] + [ParsingError] * 14
    assert outcomes(play.apps(ids(20))) == expected


def test_an_unexpected_exception_costs_only_its_application(play, monkeypatch):
    def read_permissions(changed):
        if at(changed, 0, 0) == "Broken":
            raise KeyError("future")
        return []

    monkeypatch.setattr(details, "read_permissions", read_permissions)
    play.answer(apps_rpc(record("A"), record("Broken"), record("B")), app_html(record("Broken")))
    apps = play.apps(ids(3))
    assert outcomes(apps) == [None, ParsingError, None]
    assert "com.example.app1" in str(apps[1]) and "future" in str(apps[1])


FILLING = "x" * 1_000_000


def errors_and_kept_memory(play, batch, page):
    """Asks for 12 applications and returns the errors with the bytes that they occupy.

    An answer is a status with a body, which gets memory of its own for each request.
    """
    def respond(request):
        status, body = batch if request.method == "POST" else page
        return httpx.Response(status, content=body.encode())

    play.respond_with(respond)
    play.apps(ids(12))  # Fills all caches first.
    gc.collect()
    tracemalloc.start()
    try:
        errors = play.apps(ids(12))
        gc.collect()
        return errors, tracemalloc.get_traced_memory()[0]
    finally:
        tracemalloc.stop()


REFUSED = 200, apps_rpc(*[3] * 12)


@pytest.mark.parametrize(
    "batch, page, error",
    [
        ((200, apps_rpc(*[5] * 12) + " " * len(FILLING)), None, AppNotFound),
        ((429, FILLING), None, QuotaExceeded),
        (REFUSED, (200, FILLING), ParsingError),
        (REFUSED, (200, '<div id="error-section">' + FILLING), AppNotFound),
        (REFUSED, (404, FILLING), AppNotFound),
        (REFUSED, (500, FILLING), HttpStatusError),
        (REFUSED, (429, FILLING), QuotaExceeded),
    ],
)
def test_errors_keep_no_answer_in_memory(play, batch, page, error):
    errors, kept = errors_and_kept_memory(play, batch, page)
    assert outcomes(errors) == [error] * 12
    assert kept < len(FILLING) / 10


def test_an_error_from_an_unexpected_exception_keeps_no_answer_in_memory(play, monkeypatch):
    monkeypatch.setattr(details, "read_permissions", lambda record: {}[len(record)])
    changed = put(app_record(), [72, 0, 1], FILLING)
    errors, kept = errors_and_kept_memory(
        play, (200, apps_rpc(*[changed] * 12)), (200, app_html(changed))
    )
    assert outcomes(errors) == [ParsingError] * 12
    assert kept < len(FILLING) / 10


@pytest.mark.parametrize(
    "failure, error", [(429, QuotaExceeded), (httpx.ReadTimeout("timed out"), NetworkError)]
)
def test_a_rate_limit_or_a_lost_connection_keeps_finished_results(play, failure, error):
    play.answer(apps_rpc(*[app_record()] * 50), failure)
    assert outcomes(play.apps(ids(120))) == [None] * 50 + [error] * 70
    # The same while pages are read.
    play.answer(apps_rpc(app_record(), 3, 3), failure)
    assert outcomes(play.apps(ids(3))) == [None, error, error]


def test_invalid_ids_are_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.apps(["com.example.app", ""])
    with pytest.raises(TypeError, match="list"):
        play.apps("com.example.app")
