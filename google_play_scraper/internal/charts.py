"""Charts such as the top free applications."""

from typing import List, Union

from .extractor import at
from .listing import lacks_sections, read_cards
from .operation import RPC_PATH, HttpRequest, Locale, Operation
from .parser import parse_rpc_response
from .request_constants import LIST_PAYLOAD_TEMPLATE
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
    params = {
        "rpcids": "vyAe2",
        "source-path": "/store/apps",
        "f.sid": "-4178618388443751758",
        "bl": "boq_playuiserver_20220612.08_p0",
        **locale,
        "authuser": "0",
        "soc-app": "121",
        "soc-platform": "1",
        "soc-device": "1",
        "_reqid": "82003",
        "rt": "c",
    }
    if age:
        params["age"] = age
    payload = LIST_PAYLOAD_TEMPLATE.format(num=num, collection=collection, category=category)
    headers = {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"}
    return parse_chart((yield HttpRequest("POST", RPC_PATH, params, payload, headers)))


def parse_chart(body: str) -> List[AppOverview]:
    data = parse_rpc_response(body, "vyAe2", "list")
    if lacks_sections(data, 0):
        return []
    apps = read_cards(at(data, 0, 1, 0, 28, 0), [0], "list")
    if apps is None:
        raise ParsingError("Unexpected list response: no readable application list")
    return apps
