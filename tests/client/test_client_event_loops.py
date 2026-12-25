"""One client in several event loops and threads, with real connections to a local server."""

import asyncio
import gc
import threading
import weakref
from concurrent.futures import ThreadPoolExecutor
from functools import partial

import httpx
import pytest

from google_play_scraper import GooglePlayClient, NetworkError


@pytest.fixture
def client(local_play):
    with GooglePlayClient(verify_ssl=False) as client:
        yield client


def test_each_asyncio_run_uses_and_closes_its_own_connections(client, local_play):
    for _ in range(3):
        assert asyncio.run(client.asuggest("term")) == ["term"]
        assert local_play.all_closed()
    assert local_play.connections == 3


def test_one_event_loop_uses_its_connection_again(client, local_play):
    async def run():
        return [await client.asuggest("term") for _ in range(3)]

    assert asyncio.run(run()) == [["term"]] * 3
    assert local_play.connections == 1


@pytest.mark.filterwarnings("ignore:unclosed:ResourceWarning")
def test_closed_event_loops_are_forgotten(client, local_play):
    loops = []
    for _ in range(4):
        # Unlike `asyncio.run()`, this leaves the connection open.
        loop = asyncio.new_event_loop()
        assert loop.run_until_complete(client.asuggest("term")) == ["term"]
        loop.close()
        loops.append(weakref.ref(loop))
    del loop
    assert asyncio.run(client.asuggest("term")) == ["term"]
    gc.collect()
    assert [loop() for loop in loops] == [None] * 4
    assert local_play.all_closed()


def test_a_loop_still_works_after_it_ended_its_generators(client):
    loop = asyncio.new_event_loop()
    try:
        assert loop.run_until_complete(client.asuggest("term")) == ["term"]
        loop.run_until_complete(loop.shutdown_asyncgens())
        with pytest.warns(ResourceWarning, match="shutdown_asyncgens"):
            assert loop.run_until_complete(client.asuggest("term")) == ["term"]
        loop.run_until_complete(client.aclose())
    finally:
        loop.close()


def test_event_loops_of_several_threads_share_a_client(client, local_play):
    together = threading.Barrier(4)

    async def ask():
        together.wait()
        return [
            result
            for _ in range(5)
            for result in await asyncio.gather(*[client.asuggest("term") for _ in range(3)])
        ]

    with ThreadPoolExecutor(4) as pool:
        runs = [pool.submit(asyncio.run, asyncio.wait_for(ask(), 10)) for _ in range(4)]
        assert [run.result() for run in runs] == [[["term"]] * 15] * 4
    assert local_play.all_closed()


def test_aclose_also_closes_the_connections_of_other_event_loops(client, local_play):
    connected, closed = threading.Event(), threading.Event()

    async def wait_for(event):
        while not event.is_set():
            await asyncio.sleep(0.001)

    async def other_loop():
        await client.asuggest("term")
        connected.set()
        await wait_for(closed)
        with pytest.raises(RuntimeError, match="closed"):
            await client.asuggest("term")

    async def close():
        await client.asuggest("term")
        await wait_for(connected)
        await client.aclose()

    with ThreadPoolExecutor(1) as pool:
        other = pool.submit(asyncio.run, other_loop())
        try:
            asyncio.run(close())
            # The other loop still runs, so this is not its end that closes them.
            assert local_play.connections == 2
            assert local_play.all_closed()
        finally:
            closed.set()
        other.result()


@pytest.mark.parametrize("use_async", [False, True], ids=["threads", "asyncio"])
def test_a_wait_for_a_free_connection_is_no_timeout(local_play, monkeypatch, use_async):
    # The same relation as in the real limits. With more connections than it may keep, httpx
    # opens a new one for each waiting request, and only then the whole wait counts.
    limits = httpx.Limits(max_connections=4, max_keepalive_connections=1)
    monkeypatch.setattr(httpx, "Client", partial(httpx.Client, limits=limits))
    monkeypatch.setattr(httpx, "AsyncClient", partial(httpx.AsyncClient, limits=limits))
    local_play.delay = 0.08
    client = GooglePlayClient(verify_ssl=False, timeout=0.4)
    # The last requests wait at least 0.48 s for a connection.
    calls = 4 * 7
    if use_async:
        async def ask():
            return await asyncio.gather(*[client.asuggest("term") for _ in range(calls)])
        assert asyncio.run(ask()) == [["term"]] * calls
    else:
        with client, ThreadPoolExecutor(calls) as pool:
            assert list(pool.map(client.suggest, ["term"] * calls)) == [["term"]] * calls
    assert local_play.most_at_once == 4


@pytest.mark.parametrize("use_async", [False, True], ids=["sync", "async"])
def test_a_slow_answer_is_a_timeout(local_play, use_async):
    local_play.delay = 1
    with GooglePlayClient(verify_ssl=False, timeout=0.3) as client:
        with pytest.raises(NetworkError, match="ReadTimeout"):
            asyncio.run(client.asuggest("term")) if use_async else client.suggest("term")


@pytest.mark.parametrize("use_async", [False, True], ids=["sync", "async"])
def test_a_lost_answer_is_repeated_when_asked_for(local_play, monkeypatch, use_async):
    monkeypatch.setattr("google_play_scraper.internal.request.RETRY_PAUSE", 0.001)

    def suggest(**options):
        local_play.lost_answers = 1
        with GooglePlayClient(verify_ssl=False, **options) as client:
            return asyncio.run(client.asuggest("term")) if use_async else client.suggest("term")

    with pytest.raises(NetworkError, match="RemoteProtocolError"):
        suggest()
    assert suggest(retries=1) == ["term"]
