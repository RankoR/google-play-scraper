"""The rows of applications on a page of the store."""

import logging
from dataclasses import dataclass
from typing import Any, List, Optional, Set, Union

from .arguments import check_num, check_text, read_age
from .empty import has_only_sections, is_empty_page
from .extractor import at, items, nonempty
from .listing import read_cards, store_link
from .operation import HttpRequest, Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..constants import Age, Category, DeviceType
from ..exceptions import ParsingError
from ..models import HomeRow

logger = logging.getLogger(__name__)

# Numbers of the device types in the call for devices. A phone has a call of its own.
DEVICES = {
    DeviceType.TV: 1,
    DeviceType.WATCH: 2,
    DeviceType.CAR: 3,
    DeviceType.TABLET: 4,
    DeviceType.CHROMEBOOK: 5,
    DeviceType.XR: 8,
    DeviceType.PC: 9,
}

# Pages without rows in succession after which the list ends. The first page for some
# devices has no rows, only a token for the next one.
MAX_EMPTY_PAGES = 3


@dataclass(frozen=True)
class HomePage:
    rows: List[HomeRow]
    # Whether the page has something in an unknown format, which `rows` lacks.
    unreadable: bool
    token: Optional[str]


def fetch_home(
    category: Union[Category, str],
    age: Union[Age, str, None],
    device: Union[DeviceType, str],
    num: int,
    locale: Locale,
) -> Operation[List[HomeRow]]:
    check_text("category", category)
    check_num(num)
    device = DeviceType(device)
    age_code = read_age(age)
    if age_code is not None and (device != DeviceType.PHONE or category != Category.FAMILY):
        raise ValueError("age works only with Category.FAMILY on the page for phones")
    homes = {DeviceType.PC: [Category.GAME]}.get(device, [Category.APPLICATION, Category.GAME])
    if device != DeviceType.PHONE and category not in homes:
        raise ValueError(f"the device type {device} has only the pages {', '.join(homes)}")

    rows: List[HomeRow] = []
    tokens: Set[str] = set()
    token = None
    unreadable = False
    empty_pages = 0
    while len(rows) < num:
        body = yield home_request(category, age_code, device, token, locale)
        page = parse_home(body, home_rpc_id(device))
        rows.extend(page.rows)
        unreadable = unreadable or page.unreadable
        empty_pages = 0 if page.rows else empty_pages + 1
        token = page.token
        if token is None:
            break
        if token in tokens or empty_pages == MAX_EMPTY_PAGES:
            logger.warning("home: stopping after a repeated page token or pages without rows")
            # Pages that never lead to a row are no known form of an empty list.
            unreadable = True
            break
        tokens.add(token)
    if unreadable and not rows:
        raise ParsingError("Unexpected home response: no readable row")
    return rows[:max(num, 0)]


def home_rpc_id(device: DeviceType) -> str:
    """Names the call that answers for a device type. Both answers have the same form."""
    return "w3QCWb" if device == DeviceType.PHONE else "di6f4"


def home_request(
    category: str, age_code: Optional[int], device: DeviceType, token: Optional[str], locale: Locale
) -> HttpRequest:
    # 50 is the most applications that a row can have here. Google decides how many rows
    # a page has. Component 1 is a plain row of applications.
    paging = [8, [50, 50], None, token] if token else [8, [50, 50]]
    page = [paging, None, None, [1]]
    if device == DeviceType.PHONE:
        target = [None, 2, category, age_code, page, None, 2]
    elif device == DeviceType.PC:
        # The store for computers has only games, and its call takes no category.
        target = [[None, None, None, None, None, []], page, DEVICES[device]]
    else:
        target = [None, page, None, DEVICES[device], category]
    # The last number names the page that asks. It does not change the answer.
    return rpc_request(home_rpc_id(device), [target, [1, 1]], locale)


def parse_home(body: str, rpc_id: str) -> HomePage:
    data = parse_rpc_response(body, rpc_id, "home")
    token = nonempty(at(data, 0, 3, 1))
    if is_empty_page(data, 0, token):
        return HomePage([], False, token)
    sections = items(data, 0, 1)
    if not sections:
        raise ParsingError("Unexpected home response: no list of rows")
    rows = []
    unreadable = False
    for section in sections:
        row = read_row(section)
        if row:
            rows.append(row)
        # Field 28 only links the charts, which `list` reads. Some pages have nothing else.
        elif nonempty(at(section, 27, 3)) is None:
            unreadable = True
            logger.warning("home: skipping a row in an unknown format")
    if not rows and not has_only_sections(data, 0, token):
        unreadable = True
    return HomePage(rows, unreadable, token)


def read_row(section: Any) -> Optional[HomeRow]:
    title = nonempty(at(section, 21, 1, 0))
    cards = at(section, 21, 0)
    apps = [] if cards == [] else read_cards(cards, [], "home")
    if title is None or apps is None:
        return None
    return HomeRow(title=title, apps=apps, more_url=store_link(at(section, 21, 1, 2, 4, 2)))
