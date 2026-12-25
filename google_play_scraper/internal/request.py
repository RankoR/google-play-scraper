import asyncio
import gzip
import io
import random
import ssl
import threading
import time
import zlib
from collections.abc import AsyncGenerator, Mapping
from typing import Any, Dict, Optional, Tuple

import httpx

from .arguments import is_whole
from .operation import HttpRequest
from .proxies import read_proxies
from .throttle import Throttle
from ..exceptions import HttpStatusError, NetworkError, ParsingError, QuotaExceeded

# No text starts with these bytes.
GZIP_MAGIC = b"\x1f\x8b"

# A sitemap file unpacks to about 8 MB. The limit keeps a small file from filling the memory.
MAX_UNPACKED_SIZE = 64 * 1024 * 1024

# Failures that often pass by themselves. After a rate limit or a captcha, more requests
# only make it worse.
PASSING_ERRORS = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)
PASSING_STATUS = {500, 502, 504}

# The longest pause before the first repetition, in seconds. Each further one is twice as
# long, up to the limit.
RETRY_PAUSE = 1.0
MAX_RETRY_PAUSE = 30.0

# In seconds. Python cannot wait on a connection for longer than about 24 days.
MAX_TIMEOUT = 24 * 60 * 60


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


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_certificate_error(error: Exception) -> bool:
    """Tells whether a connection failed because of a certificate, which does not pass.

    The rest of the chain is not searched: it can lead to an exception that the caller is
    handling, which has nothing to do with this request.
    """
    # The error of httpcore, which names its reason only as the context.
    cause = error.__cause__
    return cause is not None and isinstance(cause.__context__, ssl.SSLCertVerificationError)


async def _close_with_loop(session: httpx.AsyncClient) -> AsyncGenerator[None, None]:
    """Closes a session at the end of its event loop.

    A connection can only be closed in its own loop. `asyncio.run()` ends all generators
    that were started in the loop before it closes the loop, and a running loop does the
    same with a generator that nothing refers to anymore.
    """
    try:
        yield
    finally:
        await session.aclose()


class Requester:
    BASE_URL = "https://play.google.com"

    def __init__(
        self,
        *,
        proxies: Optional[Mapping[str, str]],
        throttle: Optional[float],
        verify_ssl: bool,
        timeout: float,
        retries: int,
    ):
        if not isinstance(verify_ssl, bool):
            raise ValueError("verify_ssl must be True or False")
        if throttle is not None and not (is_number(throttle) and throttle >= 0):
            raise ValueError(
                "throttle_requests_per_second must be a positive number, or 0 or None for no limit"
            )
        if not (is_number(timeout) and 0 < timeout <= MAX_TIMEOUT):
            raise ValueError("timeout must be a positive number of seconds, at most a day")
        if not (is_whole(retries) and retries >= 0):
            raise ValueError("retries must be 0 or a positive whole number")
        self._retries = retries
        self._throttle = Throttle(throttle)
        proxy = read_proxies(proxies)
        # One context for all sessions, because loading the certificates takes most of the
        # time of a new client. It also follows `SSL_CERT_FILE` and `SSL_CERT_DIR`.
        context = httpx.create_ssl_context(verify=verify_ssl)
        if proxy is not None and proxy.url.scheme == "https":
            proxy.ssl_context = context
        self._session_options: Dict[str, Any] = {
            "verify": context,
            # A given proxy replaces those of the environment, and `NO_PROXY` too.
            "proxy": proxy,
            # To wait for a free connection is no failure of the network.
            "timeout": httpx.Timeout(timeout, pool=None),
        }
        self._session = httpx.Client(**self._session_options)
        self._async_sessions: Dict[
            asyncio.AbstractEventLoop, Tuple[httpx.AsyncClient, AsyncGenerator[None, None]]
        ] = {}
        self._async_closed = False
        self._lock = threading.Lock()
        self._headers = {
            "Origin": self.BASE_URL,
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/112.0.0.0 Safari/537.36"
            ),
            "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8",
        }

    async def _async_session(self) -> httpx.AsyncClient:
        """Returns the session of the running event loop.

        A connection works only in the loop that opened it, and `asyncio.run()` makes a new
        loop for each call.
        """
        loop = asyncio.get_running_loop()
        with self._lock:
            if self._async_closed:
                raise RuntimeError("Cannot send a request, as the client has been closed.")
            if loop in self._async_sessions:
                session, _ = self._async_sessions[loop]
                if not session.is_closed:
                    return session
            for other in [other for other in self._async_sessions if other.is_closed()]:
                del self._async_sessions[other]
            session = httpx.AsyncClient(**self._session_options)
            closing = _close_with_loop(session)
            self._async_sessions[loop] = session, closing
        # Starts the generator, which waits for nothing here.
        await anext(closing)
        return session

    def close(self) -> None:
        self._session.close()

    async def aclose(self) -> None:
        # First the part that cannot be cancelled.
        self._session.close()
        with self._lock:
            self._async_closed = True
            sessions, self._async_sessions = self._async_sessions, {}
        _, closing = sessions.pop(asyncio.get_running_loop(), (None, None))
        # Without a reference to them, the other loops close their own sessions.
        sessions.clear()
        if closing is not None:
            await closing.aclose()

    def send(self, request: HttpRequest) -> str:
        """Returns the body of the answer."""
        attempt = 0
        while True:
            self._throttle.wait()
            try:
                return self._body(self._session.request(**self._arguments(request)))
            except (httpx.RequestError, HttpStatusError) as error:
                pause = self._pause_after(error, attempt)
            time.sleep(pause)
            attempt += 1

    async def asend(self, request: HttpRequest) -> str:
        session = await self._async_session()
        attempt = 0
        while True:
            await self._throttle.await_start()
            try:
                return self._body(await session.request(**self._arguments(request)))
            except (httpx.RequestError, HttpStatusError) as error:
                pause = self._pause_after(error, attempt)
            await asyncio.sleep(pause)
            attempt += 1

    def _pause_after(self, error: Exception, attempt: int) -> float:
        """Returns the time until the next attempt, or raises the error of the last one."""
        if isinstance(error, HttpStatusError):
            passing = error.status_code in PASSING_STATUS
        else:
            passing = isinstance(error, PASSING_ERRORS) and not _is_certificate_error(error)
        if passing and attempt < self._retries:
            longest = min(RETRY_PAUSE * 2 ** min(attempt, 10), MAX_RETRY_PAUSE)
            return longest * random.uniform(0.5, 1)
        if isinstance(error, HttpStatusError):
            raise error
        # Some errors of httpx have no text.
        text = f"{type(error).__name__}: {error}".removesuffix(": ")
        raise NetworkError(f"Network error: {text}") from error

    def _arguments(self, request: HttpRequest) -> Dict[str, Any]:
        return {
            "method": request.method,
            "url": f"{self.BASE_URL}{request.path}",
            "params": request.params,
            "data": request.data,
            "headers": self._headers,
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
