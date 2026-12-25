"""Reviews of an application."""

import logging
from typing import Any, List, Optional, Union

from .arguments import check_app_id, check_num, check_text, is_whole, read_sort
from .extractor import (
    ElementSpec, at, boolean, extract_from_spec, integer, items, nonempty, plain_text, text,
    timestamp, url,
)
from .operation import Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..constants import AnswerChoice, DeviceType, ReviewSentiment, Sort
from ..exceptions import ParsingError
from ..models import Review, ReviewAnswer

logger = logging.getLogger(__name__)

# Google rejects one more.
MAX_PAGE_SIZE = 4500

SENTIMENTS = {ReviewSentiment.POSITIVE: 1, ReviewSentiment.CRITICAL: 2}

# Numbers of the device types in the review filter. In a review, each one is one lower.
DEVICES = {
    DeviceType.PHONE: 2,
    DeviceType.TABLET: 3,
    DeviceType.WATCH: 4,
    DeviceType.CHROMEBOOK: 5,
    DeviceType.TV: 6,
    DeviceType.CAR: 7,
    DeviceType.PC: 8,
    DeviceType.XR: 9,
}
REVIEW_DEVICES = {number - 1: device for device, number in DEVICES.items()}

CHOICES = {1: AnswerChoice.YES, 2: AnswerChoice.NO, 3: AnswerChoice.NOT_SURE}


def read_answers(answers: Any) -> List[ReviewAnswer]:
    result = []
    for answer in items(answers):
        question, rating = nonempty(at(answer, 0)), integer(at(answer, 2, 0))
        if question:
            result.append(
                ReviewAnswer(
                    question=question,
                    choice=CHOICES.get(integer(at(answer, 1, 0))),
                    rating=rating if rating in range(1, 6) else None,
                )
            )
    return result


def read_score(value: Any) -> Optional[int]:
    return value if is_whole(value) and value in range(1, 6) else None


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
    "reply_author": ElementSpec([7, 0], nonempty),
    "version": ElementSpec([10], text),
    "device_type": ElementSpec([16], REVIEW_DEVICES.get),
}


def fetch_reviews(
    app_id: str,
    sort: Union[Sort, str, int],
    num: int,
    pagination_token: Optional[str],
    locale: Locale,
    score: Optional[int] = None,
    sentiment: Union[ReviewSentiment, str, None] = None,
    device_type: Union[DeviceType, str, None] = None,
    keyword: Optional[str] = None,
    device_codename: Optional[str] = None,
    app_version_code: Optional[int] = None,
) -> Operation[tuple[List[Review], Optional[str]]]:
    check_app_id(app_id)
    sort = read_sort(sort)
    if not 1 <= check_num(num) <= MAX_PAGE_SIZE:
        raise ValueError(f"num must be between 1 and {MAX_PAGE_SIZE}")
    if pagination_token is not None:
        check_text("pagination_token", pagination_token)
    if score is not None and read_score(score) is None:
        raise ValueError("score must be between 1 and 5")
    if keyword is not None:
        check_text("keyword", keyword)
        # For any other country Google sends an empty list, which would look like a
        # search without matches.
        if str(locale["gl"]).lower() != "us":
            raise ValueError("keyword works only with the country us; lang selects the reviews")
    if device_codename is not None:
        check_text("device_codename", device_codename)
    if app_version_code is not None and not (
        is_whole(app_version_code) and 1 <= app_version_code < 2**31
    ):
        raise ValueError("app_version_code must be positive and fit in 32 bits")
    sentiment = None if sentiment is None else ReviewSentiment(sentiment)
    device_type = None if device_type is None else DeviceType(device_type)
    # Google rejects the first pair. In the others it silently ignores one filter, so
    # the result would hold reviews that the caller excluded.
    for conflict, names in [
        (keyword and sort == Sort.RATING, "keyword cannot be combined with Sort.RATING"),
        (keyword and app_version_code, "keyword cannot be combined with app_version_code"),
        (score and sentiment, "score cannot be combined with sentiment"),
        (device_codename and device_type, "device_codename cannot be combined with device_type"),
    ]:
        if conflict:
            raise ValueError(names)
    filters = [
        None,
        score,
        device_codename,
        app_version_code,
        None,
        None,
        SENTIMENTS[sentiment] if sentiment else None,
        None,
        DEVICES[device_type] if device_type else None,
        keyword,
    ]
    arguments = [
        None, None, [2, int(sort), [num, None, pagination_token], None, filters], [app_id, 7]
    ]
    body = yield rpc_request("UsvDTd", arguments, locale)
    return parse_reviews(body, marked=keyword is not None)


def parse_reviews(body: str, marked: bool) -> tuple[List[Review], Optional[str]]:
    data = parse_rpc_response(body, "UsvDTd", "reviews")
    rows = read_rows(data, "reviews")
    reviews = [review for row in rows if (review := read_review(row, marked))]
    return reviews, text(at(data, 1, 1)) if rows else None


def read_rows(data: Any, operation: str) -> List[Any]:
    rows = at(data, 0)
    if not isinstance(data, list) or not isinstance(rows, (list, type(None))):
        raise ParsingError(f"Unexpected {operation} response: no review list")
    return rows or []


def read_review(row: Any, marked: bool = False) -> Optional[Review]:
    """Reads a review. A `marked` one has its text as HTML, with the keyword in bold."""
    fields = extract_from_spec(row, REVIEW_SPECS)
    if not fields["id"] or fields["user_name"] is None or fields["score"] is None:
        logger.warning("reviews: skipping a review without an ID, a user or a score")
        return None
    if marked:
        fields["text"] = plain_text(fields["text"])
    return Review(
        thumbs_up=integer(at(row, 6)) or 0,
        edited=boolean(at(row, 14, 0)) or False,
        answers=read_answers(at(row, 12, 0)),
        **fields,
    )
