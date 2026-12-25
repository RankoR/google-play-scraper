"""A scripted Google Play for tests of whole client calls."""

import asyncio
import json
from dataclasses import dataclass
from typing import Any, Mapping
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
    headers: Mapping[str, str]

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

    The client is a real one. Its requests arrive here in place of the network, because
    the fixture `fake_network` replaces the last step of the transports of `httpx`.
    """

    # All of the running test.
    instances: list["FakePlay"] = []

    def __init__(self, use_async: bool, **client_options: Any):
        self.use_async = use_async
        self.requests: list[SentRequest] = []
        self._answers: list[Any] = []
        self._responder = None
        # Loading the certificates takes longer than a whole test and is not needed here.
        self.client = GooglePlayClient(**{"verify_ssl": False, **client_options})
        self.instances.append(self)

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

    @classmethod
    def handle(cls, transport: Any, request: httpx.Request) -> httpx.Response:
        """Answers a request that a client sends through a transport of `httpx`."""
        for play in cls.instances:
            if play._owns(transport):
                return play._answer(request)
        raise AssertionError("Real HTTP requests are forbidden in tests. Use FakePlay.")

    def _owns(self, transport: Any) -> bool:
        requester = self.client._requester
        sessions = [session for session, _ in list(requester._async_sessions.values())]
        return any(
            transport is used
            for session in [requester._session, *sessions]
            for used in [session._transport, *session._mounts.values()]
        )

    def _answer(self, request: httpx.Request) -> httpx.Response:
        assert request.url.copy_with(path="/", query=None) == "https://play.google.com/"
        sent = SentRequest(
            request.method,
            request.url.path,
            dict(request.url.params),
            request.content,
            request.headers,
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
