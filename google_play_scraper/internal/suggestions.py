"""Search suggestions."""

from typing import List

from .extractor import at, text
from .operation import Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..exceptions import ParsingError


def suggest_terms(term: str, locale: Locale) -> Operation[List[str]]:
    if not term:
        raise ValueError("Term cannot be empty")
    params = {
        "bl": "boq_playuiserver_20190903.08_p0",
        "authuser": "0",
        "soc-app": "121",
        "soc-platform": "1",
        "soc-device": "1",
        "rt": "c",
    }
    arguments = [[None, [term], [10], [2], 4]]
    return parse_suggestions((yield rpc_request("IJ4APc", arguments, locale, params)))


def parse_suggestions(body: str) -> List[str]:
    data = parse_rpc_response(body, "IJ4APc", "suggest")
    answer = at(data, 0)
    entries = at(answer, 0)
    if not all(isinstance(level, (list, type(None))) for level in (answer, entries)):
        raise ParsingError("Unexpected suggest response: no suggestion list")
    return [term for entry in entries or [] if (term := text(at(entry, 0)))]
