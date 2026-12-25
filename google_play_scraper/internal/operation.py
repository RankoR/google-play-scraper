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
from typing import Any, Dict, Optional, TypeVar

from ..exceptions import HttpStatusError, ParsingError, RpcError

T = TypeVar("T")

# Google Play refused or changed one call, so another way may still give the data.
# After a rate limit or without a connection, more requests make no sense.
ENDPOINT_FAILURES = (RpcError, HttpStatusError, ParsingError)

RPC_PATH = "/_/PlayStoreUi/data/batchexecute"

# The parameters `hl` and `gl` of a request.
Locale = Dict[str, str]


@dataclass(frozen=True)
class HttpRequest:
    method: str
    path: str
    params: Dict[str, Any]
    data: Any = None
    headers: Optional[Dict[str, str]] = None


Operation = Generator[HttpRequest, str, T]


def rpc_request(
    rpc_id: str, arguments: Any, locale: Locale, params: Optional[Dict[str, str]] = None
) -> HttpRequest:
    call = [rpc_id, json.dumps(arguments), None, "generic"]
    return HttpRequest(
        "POST",
        RPC_PATH,
        {"rpcids": rpc_id, **locale, **(params or {})},
        {"f.req": json.dumps([[call]])},
    )
