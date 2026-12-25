import httpx
import pytest

from google_play_scraper import (
    AppDetails, AppNotFound, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
)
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
    assert len(play.requests) == 52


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
