"""Closing a client and its connections."""

import asyncio

import pytest

from google_play_scraper import GooglePlayClient
from tests.fixtures import suggestions_rpc
from tests.play import FakePlay


@pytest.fixture
def client():
    fake = FakePlay(use_async=False)
    fake.respond_with(lambda _: suggestions_rpc("term"))
    return fake.client


def closed(client):
    """Whether the synchronous and the asynchronous session are closed."""
    requester = client._requester
    return requester._session.is_closed, requester._async_session.is_closed


def test_close_leaves_the_asynchronous_methods_working(client):
    client.suggest("term")
    client.close()
    client.close()
    assert closed(client) == (True, False)
    with pytest.raises(RuntimeError):
        client.suggest("term")
    assert asyncio.run(client.asuggest("term")) == ["term"]


def test_aclose_closes_both_sessions(client):
    async def run():
        client.suggest("term")
        await client.asuggest("term")
        await client.aclose()
        await client.aclose()
        assert closed(client) == (True, True)
        with pytest.raises(RuntimeError):
            await client.asuggest("term")

    asyncio.run(run())
    with pytest.raises(RuntimeError):
        client.suggest("term")


def test_the_two_ways_to_close_can_be_combined(client):
    client.close()
    asyncio.run(client.aclose())
    client.close()
    assert closed(client) == (True, True)


def test_aclose_closes_the_synchronous_session_even_if_the_other_one_fails(client, monkeypatch):
    async def fail():
        raise RuntimeError("Event loop is closed")

    monkeypatch.setattr(client._requester._async_session, "aclose", fail)
    with pytest.raises(RuntimeError):
        asyncio.run(client.aclose())
    assert closed(client) == (True, False)


def test_with_closes_the_client_also_after_an_error(client):
    with pytest.raises(KeyError):
        with client as entered:
            assert entered is client
            assert client.suggest("term") == ["term"]
            raise KeyError
    assert closed(client) == (True, False)


def test_async_with_closes_the_client_also_after_an_error(client):
    async def run():
        async with client as entered:
            assert entered is client
            assert await client.asuggest("term") == ["term"]
            raise KeyError

    with pytest.raises(KeyError):
        asyncio.run(run())
    assert closed(client) == (True, True)


def test_a_client_closes_the_sessions_that_it_creates():
    client = GooglePlayClient(verify_ssl=False, proxies={"https": "http://localhost:8001"})
    asyncio.run(client.aclose())
    assert client._session.is_closed
    assert client._async_session.is_closed
