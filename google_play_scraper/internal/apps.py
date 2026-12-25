"""Details of any number of applications."""

import logging
from typing import Dict, Iterable, List, Optional, Union

from .arguments import check_app_id
from .details import app_page_request, apps_request, parse_app_page, parse_apps
from .operation import ENDPOINT_FAILURES, Locale, Operation
from ..exceptions import (
    AppNotFound, GooglePlayError, HttpStatusError, NetworkError, ParsingError, QuotaExceeded,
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

# Pages without readable data in a row after which the operation gives up. Google then
# changed the format, or sends something else in place of the pages.
MAX_UNREADABLE_PAGES = 10


def fetch_app(app_id: str, locale: Locale) -> Operation[AppDetails]:
    check_app_id(app_id)
    try:
        (answer,) = parse_apps((yield apps_request([app_id], locale)), [app_id])
        if isinstance(answer, GooglePlayError):
            raise answer
        return answer
    except ENDPOINT_FAILURES as error:
        logger.warning("app: falling back to the page of %s: %s", app_id, error)
    return (yield from _fetch_page(app_id, locale))


def fetch_apps(app_ids: Iterable[str], locale: Locale) -> Operation[List[AppResult]]:
    """Returns the details or the error of each application, in the given order.

    Every failure is a part of the result, so finished applications are never lost. The
    pages come after all batches, because a failed page can end the operation.
    """
    if isinstance(app_ids, str):
        raise TypeError("app_ids must be a list of IDs, not one ID")
    app_ids = [check_app_id(app_id) for app_id in app_ids]
    results: Dict[int, AppResult] = {}
    limits = _Limits()
    try:
        for start in range(0, len(app_ids), BATCH_SIZE):
            if limits.refusals == MAX_REFUSALS - 1:
                # Another refused batch would end the operation, although Google may refuse
                # only this call. A page tells.
                index = next(index for index in range(start) if index not in results)
                results[index] = yield from _try_page(app_ids[index], limits, locale)
            batch = app_ids[start:start + BATCH_SIZE]
            for index, answer in (yield from _try_batch(batch, limits, locale)).items():
                results[start + index] = answer
        for index, app_id in enumerate(app_ids):
            if index not in results:
                results[index] = yield from _try_page(app_id, limits, locale)
    except _GiveUp as stop:
        for index in range(len(app_ids)):
            results.setdefault(index, stop.reason)
    return [results[index] for index in range(len(app_ids))]


def _fetch_page(app_id: str, locale: Locale) -> Operation[AppDetails]:
    try:
        html = yield app_page_request(app_id, locale)
    except HttpStatusError as error:
        if error.status_code == 404:
            raise AppNotFound(f"App not found: {app_id}") from error
        raise
    return parse_app_page(html, app_id)


def _try_batch(
    app_ids: List[str], limits: "_Limits", locale: Locale
) -> Operation[Dict[int, AppResult]]:
    """Leaves out each application whose page may still give the details."""
    try:
        answers = parse_apps((yield apps_request(app_ids, locale)), app_ids)
    except GooglePlayError as error:
        limits.count_request(_release(error))
        logger.warning("app: falling back to %d pages: %s", len(app_ids), error)
        return {}
    limits.count_request(None)
    results: Dict[int, AppResult] = {}
    for index, answer in enumerate(answers):
        _release(answer)
        if isinstance(answer, ENDPOINT_FAILURES):
            logger.warning("app: falling back to the page of %s: %s", app_ids[index], answer)
        else:
            results[index] = answer
    return results


def _try_page(app_id: str, limits: "_Limits", locale: Locale) -> Operation[AppResult]:
    result: AppResult
    try:
        result = yield from _fetch_page(app_id, locale)
    except GooglePlayError as error:
        result = _release(error)
    limits.count_page(result)
    return result


def _release(result: AppResult) -> AppResult:
    """Drops what would keep a page or an answer in memory for as long as an error."""
    if isinstance(result, GooglePlayError):
        result.__traceback__ = result.__cause__ = result.__context__ = None
    return result


class _GiveUp(Exception):
    """Ends the operation, because further requests make no sense."""

    def __init__(self, reason: GooglePlayError):
        super().__init__(reason)
        self.reason = reason


class _Limits:
    """Counts the failures in a row."""

    def __init__(self) -> None:
        self.refusals = 0
        self.unreadable_pages = 0

    def count_request(self, result: Optional[AppResult]) -> None:
        if isinstance(result, (QuotaExceeded, NetworkError)):
            raise _GiveUp(result)
        if not isinstance(result, HttpStatusError):
            self.refusals = 0
            return
        self.refusals += 1
        if self.refusals == MAX_REFUSALS:
            raise _GiveUp(result)

    def count_page(self, result: AppResult) -> None:
        self.count_request(result)
        if isinstance(result, (AppDetails, AppNotFound)):
            self.unreadable_pages = 0
        elif isinstance(result, ParsingError):
            self.unreadable_pages += 1
            if self.unreadable_pages == MAX_UNREADABLE_PAGES:
                raise _GiveUp(result)
