"""The limit for the number of requests per second."""

import asyncio
import heapq
import threading
import time
from typing import List, Optional

# In seconds. A call that is late by no more than this keeps its turn, because short delays are
# ordinary in an event loop. At a limit above 50 per second, a few calls can start together.
ORDINARY_DELAY = 0.02


class Throttle:
    """Spaces the starts of requests, for all threads and event loops together."""

    def __init__(self, per_second: Optional[float]):
        self._interval = 1 / per_second if per_second else 0.0
        self._next_start = 0.0
        # When the last call started that was late.
        self._last_late_start = 0.0
        # The starts of cancelled calls, for others to use.
        self._free_starts: List[float] = []
        # Never held while waiting, so that one waiting thread does not hold up others.
        self._lock = threading.Lock()

    def wait(self) -> None:
        started = False
        while not started:
            start = self._reserve()
            time.sleep(max(0, start - time.monotonic()))
            started = self._start(start)

    async def await_start(self) -> None:
        started = False
        while not started:
            start = self._reserve()
            try:
                await asyncio.sleep(start - time.monotonic())
            except asyncio.CancelledError:
                with self._lock:
                    heapq.heappush(self._free_starts, start)
                raise
            started = self._start(start)

    def _reserve(self) -> float:
        with self._lock:
            now = time.monotonic()
            while self._free_starts:
                start = heapq.heappop(self._free_starts)
                if start >= now:
                    return start
            start = max(now, self._next_start)
            self._next_start = start + self._interval
            return start

    def _start(self, planned: float) -> bool:
        """Returns False when the call has to take a new turn.

        While something blocks the event loop, for example a synchronous call, the turns of
        many calls can pass. Of the late calls only one starts in each interval, or all would
        start at once.
        """
        with self._lock:
            now = time.monotonic()
            if now - planned > max(self._interval, ORDINARY_DELAY):
                if now - self._last_late_start < self._interval:
                    return False
                self._last_late_start = now
            return True
