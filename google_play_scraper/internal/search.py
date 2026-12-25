"""Application search."""

import logging
from typing import Any, List, Optional

from .arguments import check_num, check_text, read_price
from .empty import has_only_sections, is_empty_page
from .extractor import at, items, nonempty, text
from .listing import RECORD_SPECS, drop_appended_header, query_param, read_cards, read_fields
from .operation import ENDPOINT_FAILURES, HttpRequest, Locale, Operation, rpc_request
from .pages import AppPage, collect_apps
from .parser import ScriptDataParser, parse_rpc_response
from ..exceptions import ParsingError
from ..models import AppOverview

logger = logging.getLogger(__name__)

# Each page has 50 results, which is the maximum. 12 is the component with the cards.
PAGE_SPEC = [[8, [50, 50]], None, None, [12]]


def search_apps(
    term: str, num: int, price: str, locale: Locale
) -> Operation[List[AppOverview]]:
    check_text("term", term)
    price_code = read_price(price)
    if check_num(num) <= 0:
        return []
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
    return read_sections(parse_rpc_response(body, "lGYRle", "search"))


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
    """Reads the ordinary results, which are in field 23."""
    apps = read_cards(at(section, 22, 0), [0], "search")
    for app in apps or []:
        drop_appended_header(app)
    return apps


def page_token(section: Any) -> Optional[str]:
    return nonempty(at(section, 22, 1, 3, 1))


def read_sections(answer: Any) -> AppPage:
    if is_empty_page(answer, 0):
        return AppPage([])
    apps: List[AppOverview] = []
    token = None
    no_cards = notice = unreadable = False
    for section in items(answer, 0, 1):
        # Field 24 holds the featured result, which Play shows above the others.
        featured, results = at(section, 23), at(section, 22)
        if featured is not None:
            app = read_featured(featured)
            if app is None:
                unreadable = True
                logger.warning("search: skipping an unreadable featured result")
            else:
                apps.append(app)
        if results is not None:
            cards = read_results(section)
            if cards is None:
                # Without its cards, the answer would look like one with few results.
                raise ParsingError("Unexpected search response: no readable results")
            no_cards = no_cards or not cards
            apps.extend(cards)
            token = token or page_token(section)
        # Field 26 is a notice: "No results for...", or "Showing results for..." above
        # real results.
        if nonempty(at(section, 25, 0, 0, 0, 1)):
            notice = True
        elif featured is None and results is None:
            unreadable = True
            logger.warning("search: skipping a section in an unknown format")
    # The website sends a notice alone when nothing was found.
    is_empty = no_cards or (notice and has_only_sections(answer, 0))
    if not apps and (unreadable or not is_empty):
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
