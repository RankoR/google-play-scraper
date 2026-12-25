"""Charts such as the top free applications."""

from typing import List, Union

from .arguments import check_num, check_text, read_age
from .empty import is_empty_page
from .extractor import at
from .listing import read_cards
from .operation import Locale, Operation, rpc_request
from .parser import parse_rpc_response
from ..constants import Age, Category, Collection
from ..exceptions import ParsingError
from ..models import AppOverview


def list_apps(
    collection: Union[Collection, str],
    category: Union[Category, str],
    age: Union[Age, str, None],
    num: int,
    locale: Locale,
) -> Operation[List[AppOverview]]:
    chart = [2, check_text("collection", collection), check_text("category", category)]
    age_code = read_age(age)
    if age_code is not None:
        chart.append(age_code)
    if check_num(num) <= 0:
        return []
    # 113 is the component for charts. Without it the answer is empty.
    arguments = [[None, [[8, [20, num]], None, None, [113]], chart]]
    return parse_chart((yield rpc_request("vyAe2", arguments, locale)))


def parse_chart(body: str) -> List[AppOverview]:
    data = parse_rpc_response(body, "vyAe2", "list")
    if is_empty_page(data, 0):
        return []
    apps = read_cards(at(data, 0, 1, 0, 28, 0), [0], "list")
    if apps is None:
        raise ParsingError("Unexpected list response: no readable application list")
    return apps
