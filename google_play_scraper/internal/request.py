import asyncio
import gzip
import io
import threading
import time
import zlib
from typing import Optional, Any, Dict

import httpx

from google_play_scraper.exceptions import (
    GooglePlayError, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
)

# No text starts with these bytes.
GZIP_MAGIC = b"\x1f\x8b"

# A sitemap file unpacks to about 8 MB. The limit keeps a small file from filling the memory.
MAX_UNPACKED_SIZE = 64 * 1024 * 1024


def _leads_to_captcha(response: httpx.Response) -> bool:
    """Tells whether a response redirects to the captcha page for blocked callers.

    Only the path counts, because Google has this page on several hosts.
    """
    if not response.has_redirect_location:
        return False
    # httpx has already rejected an invalid address as a failed request.
    return httpx.URL(response.headers["Location"]).path.startswith("/sorry/")


def _unpack(content: bytes) -> str:
    """Unpacks a file that is gzip itself, unlike a body compressed for the transfer."""
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as file:
            unpacked = file.read(MAX_UNPACKED_SIZE + 1)
    except (EOFError, OSError, zlib.error) as error:
        raise ParsingError(f"Invalid gzip file: {error}") from error
    if len(unpacked) > MAX_UNPACKED_SIZE:
        raise ParsingError(f"The gzip file unpacks to more than {MAX_UNPACKED_SIZE} bytes")
    return unpacked.decode("utf-8", "replace")


class Requester:
    BASE_URL = "https://play.google.com"

    def __init__(
            self,
            session: httpx.Client,
            throttle: Optional[float],
            default_lang: str,
            default_country: str,
            async_session: Optional[httpx.AsyncClient] = None,
    ):
        self._session = session
        self._async_session = async_session
        self._throttle_delay = 1.0 / throttle if throttle else 0
        self._throttle_lock = threading.Lock()
        # Event loops in different threads can use one client. Never held while waiting.
        self._async_state_lock = threading.Lock()
        self._async_queues: Dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}
        self._next_request_time = 0.0
        self._next_async_request_time = 0.0
        self._lang = default_lang
        self._country = default_country
        self._headers = {
            "Origin": self.BASE_URL,
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/112.0.0.0 Safari/537.36"
            ),
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
        }

    def merge_locale_params(self, params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        merged = {} if params is None else params.copy()

        # Client methods pass `hl`/`gl` through even when the caller does not override
        # them, so treat explicit None the same as an omitted value.
        if merged.get("hl") is None:
            merged["hl"] = self._lang
        if merged.get("gl") is None:
            merged["gl"] = self._country

        return merged

    def _wait_for_throttle(self):
        if self._throttle_delay <= 0:
            return
        with self._throttle_lock:
            wait = self._next_request_time - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._next_request_time = time.monotonic() + self._throttle_delay

    async def _await_for_throttle(self):
        if self._throttle_delay <= 0:
            return
        # Locked while waiting, so that a cancelled call leaves the queue and its turn goes
        # to the next one.
        async with self._async_queue():
            # Another event loop may have taken the turn in the meantime.
            while (wait := self._take_async_turn()) > 0:
                await asyncio.sleep(wait)

    def _async_queue(self) -> asyncio.Lock:
        """The lock for the running event loop, because a lock works in only one."""
        loop = asyncio.get_running_loop()
        with self._async_state_lock:
            if loop not in self._async_queues:
                # A client can outlive many event loops, for example with `asyncio.run`.
                self._async_queues = {
                    other: queue for other, queue in self._async_queues.items()
                    if not other.is_closed()
                }
                self._async_queues[loop] = asyncio.Lock()
            return self._async_queues[loop]

    def _take_async_turn(self) -> float:
        """Takes the turn if its time has come, or returns how long to wait for it."""
        with self._async_state_lock:
            now = time.monotonic()
            wait = self._next_async_request_time - now
            if wait <= 0:
                self._next_async_request_time = now + self._throttle_delay
            return wait

    def close(self) -> None:
        self._session.close()

    async def aclose(self) -> None:
        # First the part that cannot be cancelled or fail on another event loop.
        self._session.close()
        if self._async_session is not None:
            await self._async_session.aclose()

    def request(
            self,
            method: str,
            path: str,
            params: Dict[str, Any] = None,
            data: Any = None,
            headers: Optional[Dict[str, str]] = None,
            localized: bool = True,
    ) -> str:
        self._wait_for_throttle()
        arguments = self._arguments(method, path, params, data, headers, localized)
        try:
            response = self._session.request(**arguments)
        except httpx.RequestError as error:
            raise NetworkError(f"Network error: {error}") from error
        return self._body(response)

    async def arequest(
            self,
            method: str,
            path: str,
            params: Dict[str, Any] = None,
            data: Any = None,
            headers: Optional[Dict[str, str]] = None,
            localized: bool = True,
    ) -> str:
        if self._async_session is None:
            raise GooglePlayError("Async session is not configured for this Requester")

        await self._await_for_throttle()
        arguments = self._arguments(method, path, params, data, headers, localized)
        try:
            response = await self._async_session.request(**arguments)
        except httpx.RequestError as error:
            raise NetworkError(f"Network error: {error}") from error
        return self._body(response)

    def _arguments(
            self,
            method: str,
            path: str,
            params: Optional[Dict[str, Any]],
            data: Any,
            headers: Optional[Dict[str, str]],
            localized: bool,
    ) -> Dict[str, Any]:
        return {
            "method": method,
            "url": f"{self.BASE_URL}{path}",
            "params": self.merge_locale_params(params) if localized else params,
            "data": data,
            "headers": {**self._headers, **(headers or {})},
        }

    @staticmethod
    def _body(response: httpx.Response) -> str:
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            code = error.response.status_code
            if code in (429, 503) or _leads_to_captcha(error.response):
                raise QuotaExceeded("Too many requests or server unavailable.") from error
            raise HttpStatusError(code) from error
        if response.content.startswith(GZIP_MAGIC):
            return _unpack(response.content)
        return response.text

    def get(
            self,
            path: str,
            params: Dict[str, Any] = None,
            headers: Optional[Dict[str, str]] = None,
            localized: bool = True,
    ) -> str:
        return self.request("GET", path, params=params, headers=headers, localized=localized)

    async def aget(
            self,
            path: str,
            params: Dict[str, Any] = None,
            headers: Optional[Dict[str, str]] = None,
            localized: bool = True,
    ) -> str:
        return await self.arequest(
            "GET", path, params=params, headers=headers, localized=localized
        )

    def post(
            self,
            path: str,
            params: Dict[str, Any] = None,
            data: Any = None,
            headers: Optional[Dict[str, str]] = None
    ) -> str:
        return self.request("POST", path, params=params, data=data, headers=headers)

    async def apost(
            self,
            path: str,
            params: Dict[str, Any] = None,
            data: Any = None,
            headers: Optional[Dict[str, str]] = None,
    ) -> str:
        return await self.arequest("POST", path, params=params, data=data, headers=headers)
