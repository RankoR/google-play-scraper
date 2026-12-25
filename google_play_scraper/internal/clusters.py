"""Clusters: the groups of applications that Google Play shows with an item."""

import logging
from typing import Any, List, Optional, Union
from urllib.parse import urlsplit

from .arguments import check_app_id, check_num
from .extractor import at, nonempty, text
from .listing import lacks_sections, read_cards
from .operation import NOT_FOUND, HttpRequest, Locale, Operation, rpc_request
from .pages import AppPage, collect_apps
from .parser import parse_rpc_response
from ..constants import AppCluster
from ..exceptions import AppNotFound, ParsingError, RpcError
from ..models import AppOverview

logger = logging.getLogger(__name__)

# The first page has 50 applications, which is the most that Google accepts, and each
# next one 100. The components hold similar applications (1) and applications of a
# developer (8).
PAGE_SPEC = [[3, [50, 100]], None, None, [1, 8]]


def fetch_similar(
    app_id: str, cluster: Union[AppCluster, str], num: int, locale: Locale
) -> Operation[List[AppOverview]]:
    check_app_id(app_id)
    cluster = AppCluster(cluster)
    if check_num(num) <= 0:
        return []
    page = parse_similar((yield similar_request(app_id, locale)), app_id, cluster)
    return (yield from follow_pages(page, num, "similar", locale))


def follow_pages(
    page: AppPage, num: int, operation: str, locale: Locale
) -> Operation[List[AppOverview]]:
    return collect_apps(
        page,
        num,
        operation,
        lambda token: next_page_request(token, locale),
        lambda body: read_cluster(at(parse_rpc_response(body, "qnKhOb", operation), 0), operation),
    )


def similar_request(app_id: str, locale: Locale) -> HttpRequest:
    # The outer `[1]` selects the current card format, as in a search.
    return rpc_request("ag2B9c", [[None, [app_id, 7], None, PAGE_SPEC], [1]], locale)


def next_page_request(token: str, locale: Locale) -> HttpRequest:
    return rpc_request("qnKhOb", [[None, PAGE_SPEC, None, token], [1]], locale)


def parse_similar(body: str, app_id: str, wanted: AppCluster) -> AppPage:
    """Returns the wanted cluster, which is empty when the application has none."""
    try:
        data = parse_rpc_response(body, "ag2B9c", "similar")
    except RpcError as error:
        if error.code == NOT_FOUND:
            raise AppNotFound(f"App not found: {app_id}") from error
        raise
    unknown = False
    for section in read_sections(data, 1, "similar"):
        cluster = cluster_kind(section)
        if cluster == wanted:
            return read_cluster(section, "similar")
        if cluster is None:
            unknown = True
            logger.warning("similar: skipping an unknown cluster")
    if unknown:
        raise ParsingError("Unexpected similar response: no known cluster")
    return AppPage([])


def read_sections(answer: Any, page: int, operation: str) -> List[Any]:
    if lacks_sections(answer, page):
        return []
    sections = at(answer, page, 1)
    if not isinstance(sections, list) or not sections:
        raise ParsingError(f"Unexpected {operation} response: no clusters")
    return sections


def cluster_kind(section: Any) -> Optional[AppCluster]:
    """Tells clusters apart without their titles, which are localized."""
    name = text(at(section, 3, 1, 0, 0)) or ""
    if name.startswith("similar_apps_"):
        return AppCluster.SIMILAR
    # For a developer with a branded page, the cluster has no name and links to that page.
    link = text(at(section, 21, 1, 2, 4, 2)) or ""
    if name.startswith("more_by_") or urlsplit(link).path == "/store/apps/dev":
        return AppCluster.SAME_DEVELOPER
    return None


def read_cluster(section: Any, operation: str) -> AppPage:
    apps = read_cards(at(section, 21, 0), [], operation)
    if apps is None:
        raise ParsingError(f"Unexpected {operation} response: no readable applications")
    return AppPage(apps, nonempty(at(section, 21, 1, 3, 1)))
