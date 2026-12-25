"""The limit for the requests of a client per second."""

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.fixtures import suggestions_rpc
from tests.play import FakePlay


class Clock:
    """Notes when requests arrive at a client that sends at most 20 in a second."""

    def __init__(self, use_async=False, **options):
        self.play = FakePlay(use_async, **{"throttle_requests_per_second": 20, **options})
        self.play.respond_with(self._respond)
        self.client = self.play.client
        self.times = []
        self.start = time.monotonic()

    def _respond(self, _):
        self.times.append(time.monotonic() - self.start)
        return suggestions_rpc("term")

    def assert_throttled(self, count):
        # Counted from the start, because a request that is late shortens the next gap. A
        # bit less than 1/20 s, because the clocks have different resolutions.
        assert len(self.times) == count
        assert all(
            moment > number * 0.05 - 0.005 for number, moment in enumerate(sorted(self.times))
        )


@pytest.mark.parametrize("use_async", [False, True], ids=["sync", "async"])
def test_one_request_after_the_other_is_throttled(use_async):
    clock = Clock()

    async def ask():
        for _ in range(3):
            await clock.client.asuggest("term")

    if use_async:
        asyncio.run(ask())
    else:
        for _ in range(3):
            clock.client.suggest("term")
    clock.assert_throttled(3)


def test_all_parallel_requests_share_the_limit():
    clock = Clock()
    together = threading.Barrier(4)

    def ask():
        together.wait()
        clock.client.suggest("term")

    async def ask_in_parallel():
        together.wait()
        await asyncio.gather(*[clock.client.asuggest("term") for _ in range(3)])

    with ThreadPoolExecutor(4) as pool:
        calls = [pool.submit(ask) for _ in range(2)]
        calls += [pool.submit(asyncio.run, ask_in_parallel()) for _ in range(2)]
        for call in calls:
            call.result()
    clock.assert_throttled(2 + 2 * 3)


def test_unused_time_does_not_add_up_to_a_burst():
    clock = Clock()
    clock.client.suggest("term")
    time.sleep(0.2)
    clock.times.clear()
    clock.start = time.monotonic()
    for _ in range(3):
        clock.client.suggest("term")
    clock.assert_throttled(3)


def test_cancelled_calls_do_not_delay_later_ones():
    clock = Clock()

    async def ask():
        calls = [asyncio.create_task(clock.client.asuggest("term")) for _ in range(40)]
        await calls[0]
        kept = calls.pop()
        for call in calls:
            call.cancel()
        await asyncio.gather(*calls, return_exceptions=True)
        await asyncio.gather(*[clock.client.asuggest("term") for _ in range(4)])
        # The turns of the cancelled calls are free for others, but that of this one is not.
        assert not kept.done()
        kept.cancel()

    asyncio.run(ask())
    clock.assert_throttled(1 + 4)
    # The 39 other calls would take almost 2 s.
    assert max(clock.times) < 1


@pytest.mark.parametrize("per_second", [None, 0, 0.0])
def test_no_limit_is_the_default(play, per_second):
    clock = Clock(play.use_async, throttle_requests_per_second=per_second)
    for _ in range(5):
        assert clock.play.suggest("term") == ["term"]
    assert max(clock.times) < 1
