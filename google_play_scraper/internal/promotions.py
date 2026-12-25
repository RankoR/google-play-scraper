"""Promotions: lists of applications that Google puts together for the store."""

from typing import Any, List, Union

from .arguments import check_num, check_text
from .empty import is_empty_page
from .extractor import at, nonempty
from .listing import drop_appended_header, read_cards
from .operation import HttpRequest, Locale, Operation, rpc_request
from .pages import AppPage, collect_apps
from .parser import parse_rpc_response
from ..constants import Promotion
from ..exceptions import ParsingError
from ..models import AppOverview

# The two layouts of the lists: a plain one and one with screenshots. Google leaves a
# promotion out when its layout is not requested.
LAYOUTS = [1, 122]

# Numbers of all card fields that `listing` reads. Google leaves a field out without an
# error when its number is missing here. The price and the sale need no number.
CARD_FIELDS = [1, 10, 14, 20, 52, 69, 73, 79, 80, 95, 96, 97, 101]

PAGE_SPEC = [
    # The first page has 20 applications whatever is asked for, a next one up to 200.
    [8, [20, 200]],
    None,
    None,
    LAYOUTS,
    # The item type 7 is an Android application.
    [None, None, None, [[[[7, layout], [CARD_FIELDS]] for layout in LAYOUTS]]],
    None,
    None,
    # Copied from the website. The layout with screenshots needs it.
    [[[1, 2], [10, 8, 9]]],
]


def fetch_promotion(
    promotion: Union[Promotion, str], num: int, locale: Locale
) -> Operation[List[AppOverview]]:
    check_text("promotion", promotion)
    if check_num(num) <= 0:
        return []
    arguments = [[None, PAGE_SPEC, [[promotion, 2]]], [1]]
    page = parse_promotion((yield rpc_request("WY8VIe", arguments, locale)))
    return (
        yield from collect_apps(
            page, num, "promotion", lambda token: next_page_request(token, locale), parse_next_page
        )
    )


def next_page_request(token: str, locale: Locale) -> HttpRequest:
    return rpc_request("qnKhOb", [[None, PAGE_SPEC, None, token], [1]], locale)


def parse_promotion(body: str) -> AppPage:
    data = parse_rpc_response(body, "WY8VIe", "promotion")
    # This is also the answer for an unknown promotion.
    if is_empty_page(data, 1):
        return AppPage([])
    return read_section(at(data, 1, 1, 0))


def parse_next_page(body: str) -> AppPage:
    return read_section(at(parse_rpc_response(body, "qnKhOb", "promotion"), 0))


def read_section(section: Any) -> AppPage:
    # Index 21 has the plain layout. Index 22 has the one with screenshots, which wraps
    # each card.
    layout, card_path = (21, []) if at(section, 21, 0) is not None else (22, [0])
    apps = read_cards(at(section, layout, 0), card_path, "promotion")
    if apps is None:
        raise ParsingError("Unexpected promotion response: no readable application list")
    if layout == 22:
        for app in apps:
            drop_appended_header(app)
    return AppPage(apps, nonempty(at(section, layout, 1, 3, 1)))
