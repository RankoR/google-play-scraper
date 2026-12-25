"""The categories in the menu of the store."""

import logging
from typing import Any, List, Optional, Union

from .extractor import at, integer, items, nonempty, text
from .labels import read_category
from .operation import Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..constants import Category
from ..exceptions import ParsingError
from ..models import CategoryInfo

logger = logging.getLogger(__name__)

# Kind of the menu group with the categories. The other groups are links such as the
# help page.
CATEGORY_GROUP = 2

CATEGORY_PATH = "/store/apps/category/"


def fetch_categories(locale: Locale) -> Operation[List[CategoryInfo]]:
    return parse_categories((yield rpc_request("KT5WVe", [], locale)))


def parse_categories(body: str) -> List[CategoryInfo]:
    menu = parse_rpc_response(body, "KT5WVe", "categories")
    categories: List[CategoryInfo] = []
    for group in items(menu, 0, 1):
        if integer(at(group, 0)) != CATEGORY_GROUP:
            continue
        for section in items(group, 3):
            # The heading of the games and of the kids section is a category itself. The
            # section of the other applications has no heading.
            heading = read_link(section)
            parent = heading.category if heading else None
            links = [heading, *(read_link(entry, parent) for entry in items(section, 3))]
            categories.extend(link for link in links if link)
    if not categories:
        raise ParsingError("Unexpected categories response: no readable category")
    return categories


def read_link(
    item: Any, parent: Union[Category, str, None] = None
) -> Optional[CategoryInfo]:
    """Reads the category that a menu item links to, if it does.

    The menu also links a page about other stores and the age ranges of the kids
    category, which are a filter: `FAMILY?age=...`.
    """
    path = text(at(item, 1, 0)) or ""
    category_id = path.removeprefix(CATEGORY_PATH)
    if category_id == path or "?" in category_id or "/" in category_id:
        return None
    category, name = read_category(category_id), nonempty(at(item, 1, 1))
    if category is None or name is None:
        logger.warning("categories: skipping a category without an ID or a name")
        return None
    return CategoryInfo(category=category, name=name, parent=parent)
