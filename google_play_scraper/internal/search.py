"""Application search."""

import logging
from typing import Any, List, Optional

from .arguments import check_text
from .extractor import at, items, nonempty, text
from .listing import (
    RECORD_SPECS, drop_appended_header, lacks_sections, query_param, read_cards, read_fields,
)
from .operation import ENDPOINT_FAILURES, HttpRequest, Locale, Operation, rpc_request
from .pages import AppPage, collect_apps
from .parser import ScriptDataParser, parse_rpc_response
from ..exceptions import ParsingError
from ..models import AppOverview

logger = logging.getLogger(__name__)

PRICES = {"free": 1, "paid": 2, "all": 0}

# Each page has 50 results, which is the maximum. 12 is the component with the cards.
PAGE_SPEC = [[8, [50, 50]], None, None, [12]]


def search_apps(
    term: str, num: int, price: str, locale: Locale
) -> Operation[List[AppOverview]]:
    check_text("term", term)
    if num <= 0:
        return []
    price_code = PRICES.get(price, 0)
    try:
        page = parse_search((yield search_request(term, price_code, locale)))
    except ENDPOINT_FAILURES as error:
        logger.warning("search: falling back to the search page: %s", error)
        params = {"q": term, "c": "apps", "price": price_code, **locale}
        page = parse_search_html((yield HttpRequest("GET", "/store/search", params)))
    return (
        yield from collect_apps(
            page, num, "search", lambda token: next_page_request(token, locale), parse_next_page
        )
    )


def search_request(term: str, price_code: int, locale: Locale) -> HttpRequest:
    # In order: page, term, applications only, no filter for children, the complete
    # list of results with the price filter, spelling correction. The last `[1]`
    # selects the current card format, which has a price on every page.
    query = [[], PAGE_SPEC, [term], 4, [None, 1], None, None, [2, price_code], [1]]
    return rpc_request("lGYRle", [query, [1]], locale)


def next_page_request(token: str, locale: Locale) -> HttpRequest:
    return rpc_request("qnKhOb", [[None, PAGE_SPEC, None, token], [1]], locale)


def parse_search(body: str) -> AppPage:
    data = parse_rpc_response(body, "lGYRle", "search")
    return AppPage([]) if lacks_sections(data, 0) else read_sections(data)


def parse_search_html(html: str) -> AppPage:
    """Parses the search page of the website, which embeds the same answer."""
    return read_sections(ScriptDataParser.parse(html).get("ds:4"))


def parse_next_page(body: str) -> AppPage:
    section = at(parse_rpc_response(body, "qnKhOb", "search"), 0)
    apps = read_results(section)
    if apps is None:
        raise ParsingError("Unexpected search response: no readable next page")
    return AppPage(apps, page_token(section))


def read_results(section: Any) -> Optional[List[AppOverview]]:
    """Reads the ordinary results, which are in field 22."""
    apps = read_cards(at(section, 22, 0), [0], "search")
    for app in apps or []:
        drop_appended_header(app)
    return apps


def page_token(section: Any) -> Optional[str]:
    return nonempty(at(section, 22, 1, 3, 1))


def read_sections(answer: Any) -> AppPage:
    apps = []
    token = None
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
        cards = read_results(section)
        if cards is not None:
            recognized = True
            apps.extend(cards)
            token = token or page_token(section)
        elif at(section, 22) is not None:
            # Without its cards, the answer would look like one with few results.
            raise ParsingError("Unexpected search response: no readable results")
        # Field 25 is a notice: "No results for...", or "Showing results for..."
        # above real results. Alone, it does not prove an empty result.
        notice = notice or at(section, 25) is not None
    if not recognized and (unreadable or not notice):
        raise ParsingError("Unexpected search response: no recognized results")
    return AppPage(apps, token)


def read_featured(featured: Any) -> Optional[AppOverview]:
    app_id = text(at(featured, 16, 11, 0, 0)) or query_param(
        at(featured, 17, 0, 0, 4, 2), "id"
    )
    fields = read_fields(at(featured, 16, 2), RECORD_SPECS)
    if not app_id or fields["title"] is None:
        return None
    return AppOverview(app_id=app_id, **fields)
