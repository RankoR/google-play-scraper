"""What a request of an operation becomes on the way to Google Play."""

import pytest

from google_play_scraper import HttpStatusError
from google_play_scraper.internal.operation import HttpRequest
from tests.client.test_client_operations import run
from tests.play import FakePlay


def send(play, request):
    def operation():
        return (yield request)

    return run(play, operation())


def test_a_request_has_the_headers_of_a_browser(play):
    assert send(play.answer("answer"), HttpRequest("GET", "/path", {"q": "a b&c"})) == "answer"
    (sent,) = play.requests
    assert (sent.method, sent.path, sent.body) == ("GET", "/path", b"")
    assert sent.params == {"q": "a b&c", "hl": "en", "gl": "us"}
    assert sent.headers["Origin"] == "https://play.google.com"
    assert sent.headers["User-Agent"].startswith("Mozilla/5.0 ")


def test_a_form_is_encoded(play):
    send(play.answer(""), HttpRequest("POST", "/path", {}, {"f.req": '[["ä&="]]'}))
    (sent,) = play.requests
    assert sent.body == b"f.req=%5B%5B%22%C3%A4%26%3D%22%5D%5D"
    assert sent.headers["Content-Type"] == "application/x-www-form-urlencoded;charset=UTF-8"


@pytest.mark.parametrize("use_async", [False, True])
def test_the_language_and_the_country_of_the_client_fill_gaps(use_async):
    play = FakePlay(use_async, lang="pt", country="br").answer("", "", "")
    send(play, HttpRequest("GET", "/path", {}))
    send(play, HttpRequest("GET", "/path", {"hl": "fr"}))
    send(play, HttpRequest("GET", "/path", {}, localized=False))
    assert [sent.params for sent in play.requests] == [
        {"hl": "pt", "gl": "br"}, {"hl": "fr", "gl": "br"}, {},
    ]


def test_a_method_passes_its_language_and_country_on(play):
    play.answer("", "")
    for options in [{"lang": "fr", "country": "ca"}, {"lang": None, "country": None}]:
        run(play, _localized(play, options))
    assert [sent.params for sent in play.requests] == [
        {"hl": "fr", "gl": "ca"}, {"hl": "en", "gl": "us"},
    ]


def _localized(play, options):
    yield HttpRequest("GET", "/path", play.client._locale(**options))


@pytest.mark.parametrize("status", [400, 404, 500])
def test_an_http_error_has_its_status(play, status):
    with pytest.raises(HttpStatusError, match=f"HTTP Error {status}") as caught:
        send(play.answer(status), HttpRequest("GET", "/path", {}))
    assert caught.value.status_code == status
