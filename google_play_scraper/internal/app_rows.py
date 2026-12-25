"""Rows on the page of an application, such as its events."""

from typing import Any, List

from .extractor import at
from .listing import lacks_sections
from .operation import HttpRequest, Locale, rpc_request
from .parser import parse_rpc_response
from ..exceptions import ParsingError


def row_request(rpc_id: str, app_id: str, locale: Locale) -> HttpRequest:
    # 184 is the component for rows. Google sends every entry whatever the page size is,
    # but refuses the call without one.
    arguments = [[None, [[3, [10]], None, None, [184]], [app_id, 7]]]
    return rpc_request(rpc_id, arguments, locale)


def parse_row(body: str, rpc_id: str, operation: str) -> List[Any]:
    """Returns the entries of a row, none when the application has no such row."""
    data = parse_rpc_response(body, rpc_id, operation)
    if lacks_sections(data, 1):
        return []
    entries = at(data, 1, 1, 0, 52, 0)
    if not isinstance(entries, list):
        raise ParsingError(f"Unexpected {operation} response: no list of entries")
    return entries
