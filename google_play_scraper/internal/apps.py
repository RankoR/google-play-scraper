"""Details of any number of applications."""

import logging
from collections.abc import Generator
from typing import Any, Iterable, List, Optional, Union

from .arguments import check_app_id
from .details import app_page_request, apps_request, parse_app_page, parse_apps
from .operation import ENDPOINT_FAILURES, HttpRequest, Locale, Operation
from ..exceptions import (
    AppNotFound, GooglePlayError, HttpStatusError, NetworkError, QuotaExceeded,
)
from ..models import AppDetails

logger = logging.getLogger(__name__)

AppResult = Union[AppDetails, GooglePlayError]

# Google accepts far more. This keeps an answer at a moderate size.
BATCH_SIZE = 50

# HTTP errors in a row after which the operation gives up. Every application can
# have a page of its own, so a client that Google blocks would otherwise send one
# more request for each of them.
MAX_REFUSALS = 3


def fetch_app(app_id: str, locale: Locale) -> Operation[AppDetails]:
    (result,) = yield from fetch_apps([app_id], locale)
    if isinstance(result, GooglePlayError):
        raise result
    return result


def fetch_apps(app_ids: Iterable[str], locale: Locale) -> Operation[List[AppResult]]:
    """Returns the details or the error of each application, in the given order.

    Every failure is a part of the result, so finished applications are never lost.
    """
    if isinstance(app_ids, str):
        raise TypeError("app_ids must be a list of IDs, not one ID")
    app_ids = [check_app_id(app_id) for app_id in app_ids]
    results: List[Optional[AppResult]] = [None] * len(app_ids)
    sender = _Sender()
    try:
        for start in range(0, len(app_ids), BATCH_SIZE):
            batch = app_ids[start:start + BATCH_SIZE]
            answers = yield from _fetch_batch(batch, sender, locale)
            for index, answer in enumerate(answers, start):
                results[index] = answer or (
                    yield from _fetch_page(app_ids[index], sender, locale)
                )
    except _GiveUp as stop:
        return [result or stop.reason for result in results]
    return results


def _fetch_batch(
    app_ids: List[str], sender: "_Sender", locale: Locale
) -> Operation[List[Optional[AppResult]]]:
    """Returns `None` for each application whose page may still give the details."""
    try:
        body = yield from sender.send(apps_request(app_ids, locale))
        answers = parse_apps(body, app_ids)
    except ENDPOINT_FAILURES as error:
        logger.warning("app: falling back to %d pages: %s", len(app_ids), error)
        return [None] * len(app_ids)
    for index, answer in enumerate(answers):
        if isinstance(answer, ENDPOINT_FAILURES):
            logger.warning("app: falling back to the page of %s: %s", app_ids[index], answer)
            answers[index] = None
    return answers


def _fetch_page(app_id: str, sender: "_Sender", locale: Locale) -> Operation[AppResult]:
    try:
        body = yield from sender.send(app_page_request(app_id, locale), answers={404})
        return parse_app_page(body, app_id)
    except HttpStatusError as error:
        if error.status_code == 404:
            return AppNotFound(f"App not found: {app_id}")
        return error
    except GooglePlayError as error:
        return error


class _GiveUp(Exception):
    """Ends the operation, because further requests make no sense."""

    def __init__(self, reason: GooglePlayError):
        super().__init__(reason)
        self.reason = reason


class _Sender:
    def __init__(self) -> None:
        self._refusals = 0

    def send(
        self, request: HttpRequest, answers: Iterable[int] = ()
    ) -> Generator[HttpRequest, str, Any]:
        """Sends a request. A status in `answers` is an ordinary answer, no refusal."""
        try:
            body = yield request
        except (QuotaExceeded, NetworkError) as error:
            raise _GiveUp(error) from error
        except HttpStatusError as error:
            self._refusals = 0 if error.status_code in answers else self._refusals + 1
            if self._refusals == MAX_REFUSALS:
                raise _GiveUp(error) from error
            raise
        self._refusals = 0
        return body
