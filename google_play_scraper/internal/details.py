"""Details of one application."""

from typing import Any, Optional

from .extractor import (
    ElementSpec, at, extract_from_spec, integer, items, nonempty, plain_text, text,
    timestamp, url,
)
from .listing import RECORD_SPECS
from .operation import HttpRequest, Locale, Operation
from .parser import ScriptDataParser
from ..exceptions import AppNotFound, ParsingError
from ..models import AppDetails


def read_histogram(data: Any) -> dict[str, int]:
    return {str(stars): integer(at(data, stars, 1)) or 0 for stars in range(1, 6)}


def read_screenshots(images: Any) -> list:
    return [link for image in items(images) if (link := url(at(image, 3, 2)))]


DETAIL_SPECS = {
    # Google puts its translation, when there is one, next to the original.
    "description_html": ElementSpec([12, 0, 0, 1], nonempty, fallback_path=[72, 0, 1]),
    "installs": ElementSpec([13, 0], text),
    "min_installs": ElementSpec([13, 1]),
    "max_installs": ElementSpec([13, 2]),
    "ratings": ElementSpec([51, 2, 1]),
    "reviews": ElementSpec([51, 3, 1]),
    "histogram": ElementSpec([51, 1], read_histogram),
    "price": ElementSpec([57, 0, 0, 0, 0, 1, 0, 0], lambda micros: micros / 1_000_000),
    "currency": ElementSpec([57, 0, 0, 0, 0, 1, 0, 1], text),
    "available": ElementSpec([18, 0], bool),
    "android_version": ElementSpec([140, 1, 1, 0, 0, 1], nonempty),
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


def fetch_app(app_id: str, locale: Locale) -> Operation[AppDetails]:
    if not app_id:
        raise ValueError("app_id cannot be empty")
    html = yield HttpRequest("GET", "/store/apps/details", {"id": app_id, **locale})
    return parse_app_page(html, app_id)


def parse_app_page(html: str, app_id: str) -> AppDetails:
    payload = ScriptDataParser.parse(html).get("ds:5")
    if payload is None:
        # The texts of the error page are localized, its markup is not.
        if any(sign in html for sign in ('id="error-section"', "not found", "We're sorry")):
            raise AppNotFound(f"App not found: {app_id}")
        raise ParsingError(f"Unexpected app response: no data for {app_id}")
    return parse_record(at(payload, 1, 2), app_id)


def parse_record(record: Any, app_id: str) -> AppDetails:
    fields = extract_from_spec(record, {**RECORD_SPECS, **DETAIL_SPECS})
    if fields["title"] is None:
        raise ParsingError(f"Unexpected app response: no title for {app_id}")
    return AppDetails(
        app_id=app_id,
        description=plain_text(fields["description_html"]),
        screenshots=read_screenshots(at(record, 78, 0)),
        offers_iap=offers_iap(at(record, 19)),
        **fields,
    )


def offers_iap(slot: Any) -> bool:
    """Reads the field for in-app purchases, which is missing when there are none.

    It holds a price range. It held a number before, with zero for none.
    """
    first: Optional[Any] = at(slot, 0)
    if isinstance(first, (int, str)):
        return bool(first.strip() if isinstance(first, str) else first)
    return bool(slot)
