"""Failures that every method reports in the same way."""

import httpx
import pytest

from google_play_scraper import GooglePlayError, ParsingError, QuotaExceeded, RpcError
from tests.fixtures import rejected_rpc, rpc

# The methods that take their data from one call, with its arguments and its ID.
RPC_METHODS = {
    "list": ((), "vyAe2"),
    "reviews": (("com.example.app",), "UsvDTd"),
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
        (500, GooglePlayError),
        (httpx.ConnectError("no route"), GooglePlayError),
    ],
)
def test_a_failed_request_is_not_repeated(play, method, answer, error):
    call, _ = method
    play.answer(answer)
    with pytest.raises(error):
        call()
    assert len(play.requests) == 1
