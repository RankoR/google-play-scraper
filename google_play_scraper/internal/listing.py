"""Application entries, which most answers of Google Play contain.

A record is the complete form, used for details and for the featured search
result. A card is the short form, used in lists.
"""

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import SplitResult, parse_qs, urljoin, urlsplit

from pydantic import HttpUrl

from .extractor import (
    ElementSpec, at, extract_from_spec, integer, items, nonempty, number, plain_text, text,
    timestamp, url,
)
from ..models import AppOverview, Sale

logger = logging.getLogger(__name__)

BASE_URL = "https://play.google.com"


def price(micros: Any) -> Optional[float]:
    """Turns millionths of a currency unit into units."""
    is_number = isinstance(micros, int) and not isinstance(micros, bool)
    return micros / 1_000_000 if is_number else None


def read_offer(offer: Any) -> Dict[str, Any]:
    """Reads the current price and the running sale.

    Records and cards hold an offer in the same form.
    """
    current = price(at(offer, 1, 0, 0))
    original = price(at(offer, 1, 1, 0))
    return {
        "price": current,
        "currency": text(at(offer, 1, 0, 1)),
        "price_text": text(at(offer, 1, 0, 2)),
        "free": None if current is None else current == 0,
        "sale": None if original is None else Sale(
            original_price=original,
            original_price_text=text(at(offer, 1, 1, 2)),
            discount_percent=integer(at(offer, 1, 3, 0)),
            ends=timestamp(at(offer, 14, 0, 0)),
        ),
    }


def store_link(link: Any) -> Optional[HttpUrl]:
    """Completes a link, which may be relative to the store."""
    try:
        return url(urljoin(BASE_URL, link)) if nonempty(link) else None
    except ValueError:
        return None


def link_path(link: Any) -> str:
    """Reads the path of a link, which is empty for a broken one."""
    return _split(link).path


def query_param(link: Any, name: str) -> Optional[str]:
    """Reads a parameter of a link."""
    values = parse_qs(_split(link).query).get(name)
    return values[0] if values else None


def _split(link: Any) -> SplitResult:
    try:
        return urlsplit(link if isinstance(link, str) else "")
    except ValueError:
        return urlsplit("")


def read_images(images: Any) -> List[HttpUrl]:
    return [link for image in items(images) if (link := url(at(image, 3, 2)))]


RECORD_SPECS = {
    "title": ElementSpec([0, 0], text),
    "icon": ElementSpec([95, 0, 3, 2], url),
    "developer": ElementSpec([68, 0], text),
    # The developer link is no substitute: without a branded page it has the name.
    "developer_id": ElementSpec([68, 2], nonempty),
    "score": ElementSpec([51, 0, 1], number),
    "score_text": ElementSpec([51, 0, 0], text),
    "summary": ElementSpec([73, 0, 1], plain_text),
    # Google puts its translation, when there is one, next to the original.
    "description_html": ElementSpec([12, 0, 0, 1], nonempty, fallback_path=[72, 0, 1]),
    "genre": ElementSpec([79, 0, 0, 0], text),
    "installs": ElementSpec([13, 0], text),
    "content_rating": ElementSpec([9, 0], text),
    "header_image": ElementSpec([96, 0, 3, 2], url),
    "screenshots": ElementSpec([78, 0], read_images),
    "video": ElementSpec([100, 0, 0, 3, 2], url),
    "in_app_price_range": ElementSpec([19, 0], nonempty),
    "in_play_pass": ElementSpec([94]),
    "offer": ElementSpec([57, 0, 0, 0, 0]),
}

CARD_SPECS = {
    "app_id": ElementSpec([0, 0], text),
    "title": ElementSpec([3], text),
    "icon": ElementSpec([1, 3, 2], url),
    "developer": ElementSpec([14], text),
    "score": ElementSpec([4, 1], number),
    "score_text": ElementSpec([4, 0], text),
    # The only text on a card is the full description, never the summary.
    "description_html": ElementSpec([13, 1], text),
    "genre": ElementSpec([5], nonempty),
    "installs": ElementSpec([15], nonempty),
    "content_rating": ElementSpec([24, 0], nonempty),
    "header_image": ElementSpec([22, 3, 2], url),
    "screenshots": ElementSpec([2], read_images),
    "video": ElementSpec([12, 0, 0, 3, 2], url),
    "in_app_price_range": ElementSpec([29, 0], nonempty),
    "in_play_pass": ElementSpec([33]),
    "offer": ElementSpec([8]),
}


def read_fields(entry: Any, specs: Dict[str, ElementSpec]) -> Dict[str, Any]:
    """Reads a record or a card into the arguments of its model."""
    fields = extract_from_spec(entry, specs)
    fields["description"] = plain_text(fields["description_html"])
    fields["screenshots"] = fields["screenshots"] or []
    # Google leaves the field out when Play Pass does not include the application.
    fields["in_play_pass"] = fields["in_play_pass"] is not None
    fields.update(read_offer(fields.pop("offer")))
    return fields


def read_card(card: Any) -> Optional[AppOverview]:
    fields = read_fields(card, CARD_SPECS)
    if not fields["app_id"] or fields["title"] is None:
        return None
    return AppOverview(**fields)


def read_cards(
    cards: Any, card_path: List[int], operation: str
) -> Optional[List[AppOverview]]:
    """Reads a list of cards and skips single unreadable ones.

    `card_path` leads from a list entry to its card. Returns `None` when there is
    no list, or when none of its cards is readable: then Google changed the format,
    and an empty result would be wrong.
    """
    if not isinstance(cards, list):
        return None
    apps = []
    for entry in cards:
        app = read_card(at(entry, *card_path))
        if app is None:
            logger.warning("%s: skipping a card without an ID or a title", operation)
        else:
            apps.append(app)
    return apps if apps or not cards else None


def drop_appended_header(app: AppOverview) -> None:
    """Removes the header image that Google adds to the screenshots of some cards.

    A developer may also use it as a real screenshot, so only the last one goes.
    """
    if app.header_image and app.screenshots[-1:] == [app.header_image]:
        app.screenshots.pop()


def lacks_sections(answer: Any, page: int) -> bool:
    """Tells whether the page at an index of an answer is empty.

    It then has no sections, but the empty list that every known empty answer has
    two places behind them.
    """
    return at(answer, page, 1) is None and isinstance(at(answer, page, 3), list)
