import httpx
import pytest

from tests.play import FakePlay


@pytest.fixture(autouse=True)
def block_real_http_requests(monkeypatch):
    def _blocked_sync_request(*args, **kwargs):
        raise AssertionError(
            "Real HTTP requests are forbidden in tests. Mock the request layer explicitly."
        )

    async def _blocked_async_request(*args, **kwargs):
        raise AssertionError(
            "Real HTTP requests are forbidden in tests. Mock the request layer explicitly."
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", _blocked_sync_request)
    monkeypatch.setattr(
        httpx.AsyncHTTPTransport, "handle_async_request", _blocked_async_request
    )


@pytest.fixture(params=[False, True], ids=["sync", "async"])
def play(request):
    """Runs a test once with the synchronous and once with the asynchronous methods."""
    fake = FakePlay(request.param)
    yield fake
    fake.assert_all_answers_used()
