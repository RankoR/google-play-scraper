"""One review by its ID, and its earlier versions."""

import logging
from typing import Any, List, Optional

from .arguments import check_app_id, check_text
from .empty import lacks_review
from .extractor import at, extract_from_spec, items
from .operation import HttpRequest, Locale, Operation, rpc_request
from .parser import parse_rpc_response
from .reviews import REVIEW_SPECS, read_answers, read_review
from ..exceptions import GooglePlayError, ParsingError, ReviewNotFound, RpcError
from ..models import Review, ReviewVersion

logger = logging.getLogger(__name__)

# The RPC status for a malformed ID, for one of another application, and for an unknown
# application.
NO_SUCH_REVIEW = 3
# The RPC status of the history call for some reviews that have only one version.
NO_HISTORY = 13

# The modes of the call, each with its page size. Google needs the size of a history but
# sends longer ones in one answer too.
SINGLE = [2, None, [1]]
HISTORY = [4, None, [20]]


def fetch_review(app_id: str, review_id: str, locale: Locale) -> Operation[Review]:
    check_app_id(app_id)
    check_text("review_id", review_id)
    return parse_review((yield review_request(SINGLE, app_id, review_id, locale)), review_id)


def fetch_review_history(
    app_id: str, review_id: str, locale: Locale
) -> Operation[List[ReviewVersion]]:
    check_app_id(app_id)
    check_text("review_id", review_id)
    versions: List[ReviewVersion] = []
    failure: GooglePlayError = ParsingError(
        "Unexpected review_history response: no versions of an edited review"
    )
    body = yield review_request(HISTORY, app_id, review_id, locale)
    try:
        versions = parse_review_history(body, review_id)
    except RpcError as error:
        if error.code != NO_HISTORY:
            raise
        failure = error
    if versions and versions[0].date is not None:
        return versions
    # The review itself fills the gap: Google sends some histories without dates, and has
    # none for some reviews that were never edited.
    body = yield review_request(SINGLE, app_id, review_id, locale)
    if versions:
        try:
            versions[0].date = parse_review(body, review_id).date
        except GooglePlayError as error:
            logger.warning("review_history: the current version stays without a date: %s", error)
        return versions
    review = parse_review(body, review_id)
    if review.edited:
        raise failure
    return [ReviewVersion(**review.model_dump())]


def review_request(mode: List[Any], app_id: str, review_id: str, locale: Locale) -> HttpRequest:
    return rpc_request("oCPfdb", [None, mode, [app_id, 7], review_id], locale)


def parse_review(body: str, review_id: str) -> Review:
    rows = parse_rows(body, "review", review_id)
    if not rows:
        raise ReviewNotFound(f"Review not found: {review_id}")
    review = read_review(rows[0])
    if review is None or review.id != review_id:
        raise ParsingError("Unexpected review response: no such review in it")
    return review


def parse_review_history(body: str, review_id: str) -> List[ReviewVersion]:
    """Returns the versions, newest first.

    There are none for a review that does not exist, and for some that do.
    """
    versions = [read_version(row) for row in parse_rows(body, "review_history", review_id)]
    # Without the current version, an earlier one would pass for it.
    if versions and versions[0] is None:
        raise ParsingError("Unexpected review_history response: unreadable current version")
    return [version for version in versions if version]


def parse_rows(body: str, operation: str, review_id: str) -> List[Any]:
    """Returns the rows of an answer, none when Google found nothing."""
    try:
        data = parse_rpc_response(body, "oCPfdb", operation)
    except RpcError as error:
        if error.code == NO_SUCH_REVIEW:
            raise ReviewNotFound(f"Review not found: {review_id}") from error
        raise
    rows = items(data, 0)
    if not rows and not lacks_review(data):
        raise ParsingError(f"Unexpected {operation} response: no review list")
    return rows


def read_version(row: Any) -> Optional[ReviewVersion]:
    """Reads a version. It has the form of a review, but often lacks the ID.

    Google leaves out the reply, and sends no votes whatever their real number is.
    """
    fields = extract_from_spec(row, REVIEW_SPECS)
    if fields["score"] is None:
        logger.warning("review_history: skipping a version without a score")
        return None
    return ReviewVersion(answers=read_answers(at(row, 12, 0)), **fields)
