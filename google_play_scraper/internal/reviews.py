"""Reviews of an application."""

import logging
from typing import Any, List, Optional

from .extractor import ElementSpec, at, extract_from_spec, integer, nonempty, text, timestamp, url
from .operation import Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..constants import Sort
from ..exceptions import ParsingError
from ..models import Review

logger = logging.getLogger(__name__)

# Google rejects one more.
MAX_PAGE_SIZE = 4500

REVIEW_SPECS = {
    "id": ElementSpec([0], text),
    "user_name": ElementSpec([1, 0], text),
    "user_image": ElementSpec([1, 1, 3, 2], url),
    "date": ElementSpec([5, 0], timestamp),
    "score": ElementSpec([2], integer),
    "title": ElementSpec([3], nonempty),
    "text": ElementSpec([4], text),
    "reply_date": ElementSpec([7, 2, 0], timestamp),
    "reply_text": ElementSpec([7, 1], text),
    "version": ElementSpec([10], text),
}


def fetch_reviews(
    app_id: str, sort: Sort, num: int, pagination_token: Optional[str], locale: Locale
) -> Operation[tuple[List[Review], Optional[str]]]:
    if not app_id:
        raise ValueError("app_id cannot be empty")
    if not 1 <= num <= MAX_PAGE_SIZE:
        raise ValueError(f"num must be between 1 and {MAX_PAGE_SIZE}")
    arguments = [
        None, None, [2, int(sort), [num, None, pagination_token], None, []], [app_id, 7]
    ]
    return parse_reviews((yield rpc_request("UsvDTd", arguments, locale)))


def parse_reviews(body: str) -> tuple[List[Review], Optional[str]]:
    data = parse_rpc_response(body, "UsvDTd", "reviews")
    rows = at(data, 0)
    if not isinstance(data, list) or not isinstance(rows, (list, type(None))):
        raise ParsingError("Unexpected reviews response: no review list")
    reviews = [review for row in rows or [] if (review := read_review(row))]
    return reviews, text(at(data, 1, 1)) if rows else None


def read_review(row: Any) -> Optional[Review]:
    fields = extract_from_spec(row, REVIEW_SPECS)
    if not fields["id"] or fields["user_name"] is None or fields["score"] is None:
        logger.warning("reviews: skipping a review without an ID, a user or a score")
        return None
    return Review(thumbs_up=integer(at(row, 6)) or 0, **fields)
