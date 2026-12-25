"""Closing a client and its connections."""

import asyncio

import httpx
import pytest

from google_play_scraper import GooglePlayClient
from tests.fixtures import suggestions_rpc
from tests.play import FakePlay


@pytest.fixture
def client():
    fake = FakePlay(use_async=False)
    fake.respond_with(lambda _: suggestions_rpc("term"))
    return fake.client


def assert_works(client):
    assert client.suggest("term") == ["term"]


def assert_closed(client):
    with pytest.raises(RuntimeError, match="closed"):
        client.suggest("term")


async def assert_works_async(client):
    assert await client.asuggest("term") == ["term"]


async def assert_closed_async(client):
    with pytest.raises(RuntimeError, match="closed"):
        await client.asuggest("term")


def test_close_leaves_the_asynchronous_methods_working(client):
    assert_works(client)
    client.close()
    client.close()
    assert_closed(client)
    asyncio.run(assert_works_async(client))


def test_aclose_ends_both_kinds_of_methods(client):
    async def run():
        assert_works(client)
        await assert_works_async(client)
        await client.aclose()
        await client.aclose()
        await assert_closed_async(client)

    asyncio.run(run())
    assert_closed(client)
    asyncio.run(assert_closed_async(client))


def test_the_two_ways_to_close_can_be_combined(client):
    client.close()
    # No asynchronous method was in use before.
    asyncio.run(client.aclose())
    client.close()
    assert_closed(client)
    asyncio.run(assert_closed_async(client))


def test_aclose_closes_the_synchronous_session_even_if_the_other_one_fails(client, monkeypatch):
    async def fail(_):
        raise RuntimeError("Event loop is closed")

    async def run():
        await assert_works_async(client)
        monkeypatch.setattr(httpx.AsyncClient, "aclose", fail)
        with pytest.raises(RuntimeError, match="Event loop is closed"):
            await client.aclose()

    asyncio.run(run())
    assert_closed(client)


def test_with_closes_the_client_also_after_an_error(client):
    with pytest.raises(KeyError):
        with client as entered:
            assert entered is client
            assert_works(client)
            raise KeyError
    assert_closed(client)
    asyncio.run(assert_works_async(client))


def test_async_with_closes_the_client_also_after_an_error(client):
    async def run():
        async with client as entered:
            assert entered is client
            await assert_works_async(client)
            raise KeyError

    with pytest.raises(KeyError):
        asyncio.run(run())
    assert_closed(client)
    asyncio.run(assert_closed_async(client))


@pytest.mark.parametrize("through", ["nothing", "a proxy"])
def test_closing_ends_the_connections(local_play, through):
    proxies = {"https": f"http://127.0.0.1:{local_play.proxy.port}"} if through == "a proxy" else {}
    client = GooglePlayClient(verify_ssl=False, proxies=proxies)

    async def run():
        assert_works(client)
        await assert_works_async(client)
        assert local_play.open_connections == 2
        client.close()
        await assert_works_async(client)
        assert local_play.open_connections == 1
        await client.aclose()
        assert local_play.all_closed()

    asyncio.run(run())
    assert local_play.connections == 2
