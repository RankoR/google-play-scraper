import asyncio
import time
from typing import Optional, Any, Dict

import httpx

from google_play_scraper.exceptions import (
    GooglePlayError, HttpStatusError, NetworkError, QuotaExceeded,
)


def _leads_to_captcha(response: httpx.Response) -> bool:
    """Tells whether a response redirects to the captcha page for blocked callers.

    Only the path counts, because Google has this page on several hosts.
    """
    if not response.has_redirect_location:
        return False
    try:
        return httpx.URL(response.headers["Location"]).path.startswith("/sorry/")
    except httpx.InvalidURL:
        return False


class Requester:
    BASE_URL = "https://play.google.com"

    def __init__(
            self,
            session: httpx.Client,
            throttle: Optional[int],
            default_lang: str,
            default_country: str,
            async_session: Optional[httpx.AsyncClient] = None,
    ):
        self._session = session
        self._async_session = async_session
        self._throttle_delay = 1.0 / throttle if throttle else 0
        self._last_request_time = 0.0
        self._last_async_request_time = 0.0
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
        if self._throttle_delay > 0:
            elapsed = time.time() - self._last_request_time
            if elapsed < self._throttle_delay:
                time.sleep(self._throttle_delay - elapsed)
        self._last_request_time = time.time()

    async def _await_for_throttle(self):
        if self._throttle_delay > 0:
            now = asyncio.get_event_loop().time()
            elapsed = now - self._last_async_request_time
            if elapsed < self._throttle_delay:
                await asyncio.sleep(self._throttle_delay - elapsed)
        self._last_async_request_time = asyncio.get_event_loop().time()

    def request(
            self,
            method: str,
            path: str,
            params: Dict[str, Any] = None,
            data: Any = None,
            headers: Optional[Dict[str, str]] = None
    ) -> str:
        self._wait_for_throttle()
        arguments = self._arguments(method, path, params, data, headers)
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
    ) -> str:
        if self._async_session is None:
            raise GooglePlayError("Async session is not configured for this Requester")

        await self._await_for_throttle()
        arguments = self._arguments(method, path, params, data, headers)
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
    ) -> Dict[str, Any]:
        return {
            "method": method,
            "url": f"{self.BASE_URL}{path}",
            "params": self.merge_locale_params(params),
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
        return response.text

    def get(
            self,
            path: str,
            params: Dict[str, Any] = None,
            headers: Optional[Dict[str, str]] = None
    ) -> str:
        return self.request("GET", path, params=params, headers=headers)

    async def aget(
            self,
            path: str,
            params: Dict[str, Any] = None,
            headers: Optional[Dict[str, str]] = None,
    ) -> str:
        return await self.arequest("GET", path, params=params, headers=headers)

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
