import os
import ssl

import httpcore
import httpx
import pytest
import trustme

from tests.play import FakePlay
from tests.servers import LocalPlay

HANDLE_REQUEST = httpx.HTTPTransport.handle_request
HANDLE_ASYNC_REQUEST = httpx.AsyncHTTPTransport.handle_async_request


@pytest.fixture(autouse=True)
def fake_network(monkeypatch):
    """Gives the requests of a `FakePlay` to it, and refuses all others."""

    def handle(transport, request):
        return FakePlay.handle(transport, request)

    async def handle_async(transport, request):
        return FakePlay.handle(transport, request)

    monkeypatch.setattr(FakePlay, "instances", [])
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle_async)


@pytest.fixture(params=[False, True], ids=["sync", "async"])
def play(request):
    """Runs a test once with the synchronous and once with the asynchronous methods."""
    fake = FakePlay(request.param)
    yield fake
    fake.assert_all_answers_used()


@pytest.fixture(scope="session")
def authority():
    """A certificate authority that nobody trusts, unless a test says so."""
    return trustme.CA()


@pytest.fixture
def local_play(fake_network, monkeypatch, authority):
    """Allows real connections, but only to servers on this computer.

    A connection to Google Play leads to the local one.
    """
    for name in list(os.environ):
        if name.lower().endswith("_proxy") or name in ("SSL_CERT_FILE", "SSL_CERT_DIR"):
            monkeypatch.delenv(name)
    certificate = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    authority.issue_cert("play.google.com", "127.0.0.1").configure_cert(certificate)
    with LocalPlay(certificate) as server:

        def route(host, port):
            if (host, port) == ("play.google.com", 443):
                server.direct_connections += 1
                return "127.0.0.1", server.port
            assert host == "127.0.0.1", f"a connection to {host}"
            return host, port

        for backend in (httpcore.SyncBackend, httpcore.AnyIOBackend):
            monkeypatch.setattr(backend, "connect_tcp", redirected(backend.connect_tcp, route))
        monkeypatch.setattr(httpx.HTTPTransport, "handle_request", HANDLE_REQUEST)
        monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", HANDLE_ASYNC_REQUEST)
        yield server


def redirected(connect_tcp, route):
    def connect(backend, host, port, **options):
        return connect_tcp(backend, *route(host, port), **options)

    return connect
