"""Search suggestions."""

import logging
from typing import List

from .arguments import check_text
from .empty import lacks_suggestions
from .extractor import at, items, nonempty
from .operation import Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..exceptions import ParsingError

logger = logging.getLogger(__name__)


def suggest_terms(term: str, locale: Locale) -> Operation[List[str]]:
    check_text("term", term)
    arguments = [[None, [term], [10], [2], 4]]
    return parse_suggestions((yield rpc_request("IJ4APc", arguments, locale)))


def parse_suggestions(body: str) -> List[str]:
    data = parse_rpc_response(body, "IJ4APc", "suggest")
    if lacks_suggestions(data):
        return []
    entries = items(data, 0, 0)
    terms = [term for entry in entries if (term := nonempty(at(entry, 0)))]
    if not terms:
        raise ParsingError("Unexpected suggest response: no readable suggestion")
    if len(terms) < len(entries):
        logger.warning("suggest: skipping suggestions without a text")
    return terms
