"""Request sequences shared by the synchronous and the asynchronous client.

An operation is a generator. It yields the requests it needs, gets the body of
each response back, and returns the result. A failed request is raised at the
`yield`, so an operation that has another way to get the data can catch it.

Operations never touch the network. `GooglePlayClient` drives them and does the
transfer, so paging and fallbacks behave the same in both clients.
"""

import json
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, TypeVar

from ..exceptions import GooglePlayError, HttpStatusError, ParsingError, RpcError

T = TypeVar("T")
Outcome = TypeVar("Outcome")

# Google Play refused or changed one call, so another way may still give the data.
# After a rate limit or without a connection, more requests make no sense.
ENDPOINT_FAILURES = (RpcError, HttpStatusError, ParsingError)

RPC_PATH = "/_/PlayStoreUi/data/batchexecute"

# The RPC status for a missing item.
NOT_FOUND = 5

# The parameters `hl` and `gl` of a request.
Locale = Dict[str, str]


@dataclass(frozen=True)
class HttpRequest:
    method: str
    path: str
    params: Dict[str, Any]
    data: Any = None
    # Whether the answer depends on the language and the country.
    localized: bool = True


Operation = Generator[HttpRequest, str, T]


def resume(step: Callable[[Outcome], HttpRequest], outcome: Outcome) -> HttpRequest:
    """Continues an operation with the outcome of its request, through `send` or `throw`.

    An operation checks its arguments before its first request, so any other error after
    it means that the answer is not as expected.
    """
    try:
        return step(outcome)
    except (StopIteration, GooglePlayError):
        raise
    except Exception as error:
        raise ParsingError(f"Unexpected response: {type(error).__name__}: {error}") from error


def rpc_request(rpc_id: str, arguments: Any, locale: Locale) -> HttpRequest:
    return _rpc_request(rpc_id, {"generic": arguments}, locale)


def rpc_batch_request(rpc_id: str, calls: List[Any], locale: Locale) -> HttpRequest:
    """Sends several calls in one request, each one with its position as the tag."""
    tagged = {str(position): arguments for position, arguments in enumerate(calls)}
    return _rpc_request(rpc_id, tagged, locale)


def _rpc_request(rpc_id: str, calls: Dict[str, Any], params: Dict[str, str]) -> HttpRequest:
    rows = [[rpc_id, json.dumps(arguments), None, tag] for tag, arguments in calls.items()]
    return HttpRequest(
        "POST", RPC_PATH, {"rpcids": rpc_id, **params}, {"f.req": json.dumps([rows])}
    )
