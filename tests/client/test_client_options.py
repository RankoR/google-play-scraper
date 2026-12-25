"""Checks of the options that a client is made with."""

import httpx
import pytest

from google_play_scraper import GooglePlayClient, NetworkError

PROXY = "http://user:secret@127.0.0.1:8001"


@pytest.mark.parametrize(
    "proxies, message",
    [
        ({"HTTPS": PROXY}, "unknown key"),
        ({"https": PROXY, "ftp": PROXY}, "unknown key"),
        ({"https://play.google.com": PROXY}, "unknown key"),
        ({"all://*google.com": PROXY}, "unknown key"),
        ({"": PROXY}, "unknown key"),
        ({None: PROXY}, "unknown key"),
        ({PROXY: PROXY}, "unknown key"),
        ({"http": PROXY}, "only https"),
        ({"http://": PROXY}, "only https"),
        ({"https": PROXY, "https://": PROXY}, "two entries"),
        ({"https": ""}, "address"),
        ({"https": None}, "address"),
        ({"https": 8001}, "address"),
        ({"https": PROXY, "http": None}, "address"),
        ({"https": "user:secret@127.0.0.1:8001"}, "address"),
        ({"https": "ftp://user:secret@127.0.0.1:8001"}, "address"),
        ({"https": "http://user:secret@127.0.0.1:port"}, "address"),
        ({"https": "http://user:secret@"}, "address"),
        (PROXY, "dictionary"),
        ("", "dictionary"),
        ([("https", PROXY)], "dictionary"),
    ],
)
def test_proxies_that_cannot_be_used_are_an_error_without_the_password(proxies, message):
    with pytest.raises(ValueError, match=message) as caught:
        GooglePlayClient(verify_ssl=False, proxies=proxies)
    assert "secret" not in str(caught.value)
    # A traceback would also show the text of the original error.
    assert caught.value.__context__ is None


@pytest.mark.parametrize(
    "option, values",
    {
        "timeout": [0, -1, None, True, "5", float("nan"), float("inf"), 10**10],
        "retries": [-1, None, True, "2", 1.0],
        "throttle_requests_per_second": [-1, -0.5, True, "2", float("nan")],
        "verify_ssl": [None, 0, "False"],
        "lang": ["", " ", None],
        "country": ["", " ", None],
    }.items(),
)
def test_an_invalid_option_is_an_error(option, values):
    for value in values:
        with pytest.raises(ValueError, match=option):
            GooglePlayClient(**{"verify_ssl": False, option: value})


@pytest.mark.parametrize("option", ["lang", "country"])
def test_an_empty_language_or_country_of_a_call_is_an_error(play, option):
    with pytest.raises(ValueError, match=option):
        play.suggest("term", **{option: ""})


@pytest.mark.parametrize("options, seconds", [({}, 30), ({"timeout": 0.5}, 0.5)])
def test_the_timeout_counts_for_each_step_but_the_wait_for_a_connection(
    monkeypatch, options, seconds
):
    requests = []

    def handle(_, request):
        requests.append(request)
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    with pytest.raises(NetworkError):
        GooglePlayClient(verify_ssl=False, **options).suggest("term")
    assert requests[0].extensions["timeout"] == {
        "connect": seconds, "read": seconds, "write": seconds, "pool": None,
    }
