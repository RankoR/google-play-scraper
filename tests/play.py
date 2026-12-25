"""A scripted Google Play for tests of whole client calls."""

import asyncio
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs

import httpx

from google_play_scraper import GooglePlayClient


@dataclass(frozen=True)
class RpcCall:
    rpc_id: str
    arguments: Any
    tag: str


@dataclass(frozen=True)
class SentRequest:
    method: str
    path: str
    params: dict[str, str]
    body: bytes

    @property
    def calls(self) -> list[RpcCall]:
        """The calls inside a batchexecute request."""
        form = parse_qs(self.body.decode(), strict_parsing=True)
        (rows,) = json.loads(form["f.req"][0])
        return [RpcCall(row[0], json.loads(row[1]), row[3]) for row in rows]


class FakePlay:
    """A client whose requests get scripted answers, one after the other.

    An answer is a body (`str` or `bytes`), an HTTP status (`int`), a whole
    `httpx.Response`, or an exception to raise in place of an answer.
    `respond_with` takes a function instead, for answers that depend on the request.
    """

    def __init__(self, use_async: bool, **client_options: Any):
        self.use_async = use_async
        self.requests: list[SentRequest] = []
        self._answers: list[Any] = []
        self._responder = None
        # Loading the certificates takes longer than a whole test and is not needed here.
        self.client = GooglePlayClient(**{"verify_ssl": False, **client_options})
        transport = httpx.MockTransport(self._handle)
        self.client._requester._session = httpx.Client(transport=transport)
        self.client._requester._async_session = httpx.AsyncClient(transport=transport)

    def answer(self, *answers: Any) -> "FakePlay":
        self._answers.extend(answers)
        return self

    def respond_with(self, responder: Any) -> "FakePlay":
        self._responder = responder
        return self

    def __getattr__(self, name: str) -> Any:
        """`play.app(...)` calls `app` or its asynchronous twin `aapp`."""
        method = getattr(self.client, f"a{name}" if self.use_async else name)

        def call(*args: Any, **kwargs: Any) -> Any:
            result = method(*args, **kwargs)
            return asyncio.run(result) if self.use_async else result

        return call

    def assert_all_answers_used(self) -> None:
        assert not self._answers, f"unused scripted answers: {len(self._answers)}"

    def _handle(self, request: httpx.Request) -> httpx.Response:
        sent = SentRequest(
            request.method, request.url.path, dict(request.url.params), request.content
        )
        self.requests.append(sent)
        if self._responder:
            answer = self._responder(sent)
        else:
            assert self._answers, f"unexpected request: {sent}"
            answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if isinstance(answer, httpx.Response):
            # A copy, because the client consumes a response and a test may run twice.
            return httpx.Response(
                answer.status_code, headers=answer.headers, content=answer.content
            )
        if isinstance(answer, int):
            return httpx.Response(answer)
        return httpx.Response(200, content=answer)
