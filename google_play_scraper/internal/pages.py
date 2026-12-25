"""Lists of applications that Google Play sends in several pages."""

import logging
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

from .operation import HttpRequest, Operation
from ..models import AppOverview

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppPage:
    apps: List[AppOverview]
    # Leads to the next page, when there is one.
    token: Optional[str] = None


def collect_apps(
    page: AppPage,
    num: int,
    operation: str,
    next_request: Callable[[str], HttpRequest],
    parse_next: Callable[[str], AppPage],
) -> Operation[List[AppOverview]]:
    """Follows the pages after the first one until there are `num` applications.

    Drops duplicates, and also ends when a page adds nothing or a token repeats.
    """
    found: Dict[str, AppOverview] = {}
    tokens = set()
    while True:
        known = len(found)
        for app in page.apps:
            found.setdefault(app.app_id, app)
        if page.token is None or not known < len(found) < num:
            break
        if page.token in tokens:
            logger.warning("%s: stopping after a repeated page token", operation)
            break
        tokens.add(page.token)
        page = parse_next((yield next_request(page.token)))
    return list(found.values())[:num]
