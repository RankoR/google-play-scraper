"""The applications and the profile of a developer."""

from typing import List, Optional

from pydantic import HttpUrl

from .arguments import check_developer_id, check_num
from .clusters import PAGE_SPEC, follow_pages, read_cluster, read_sections
from .extractor import ElementSpec, at, extract_from_spec, nonempty, plain_text, url
from .listing import BASE_URL
from .operation import NOT_FOUND, HttpRequest, Locale, Operation, rpc_request
from .pages import AppPage
from .parser import parse_rpc_response
from ..exceptions import ParsingError, RpcError
from ..models import AppOverview, Developer

# An item is an ID with its type.
DEVELOPER_TYPE = 8

# Numbers of the record fields that are read here, each one higher than its index.
DEVELOPER_FIELDS = [1, 2, 3, 5, 6]

DEVELOPER_SPECS = {
    "name": ElementSpec([4, 0], nonempty),
    "website": ElementSpec([0, 0, 5, 2], url),
    "description": ElementSpec([5, 1, 1], plain_text),
    "icon": ElementSpec([2, 0, 3, 2], url),
    "header_image": ElementSpec([1, 0, 3, 2], url),
}


def fetch_developer_apps(
    developer_id: str, num: int, locale: Locale
) -> Operation[List[AppOverview]]:
    check_developer_id(developer_id)
    if check_num(num) <= 0:
        return []
    page = parse_developer_apps((yield developer_apps_request(developer_id, locale)))
    return (yield from follow_pages(page, num, "developer_apps", locale))


def fetch_developer(developer_id: str, locale: Locale) -> Operation[Optional[Developer]]:
    check_developer_id(developer_id)
    return parse_developer((yield developer_request(developer_id, locale)), developer_id)


def developer_apps_request(developer_id: str, locale: Locale) -> HttpRequest:
    item = [developer_id, DEVELOPER_TYPE]
    # The last `[1]` selects the current card format, as in a search.
    arguments = [None, None, [None, PAGE_SPEC, None, item], None, [1]]
    return rpc_request("MRTdke", arguments, locale)


def developer_request(developer_id: str, locale: Locale) -> HttpRequest:
    item = [developer_id, DEVELOPER_TYPE]
    return rpc_request("Ws7gDc", [None, None, [DEVELOPER_FIELDS], None, None, [item]], locale)


def parse_developer_apps(body: str) -> AppPage:
    data = parse_rpc_response(body, "MRTdke", "developer_apps")
    sections = read_sections(data, 0, "developer_apps")
    return read_cluster(sections[0], "developer_apps") if sections else AppPage([])


def parse_developer(body: str, developer_id: str) -> Optional[Developer]:
    try:
        data = parse_rpc_response(body, "Ws7gDc", "developer")
    except RpcError as error:
        if error.code == NOT_FOUND:
            return None
        raise
    # An answer for an application has its record at index 2 instead.
    fields = extract_from_spec(at(data, 1, 12), DEVELOPER_SPECS)
    if fields["name"] is None:
        raise ParsingError("Unexpected developer response: no name")
    return Developer(
        developer_id=developer_id,
        store_url=HttpUrl(f"{BASE_URL}/store/apps/dev?id={developer_id}"),
        **fields,
    )
