"""Request sequences shared by the synchronous and the asynchronous client.

An operation is a generator. It yields the requests it needs, gets the body of
each response back, and returns the result. A failed request is raised at the
`yield`, so an operation that has another way to get the data can catch it.

Operations never touch the network. `GooglePlayClient` drives them and does the
transfer, so paging and fallbacks behave the same in both clients.
"""

from collections.abc import Generator
from dataclasses import dataclass
from typing import Any, Dict, Optional, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class HttpRequest:
    method: str
    path: str
    params: Dict[str, Any]
    data: Any = None
    headers: Optional[Dict[str, str]] = None


Operation = Generator[HttpRequest, str, T]
