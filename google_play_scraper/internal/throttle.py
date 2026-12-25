"""The limit for the number of requests per second."""

import asyncio
import heapq
import threading
import time
from typing import List, Optional


class Throttle:
    """Spaces the starts of requests, for all threads and event loops together."""

    def __init__(self, per_second: Optional[float]):
        self._interval = 1 / per_second if per_second else 0.0
        self._next_start = 0.0
        # The starts of cancelled calls, for others to use.
        self._free_starts: List[float] = []
        # Never held while waiting, so that one waiting thread does not hold up others.
        self._lock = threading.Lock()

    def wait(self) -> None:
        time.sleep(max(0, self._reserve() - time.monotonic()))

    async def await_start(self) -> None:
        start = self._reserve()
        try:
            await asyncio.sleep(start - time.monotonic())
        except asyncio.CancelledError:
            with self._lock:
                heapq.heappush(self._free_starts, start)
            raise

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
