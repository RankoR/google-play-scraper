import asyncio
import inspect

import httpx
import pytest

from google_play_scraper import GooglePlayClient, GooglePlayError
from google_play_scraper.internal.operation import HttpRequest


def run(play, operation):
    if play.use_async:
        return asyncio.run(play.client._arun(operation))
    return play.client._run(operation)


def get(path):
    return HttpRequest("GET", path, {})


def test_an_operation_gets_each_body_and_returns_its_result(play):
    def operation():
        first = yield get("/one")
        second = yield HttpRequest("POST", "/two", {"x": "1"}, {"form": "value"})
        return [first, second]

    play.answer("first", "second")
    assert run(play, operation()) == ["first", "second"]
    assert [(r.method, r.path) for r in play.requests] == [("GET", "/one"), ("POST", "/two")]
    assert play.requests[1].params == {"x": "1", "hl": "en", "gl": "us"}
    assert play.requests[1].body == b"form=value"


def test_an_operation_can_handle_a_failed_request_and_go_on(play):
    def operation():
        try:
            yield get("/refused")
        except GooglePlayError:
            return (yield get("/fallback"))

    play.answer(500, "from the fallback")
    assert run(play, operation()) == "from the fallback"


def test_an_unhandled_failure_ends_the_operation(play):
    def operation():
        yield get("/one")
        yield get("/two")

    play.answer(httpx.ConnectError("no route"))
    with pytest.raises(GooglePlayError, match="no route"):
        run(play, operation())
    assert len(play.requests) == 1


def test_an_operation_without_requests_returns_at_once(play):
    def operation():
        return "done"
        yield

    assert run(play, operation()) == "done"


def test_every_method_has_an_asynchronous_twin_with_the_same_parameters():
    public = {
        name: method
        for name, method in inspect.getmembers(GooglePlayClient, inspect.isfunction)
        if not name.startswith("_")
    }
    synchronous = {n: m for n, m in public.items() if not inspect.iscoroutinefunction(m)}
    assert len(public) == 2 * len(synchronous)
    for name, method in synchronous.items():
        assert inspect.signature(public[f"a{name}"]) == inspect.signature(method)


def test_the_network_is_blocked_in_tests():
    with pytest.raises(AssertionError, match="forbidden in tests"):
        GooglePlayClient(verify_ssl=False).suggest("term")
