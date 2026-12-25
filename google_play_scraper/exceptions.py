class GooglePlayError(Exception):
    """Base exception for the library."""


class AppNotFound(GooglePlayError):
    """Raised when Google Play has no such application.

    Google Play gives the same answer for an ID that never existed, for a removed
    application, and for one that is blocked in the requested country. Try another
    country before treating the application as gone.
    """


class ReviewNotFound(GooglePlayError):
    """Raised when an application has no review with the given ID."""


class QuotaExceeded(GooglePlayError):
    """Raised when Google blocks the request: HTTP status 429 or 503, or a captcha."""


class NetworkError(GooglePlayError):
    """Raised when the connection fails or times out."""


class HttpStatusError(GooglePlayError):
    """Raised for any other HTTP status than success, with the number in `status_code`."""

    def __init__(self, status_code: int):
        super().__init__(status_code)
        self.status_code = status_code

    def __str__(self) -> str:
        return f"HTTP Error {self.status_code}"


class RpcError(GooglePlayError):
    """Raised when Google Play rejects a call that arrived with HTTP status 200.

    `code` follows the numbers of gRPC, but not strictly: 5 (not found) is also the
    answer to an invalid page token. It does not prove that an application is missing.
    """

    _NAMES = {
        3: "invalid argument",
        5: "not found",
        7: "permission denied",
        13: "internal",
        16: "unauthenticated",
    }

    def __init__(self, operation: str, code: int):
        super().__init__(operation, code)
        self.operation = operation
        self.code = code

    def __str__(self) -> str:
        name = f" ({self._NAMES[self.code]})" if self.code in self._NAMES else ""
        return f"{self.operation} request rejected with RPC status {self.code}{name}"


class ParsingError(GooglePlayError):
    """Raised when the scraper fails to parse the Google Play response."""
