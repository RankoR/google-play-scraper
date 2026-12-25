"""Repeated requests, which a caller has to ask for."""

import ssl
import time

import httpx
import pytest

from google_play_scraper import (
    HttpStatusError, NetworkError, ParsingError, QuotaExceeded, RpcError,
)
from google_play_scraper.internal import request as request_module
from tests.fixtures import rejected_rpc, suggestions_rpc
from tests.play import FakePlay

PASSING = [
    500,
    502,
    504,
    httpx.ConnectError("no route"),
    httpx.ReadError(""),
    httpx.RemoteProtocolError("Server disconnected without sending a response."),
    httpx.ConnectTimeout(""),
    httpx.ReadTimeout(""),
]


@pytest.fixture(params=[False, True], ids=["sync", "async"])
def make_play(request, monkeypatch):
    monkeypatch.setattr(request_module, "RETRY_PAUSE", 0.001)
    return lambda **options: FakePlay(request.param, **options)


@pytest.mark.parametrize("failure", PASSING, ids=repr)
def test_a_passing_failure_is_repeated(make_play, failure):
    play = make_play(retries=2).answer(failure, failure, suggestions_rpc("term"))
    assert play.suggest("term") == ["term"]
    assert play.requests == [play.requests[0]] * 3


@pytest.mark.parametrize("failure", PASSING, ids=repr)
def test_the_last_failure_is_the_error(make_play, failure):
    play = make_play(retries=2).answer(500, 500, failure)
    with pytest.raises(HttpStatusError if isinstance(failure, int) else NetworkError):
        play.suggest("term")
    play.assert_all_answers_used()


@pytest.mark.parametrize(
    "answer, error",
    [
        (429, QuotaExceeded),
        (503, QuotaExceeded),
        (
            httpx.Response(302, headers={"Location": "https://www.google.com/sorry/index"}),
            QuotaExceeded,
        ),
        (404, HttpStatusError),
        (501, HttpStatusError),
        (httpx.ProxyError("407 Proxy Authentication Required"), NetworkError),
        ("no answer in it", ParsingError),
        (rejected_rpc("IJ4APc", 13), RpcError),
    ],
)
def test_any_other_failure_is_not_repeated(make_play, answer, error):
    play = make_play(retries=2).answer(answer)
    with pytest.raises(error):
        play.suggest("term")
    assert len(play.requests) == 1


def test_a_certificate_error_that_the_caller_handles_does_not_count(make_play):
    play = make_play(retries=1).answer(httpx.ConnectError("lost"), suggestions_rpc("term"))
    try:
        raise ssl.SSLCertVerificationError("of another server")
    except ssl.SSLError:
        assert play.suggest("term") == ["term"]


def test_a_rate_limit_ends_the_repetitions(make_play):
    play = make_play(retries=5).answer(500, 429)
    with pytest.raises(QuotaExceeded):
        play.suggest("term")
    assert len(play.requests) == 2


def request_times(play, failures):
    """Returns the times of the requests, counted from the start of the call."""
    times = []

    def respond(_):
        times.append(time.monotonic() - start)
        return 500 if len(times) <= failures else suggestions_rpc("term")

    start = time.monotonic()
    assert play.respond_with(respond).suggest("term") == ["term"]
    return times


def test_the_pause_grows_up_to_a_limit(make_play, monkeypatch):
    monkeypatch.setattr(request_module, "RETRY_PAUSE", 0.04)
    monkeypatch.setattr(request_module, "MAX_RETRY_PAUSE", 0.1)
    times = request_times(make_play(retries=4), failures=4)
    pauses = [later - earlier for earlier, later in zip(times, times[1:])]
    # Each one has at least half of its full length: 0.04, 0.08, 0.1 and 0.1 s.
    assert all(pause > least for pause, least in zip(pauses, [0.019, 0.039, 0.049, 0.049]))
    assert times[-1] < 1


def test_repetitions_keep_to_the_throttle(make_play):
    play = make_play(retries=3, throttle_requests_per_second=20)
    assert request_times(play, failures=3)[-1] > 0.145
