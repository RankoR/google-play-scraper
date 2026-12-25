import asyncio
import inspect

import httpx
import pytest

from google_play_scraper import GooglePlayClient, GooglePlayError, HttpStatusError, ParsingError
from google_play_scraper.internal.operation import HttpRequest
from google_play_scraper.internal.request import Requester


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


@pytest.mark.parametrize("answer", ["an answer", 404])
def test_an_unexpected_error_after_an_answer_is_a_parsing_error(play, answer):
    def operation():
        try:
            yield get("/one")
        except HttpStatusError:
            pass
        return [][1]

    play.answer(answer)
    with pytest.raises(ParsingError, match="IndexError: list index out of range") as caught:
        run(play, operation())
    assert isinstance(caught.value.__cause__, IndexError)


def test_the_errors_of_the_library_stay_what_they_are(play):
    error = GooglePlayError("of the library")

    def operation():
        yield get("/one")
        raise error

    play.answer("an answer")
    with pytest.raises(GooglePlayError) as caught:
        run(play, operation())
    assert caught.value is error


@pytest.mark.parametrize("error", [ValueError("an argument"), TypeError("an argument")])
def test_an_error_before_the_first_request_stays_what_it_is(play, error):
    def operation():
        raise error
        yield

    with pytest.raises(type(error)) as caught:
        run(play, operation())
    assert caught.value is error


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
    client = GooglePlayClient(verify_ssl=False)
    with pytest.raises(AssertionError, match="forbidden in tests"):
        client.suggest("term")
    with pytest.raises(AssertionError, match="forbidden in tests"):
        asyncio.run(client.asuggest("term"))


@pytest.mark.parametrize(
    "address",
    ["https://example.test", "http://play.google.com", "https://play.google.com:8443"],
)
def test_requests_to_another_address_fail_in_tests(play, monkeypatch, address):
    monkeypatch.setattr(Requester, "BASE_URL", address)
    play.respond_with(lambda _: "an answer")
    with pytest.raises(AssertionError):
        play.suggest("term")
    assert play.requests == []
