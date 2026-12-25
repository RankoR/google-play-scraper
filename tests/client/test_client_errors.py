"""Failures that every method reports in the same way."""

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from google_play_scraper import (
    HttpStatusError, NetworkError, ParsingError, QuotaExceeded, RpcError,
)
from tests.fixtures import rejected_rpc, rpc, suggestions_rpc
from tests.play import FakePlay

# The methods that take their data from one call, with its arguments and its ID.
RPC_METHODS = {
    "categories": ((), "KT5WVe"),
    "developer": (("1000000000000000001",), "Ws7gDc"),
    "developer_apps": (("1000000000000000001",), "MRTdke"),
    "events": (("com.example.app",), "ZittHe"),
    "home": ((), "w3QCWb"),
    "list": ((), "vyAe2"),
    "promotion": (("promotion_example",), "WY8VIe"),
    "review": (("com.example.app", "review-1"), "oCPfdb"),
    "reviews": (("com.example.app",), "UsvDTd"),
    "similar": (("com.example.app",), "ag2B9c"),
    "stories": (("com.example.app",), "yowZ5"),
    "suggest": (("term",), "IJ4APc"),
}


@pytest.fixture(params=RPC_METHODS)
def method(request, play):
    arguments, rpc_id = RPC_METHODS[request.param]
    return lambda: getattr(play, request.param)(*arguments), rpc_id


def test_a_rejected_call_reports_its_status(play, method):
    call, rpc_id = method
    play.answer(rejected_rpc(rpc_id, 13))
    with pytest.raises(RpcError) as caught:
        call()
    assert caught.value.code == 13


def test_an_answer_to_another_call_is_an_error(play, method):
    call, _ = method
    play.answer(rpc("OTHER", [[]]))
    with pytest.raises(ParsingError):
        call()


@pytest.mark.parametrize(
    "answer, error",
    [
        (429, QuotaExceeded),
        (503, QuotaExceeded),
        (500, HttpStatusError),
        (httpx.ConnectError("no route"), NetworkError),
    ],
)
def test_a_failed_request_is_not_repeated(play, method, answer, error):
    call, _ = method
    play.answer(answer)
    with pytest.raises(error):
        call()
    assert len(play.requests) == 1


def redirect(location):
    return httpx.Response(302, headers={"Location": location})


@pytest.mark.parametrize("host", ["www.google.com", "ipv4.google.com"])
def test_a_redirect_to_the_captcha_page_is_a_rate_limit(play, host):
    play.answer(redirect(f"https://{host}/sorry/index?continue=https://play.google.com/"))
    with pytest.raises(QuotaExceeded):
        play.suggest("term")


@pytest.mark.parametrize(
    "answer",
    [
        302,
        redirect("https://consent.google.com/m?continue=https://play.google.com/sorry/"),
        redirect("/relative"),
        redirect("https://[broken"),
    ],
)
def test_another_redirect_is_not_a_rate_limit(play, answer):
    play.answer(answer)
    with pytest.raises(HttpStatusError) as caught:
        play.suggest("term")
    assert caught.value.status_code == 302


def test_a_redirect_to_an_invalid_address_is_a_network_error(play):
    play.answer(redirect("https://example.test:port/sorry/"))
    with pytest.raises(NetworkError):
        play.suggest("term")


@pytest.mark.parametrize("use_async", [False, True])
def test_throttled_requests_keep_their_distance(use_async):
    play = FakePlay(use_async, throttle_requests_per_second=20)
    times = []

    def respond(_):
        times.append(time.monotonic())
        return suggestions_rpc("term")

    play.respond_with(respond)
    # One event loop for all requests, as in an application.
    if use_async:
        async def ask():
            for _ in range(3):
                await play.client.asuggest("term")
        asyncio.run(ask())
    else:
        for _ in range(3):
            play.client.suggest("term")
    # A bit less than 1/20 s, because the clocks have different resolutions.
    assert all(later - earlier > 0.045 for earlier, later in zip(times, times[1:]))


@pytest.mark.parametrize("use_async", [False, True], ids=["threads", "asyncio"])
def test_parallel_requests_are_throttled_too(use_async):
    play = FakePlay(use_async, throttle_requests_per_second=20)
    times = []

    def respond(_):
        times.append(time.monotonic())
        return suggestions_rpc("term")

    play.respond_with(respond)
    start = time.monotonic()
    if use_async:
        async def ask():
            await asyncio.gather(*(play.client.asuggest("term") for _ in range(6)))
        asyncio.run(ask())
    else:
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(play.client.suggest, ["term"] * 6))
    assert len(times) == 6
    # Counted from the start, because a request that wakes up late shortens the next gap.
    assert all(
        moment - start > number * 0.05 - 0.005 for number, moment in enumerate(sorted(times))
    )
