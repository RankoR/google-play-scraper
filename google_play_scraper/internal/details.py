"""The complete record of an application, and the requests that return it."""

from typing import Any, List, Optional, Union

from .extractor import (
    ElementSpec, at, integer, items, nonempty, plain_text, text, timestamp, url,
)
from .listing import RECORD_SPECS, read_fields, store_link
from .operation import NOT_FOUND, HttpRequest, Locale, rpc_batch_request
from .parser import ScriptDataParser, parse_rpc_batch
from ..constants import Availability
from ..exceptions import AppNotFound, GooglePlayError, ParsingError, RpcError
from ..models import AppDetails, DescriptionTranslation


def read_histogram(data: Any) -> dict[str, int]:
    return {str(stars): integer(at(data, stars, 1)) or 0 for stars in range(1, 6)}


def read_screenshots(images: Any) -> list:
    return [link for image in items(images) if (link := url(at(image, 3, 2)))]


def read_availability(status: Any) -> Optional[Availability]:
    if status == []:
        return Availability.UNAVAILABLE
    codes = {1: Availability.PRE_REGISTRATION, 2: Availability.AVAILABLE}
    return codes.get(integer(at(status, 0)))


DETAIL_SPECS = {
    "installs": ElementSpec([13, 0], text),
    "min_installs": ElementSpec([13, 1]),
    "max_installs": ElementSpec([13, 2]),
    "ratings": ElementSpec([51, 2, 1]),
    "reviews": ElementSpec([51, 3, 1]),
    "histogram": ElementSpec([51, 1], read_histogram),
    "price": ElementSpec([57, 0, 0, 0, 0, 1, 0, 0], lambda micros: micros / 1_000_000),
    "currency": ElementSpec([57, 0, 0, 0, 0, 1, 0, 1], text),
    "availability": ElementSpec([18], read_availability),
    "android_version": ElementSpec([140, 1, 1, 0, 0, 1], nonempty),
    "developer_url": ElementSpec([68, 1, 4, 2], store_link),
    "developer_email": ElementSpec([69, 1, 0], text),
    "developer_website": ElementSpec([69, 0, 5, 2], url),
    # The second place holds the address of the legal entity.
    "developer_address": ElementSpec([69, 2, 0], nonempty, fallback_path=[69, 4, 2, 0]),
    "privacy_policy": ElementSpec([99, 0, 5, 2], url),
    "genre": ElementSpec([79, 0, 0, 0], text),
    "genre_id": ElementSpec([79, 0, 0, 2], text),
    "header_image": ElementSpec([96, 0, 3, 2], url),
    "video": ElementSpec([100, 0, 0, 3, 2], url),
    "content_rating": ElementSpec([9, 0], text),
    "released": ElementSpec([10, 0], text),
    "updated": ElementSpec([145, 0, 1, 0], timestamp),
    "version": ElementSpec([140, 0, 0, 0], text),
    "recent_changes": ElementSpec([144, 1, 1], plain_text),
}


# Numbers of the record fields that are read here. A number is one higher than the
# index of the field. An unknown number makes Google refuse the whole call.
RECORD_FIELDS = [
    1, 10, 11, 13, 14, 19, 20, 52, 58, 69, 70, 73, 74, 79, 80, 96, 97, 100, 101, 141, 145, 146,
]

# Google rejects the call for field 145, the recent changes, without the last option.
RECORD_OPTIONS = [[None] * 22 + [[1]]]


def apps_request(app_ids: List[str], locale: Locale) -> HttpRequest:
    # An item is an ID with its type; 7 is an Android application.
    calls = [
        [None, None, [RECORD_FIELDS], RECORD_OPTIONS, None, [[app_id, 7]]]
        for app_id in app_ids
    ]
    return rpc_batch_request("Ws7gDc", calls, locale)


def app_page_request(app_id: str, locale: Locale) -> HttpRequest:
    return HttpRequest("GET", "/store/apps/details", {"id": app_id, **locale})


def parse_apps(body: str, app_ids: List[str]) -> List[Union[AppDetails, GooglePlayError]]:
    """Reads the details or the error of each application of a request."""
    answers = parse_rpc_batch(body, "Ws7gDc", len(app_ids), "app")
    return [_read_answer(answer, app_id) for answer, app_id in zip(answers, app_ids)]


def _read_answer(answer: Any, app_id: str) -> Union[AppDetails, GooglePlayError]:
    if isinstance(answer, RpcError) and answer.code == NOT_FOUND:
        return AppNotFound(f"App not found: {app_id}")
    if isinstance(answer, GooglePlayError):
        return answer
    try:
        return parse_record(at(answer, 1, 2), app_id)
    except ParsingError as error:
        return error


def parse_app_page(html: str, app_id: str) -> AppDetails:
    """Parses the page of the website, which embeds the same answer."""
    payload = ScriptDataParser.parse(html).get("ds:5")
    if payload is None:
        # The texts of the error page are localized, its markup is not.
        if any(sign in html for sign in ('id="error-section"', "not found", "We're sorry")):
            raise AppNotFound(f"App not found: {app_id}")
        raise ParsingError(f"Unexpected app response: no data for {app_id}")
    app = parse_record(at(payload, 1, 2), app_id)
    app.from_web_page = True
    return app


def parse_record(record: Any, app_id: str) -> AppDetails:
    fields = read_fields(record, {**RECORD_SPECS, **DETAIL_SPECS})
    if fields["title"] is None:
        raise ParsingError(f"Unexpected app response: no title for {app_id}")
    availability = fields["availability"]
    return AppDetails(
        app_id=app_id,
        available=availability and availability == Availability.AVAILABLE,
        description_translation=read_translation(record),
        screenshots=read_screenshots(at(record, 78, 0)),
        offers_iap=offers_iap(at(record, 19)),
        **fields,
    )


def read_translation(record: Any) -> Optional[DescriptionTranslation]:
    if nonempty(at(record, 12, 0, 0, 1)) is None:
        return None
    original = text(at(record, 72, 0, 1))
    return DescriptionTranslation(
        source_language=nonempty(at(record, 12, 1)),
        target_language=nonempty(at(record, 12, 2)),
        original_description=plain_text(original),
        original_description_html=original,
    )


def offers_iap(slot: Any) -> bool:
    """Reads the field for in-app purchases, which is missing when there are none.

    It holds a price range. It held a number before, with zero for none.
    """
    first: Optional[Any] = at(slot, 0)
    if isinstance(first, (int, str)):
        return bool(first.strip() if isinstance(first, str) else first)
    return bool(slot)
