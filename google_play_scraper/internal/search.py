"""Application search."""

from typing import Any, List, Optional

from .extractor import at, extract_from_spec, items, text
from .listing import RECORD_SPECS, logger, query_param, read_cards
from .operation import HttpRequest, Locale, Operation
from .parser import ScriptDataParser
from ..exceptions import ParsingError
from ..models import AppOverview

PRICES = {"free": 1, "paid": 2, "all": 0}


def search_apps(
    term: str, num: int, price: str, locale: Locale
) -> Operation[List[AppOverview]]:
    if num <= 0:
        return []
    params = {"q": term, "c": "apps", "price": PRICES.get(price, 0), **locale}
    html = yield HttpRequest("GET", "/store/search", params)
    seen = {}
    for app in parse_search_page(html):
        seen.setdefault(app.app_id, app)
    return list(seen.values())[:num]


def parse_search_page(html: str) -> List[AppOverview]:
    apps = read_sections(ScriptDataParser.parse(html).get("ds:4"))
    if apps is None:
        raise ParsingError("Unexpected search response: no recognized results")
    return apps


def read_sections(answer: Any) -> Optional[List[AppOverview]]:
    """Reads the results of all sections, or returns `None` for an unknown format."""
    apps = []
    recognized = notice = unreadable = False
    for section in items(answer, 0, 1):
        # Field 23 holds the featured result, which Play shows above the others.
        featured = at(section, 23)
        if featured is not None:
            app = read_featured(featured)
            if app is None:
                unreadable = True
                logger.warning("search: skipping an unreadable featured result")
            else:
                recognized = True
                apps.append(app)
        # Field 22 holds the ordinary results.
        cards = read_cards(at(section, 22, 0), [0], "search")
        if cards is not None:
            recognized = True
            apps.extend(cards)
        elif at(section, 22) is not None:
            # Without its cards, the answer would look like one with few results.
            return None
        # Field 25 is a notice: "No results for...", or "Showing results for..."
        # above real results. Alone, it does not prove an empty result.
        notice = notice or at(section, 25) is not None
    return apps if recognized or (notice and not unreadable) else None


def read_featured(featured: Any) -> Optional[AppOverview]:
    app_id = text(at(featured, 16, 3, "12", 0, 0)) or query_param(
        at(featured, 17, 0, 0, 4, 2), "id"
    )
    fields = extract_from_spec(at(featured, 16, 2), RECORD_SPECS)
    if not app_id or fields["title"] is None:
        return None
    return AppOverview(app_id=app_id, **fields)
