import json
import re
from datetime import datetime
from typing import Optional, List, Union, Dict, Any, Iterator, TypeVar

import httpx

from .constants import Category, Collection, Sort, Age
from .exceptions import AppNotFound, GooglePlayError
from .internal.extractor import ElementSpec, extract_from_spec
from .internal.operation import HttpRequest, Operation
from .internal.parser import ScriptDataParser
from .internal.request import Requester
from .internal.request_constants import LIST_PAYLOAD_TEMPLATE
from .models import AppDetails, AppOverview, Review

T = TypeVar("T")

RPC_PATH = "/_/PlayStoreUi/data/batchexecute"

# Layout of a single app entry, shared by search results and list clusters.
OVERVIEW_SPECS = {
    "app_id": ElementSpec([0, 0, 0]),
    "title": ElementSpec([0, 3]),
    "icon": ElementSpec([0, 1, 3, 2]),
    "developer": ElementSpec([0, 14]),
    "score": ElementSpec([0, 4, 1]),
    "score_text": ElementSpec([0, 4, 0]),
    "price_text": ElementSpec([0, 8, 1, 0, 2]),
    "free": ElementSpec([0, 8, 1, 0, 0], transformer=lambda x: x == 0),
    "summary": ElementSpec([0, 13, 1]),
}


def _is_app_entry(item: Any) -> bool:
    return isinstance(
        OVERVIEW_SPECS["app_id"].extract(item), str
    ) and isinstance(OVERVIEW_SPECS["title"].extract(item), str)


# A search page can feature one app above the ordinary results. The card uses
# app-details fields, not OVERVIEW_SPECS (observed on US xbxplay, 2026-10-10).
# Paths are relative to the card's [23][16] payload within a search section.
FEATURED_SEARCH_SPECS = {
    "app_id": ElementSpec([3, "12", 0, 0]),
    "title": ElementSpec([2, 0, 0]),
    "icon": ElementSpec([2, 95, 0, 3, 2]),
    "developer": ElementSpec([2, 68, 0]),
    "score": ElementSpec([2, 51, 0, 1]),
    "score_text": ElementSpec([2, 51, 0, 0]),
    "price_text": ElementSpec([2, 57, 0, 0, 0, 0, 1, 0, 2]),
    "free": ElementSpec(
        [2, 57, 0, 0, 0, 0, 1, 0, 0], transformer=lambda x: x == 0
    ),
    "summary": ElementSpec([2, 73, 0, 1]),
}


def _iter_search_entries(node: Any) -> Iterator[dict]:
    """Yield featured cards and ordinary clusters in display order.

    The featured card is stored after its recommendations in the page data,
    although Play renders it first. Ordinary clusters move between queries
    and locales, so locate those by shape rather than their absolute path.
    """
    if isinstance(node, list):
        featured = extract_from_spec(
            ElementSpec([23, 16]).extract(node), FEATURED_SEARCH_SPECS
        )
        has_featured = isinstance(featured["app_id"], str) and isinstance(
            featured["title"], str
        )
        if has_featured:
            yield featured

        # Tolerate filler entries (ads, separators) mixed into the cluster.
        if (
            node
            and any(_is_app_entry(item) for item in node)
        ):
            for item in node:
                if _is_app_entry(item):
                    yield extract_from_spec(item, OVERVIEW_SPECS)
            return
        children = (
            child for index, child in enumerate(node)
            if not (has_featured and index == 23)
        )
    elif isinstance(node, dict):
        children = node.values()
    else:
        return

    for child in children:
        yield from _iter_search_entries(child)


def _build_proxy_mounts(
    proxies: Optional[dict], *, async_client: bool = False
) -> Optional[dict]:
    """Build `httpx` `mounts` from a requests-style proxies dict.

    `httpx>=0.28` removed the `proxies=` kwarg for `Client`/`AsyncClient`.
    Instead, proxies are configured via transports mounted per scheme.

    Expected input examples:
      - {"http": "http://localhost:8030", "https": "http://localhost:8031"}
      - {"http://": "http://localhost:8030", "https://": "http://localhost:8031"}
    """

    if not proxies:
        return None

    def _get_proxy_url(*keys: str) -> Optional[str]:
        for key in keys:
            if key in proxies:
                return proxies[key]
        return None

    http_proxy = _get_proxy_url("http://", "http")
    https_proxy = _get_proxy_url("https://", "https")

    transport_cls = httpx.AsyncHTTPTransport if async_client else httpx.HTTPTransport
    mounts: dict[str, httpx.BaseTransport | httpx.AsyncBaseTransport] = {}
    if http_proxy:
        mounts["http://"] = transport_cls(proxy=http_proxy)
    if https_proxy:
        mounts["https://"] = transport_cls(proxy=https_proxy)

    # If user passed only one of them, still return what we have.
    return mounts or None


def _clean_desc(html: Optional[str]) -> str:
    return re.sub(r"<br>", "\r\n", html) if html else ""


def _normalize_histogram(data: list) -> dict:
    if not data or len(data) < 6:
        return {str(i): 0 for i in range(1, 6)}

    result = {}
    for i in range(1, 6):
        try:
            result[str(i)] = data[i][1]
        except (IndexError, TypeError):
            result[str(i)] = 0
    return result


def _ts_to_date(ts: int) -> datetime:
    return datetime.fromtimestamp(ts) if ts else None


class GooglePlayClient:
    def __init__(
        self,
        country: str = "us",
        lang: str = "en",
        proxies: Optional[dict] = None,
        throttle_requests_per_second: Optional[int] = None,
        verify_ssl: bool = True,
    ):
        sync_mounts = _build_proxy_mounts(proxies)
        async_mounts = _build_proxy_mounts(proxies, async_client=True)

        self._session = httpx.Client(mounts=sync_mounts, verify=verify_ssl)
        self._async_session = httpx.AsyncClient(mounts=async_mounts, verify=verify_ssl)

        self._requester = Requester(
            self._session,
            throttle_requests_per_second,
            default_lang=lang,
            default_country=country,
            async_session=self._async_session,
        )

    def _run(self, operation: Operation[T]) -> T:
        try:
            request = next(operation)
            while True:
                try:
                    body = self._send(request)
                except GooglePlayError as error:
                    request = operation.throw(error)
                else:
                    request = operation.send(body)
        except StopIteration as stop:
            return stop.value

    async def _arun(self, operation: Operation[T]) -> T:
        try:
            request = next(operation)
            while True:
                try:
                    body = await self._asend(request)
                except GooglePlayError as error:
                    request = operation.throw(error)
                else:
                    request = operation.send(body)
        except StopIteration as stop:
            return stop.value

    def _send(self, request: HttpRequest) -> str:
        if request.method == "GET":
            return self._requester.get(request.path, params=request.params)
        return self._requester.post(
            request.path, params=request.params, data=request.data, headers=request.headers
        )

    async def _asend(self, request: HttpRequest) -> str:
        if request.method == "GET":
            return await self._requester.aget(request.path, params=request.params)
        return await self._requester.apost(
            request.path, params=request.params, data=request.data, headers=request.headers
        )

    def _parse_app_details(self, html: str, app_id: str) -> AppDetails:
        data_map = ScriptDataParser.parse(html)
        ds5 = data_map.get("ds:5")
        if not ds5:
            raise AppNotFound(f"Could not parse data for {app_id}")

        try:
            root = ds5[1][2]
        except (IndexError, TypeError):
            raise AppNotFound(f"Unexpected data format for {app_id}")

        specs = {
            "title": ElementSpec([0, 0]),
            "description_html": ElementSpec([72, 0, 1]),
            "description": ElementSpec([72, 0, 1], transformer=_clean_desc),
            "summary": ElementSpec([73, 0, 1]),
            "installs": ElementSpec([13, 0]),
            "min_installs": ElementSpec([13, 1]),
            "max_installs": ElementSpec([13, 2]),
            "score": ElementSpec([51, 0, 1]),
            "score_text": ElementSpec([51, 0, 0]),
            "ratings": ElementSpec([51, 2, 1]),
            "reviews": ElementSpec([51, 3, 1]),
            "histogram": ElementSpec([51, 1], transformer=_normalize_histogram),
            "price": ElementSpec(
                [57, 0, 0, 0, 0, 1, 0, 0], transformer=lambda x: x / 1000000 if x else 0
            ),
            "free": ElementSpec(
                [57, 0, 0, 0, 0, 1, 0, 0], transformer=lambda x: x == 0
            ),
            "currency": ElementSpec([57, 0, 0, 0, 0, 1, 0, 1]),
            "price_text": ElementSpec([57, 0, 0, 0, 0, 1, 0, 2]),
            "available": ElementSpec([18, 0], transformer=bool),
            "offers_iap": ElementSpec([19, 0], transformer=bool),
            "android_version": ElementSpec([140, 1, 1, 0, 0, 1]),
            "developer": ElementSpec([68, 0]),
            "developer_id": ElementSpec(
                [68, 1, 4, 2],
                transformer=lambda x: x.split("id=")[1] if "id=" in x else x,
            ),
            "developer_email": ElementSpec([69, 1, 0]),
            "developer_website": ElementSpec([69, 0, 5, 2]),
            "developer_address": ElementSpec([69, 2, 0]),
            "privacy_policy": ElementSpec([99, 0, 5, 2]),
            "genre": ElementSpec([79, 0, 0, 0]),
            "genre_id": ElementSpec([79, 0, 0, 2]),
            "icon": ElementSpec([95, 0, 3, 2]),
            "header_image": ElementSpec([96, 0, 3, 2]),
            "screenshots": ElementSpec(
                [78, 0], transformer=lambda x: [i[3][2] for i in x] if x else []
            ),
            "video": ElementSpec([100, 0, 0, 3, 2]),
            "content_rating": ElementSpec([9, 0]),
            "released": ElementSpec([10, 0]),
            "updated": ElementSpec([145, 0, 1, 0], transformer=_ts_to_date),
            "version": ElementSpec([140, 0, 0, 0]),
            "recent_changes": ElementSpec([144, 1, 1]),
        }
        data = extract_from_spec(root, specs)

        if not data.get("description"):
            data["description"] = ElementSpec(
                [12, 0, 0, 1], transformer=_clean_desc
            ).extract(root)
            data["description_html"] = ElementSpec([12, 0, 0, 1]).extract(root)

        data["app_id"] = app_id
        data["url"] = f"{Requester.BASE_URL}/store/apps/details?id={app_id}"

        return AppDetails(**data)

    def _parse_search_results(self, html: str, num: int) -> List[AppOverview]:
        if num <= 0:
            return []
        data_map = ScriptDataParser.parse(html)
        # Restrict traversal to search data rather than unrelated page datasets.
        search_data = data_map.get("ds:4", data_map)
        results = []
        seen = set()
        for data in _iter_search_entries(search_data):
            if data["app_id"] in seen:
                continue
            results.append(AppOverview(**data))
            seen.add(data["app_id"])
            if len(results) == num:
                break
        return results

    def _parse_list_results(self, response_text: str) -> List[AppOverview]:
        data = ScriptDataParser.parse_batchexecute_response(response_text)
        if not data:
            return []

        root_path = [0, 1, 0, 28, 0]
        try:
            apps_root = ElementSpec(root_path).extract(data)
        except Exception:
            return []

        if not apps_root:
            return []

        results = []
        for app_raw in apps_root:
            extracted = extract_from_spec(app_raw, OVERVIEW_SPECS)
            if extracted.get("app_id"):
                results.append(AppOverview(**extracted))

        return results

    def _parse_reviews(
        self, response_text: str
    ) -> tuple[List[Review], Optional[str]]:
        data_arr = ScriptDataParser.parse_batchexecute_response(response_text)
        if not data_arr:
            return [], None

        try:
            reviews_root = data_arr[0]
            token = data_arr[1][1] if len(data_arr) > 1 and data_arr[1] else None
        except (IndexError, TypeError):
            return [], None

        if not reviews_root or not isinstance(reviews_root, list):
            return [], None

        results = []
        specs = {
            "id": ElementSpec([0]),
            "user_name": ElementSpec([1, 0]),
            "user_image": ElementSpec([1, 1, 3, 2]),
            "date": ElementSpec(
                [5, 0], transformer=lambda x: datetime.fromtimestamp(x) if x else None
            ),
            "score": ElementSpec([2]),
            "text": ElementSpec([4]),
            "reply_date": ElementSpec(
                [7, 2, 0], transformer=lambda x: datetime.fromtimestamp(x) if x else None
            ),
            "reply_text": ElementSpec([7, 1]),
            "thumbs_up": ElementSpec([6]),
            "version": ElementSpec([10]),
        }

        for raw_review in reviews_root:
            data = extract_from_spec(raw_review, specs)
            if data.get("id"):
                results.append(Review(**data))

        return results, token

    def _parse_suggestions(self, response_text: str) -> List[str]:
        data = ScriptDataParser.parse_batchexecute_response(response_text)
        if not data:
            return []

        try:
            suggestion_list = data[0][0]
            if not suggestion_list:
                return []
            return [item[0] for item in suggestion_list if item]
        except (IndexError, TypeError):
            return []

    def _app(
        self, app_id: str, lang: Optional[str], country: Optional[str]
    ) -> Operation[AppDetails]:
        if not app_id:
            raise ValueError("app_id cannot be empty")
        html = yield HttpRequest(
            "GET", "/store/apps/details", {"id": app_id, "hl": lang, "gl": country}
        )
        return self._parse_app_details(html, app_id)

    def app(self, app_id: str, lang: str = None, country: str = None) -> AppDetails:
        return self._run(self._app(app_id, lang, country))

    async def aapp(
        self, app_id: str, lang: str = None, country: str = None
    ) -> AppDetails:
        return await self._arun(self._app(app_id, lang, country))

    def _search(
        self, term: str, num: int, price: str, lang: Optional[str], country: Optional[str]
    ) -> Operation[List[AppOverview]]:
        price_map = {"free": 1, "paid": 2, "all": 0}
        p_val = price_map.get(price, 0)
        params = {"q": term, "c": "apps", "price": p_val, "hl": lang, "gl": country}
        html = yield HttpRequest("GET", "/store/search", params)
        return self._parse_search_results(html, num)

    def search(
        self,
        term: str,
        num: int = 20,
        price: str = "all",
        lang: str = None,
        country: str = None,
    ) -> List[AppOverview]:
        """Search apps. Play returns a single page, so `num` above ~30 gains nothing."""
        return self._run(self._search(term, num, price, lang, country))

    async def asearch(
        self,
        term: str,
        num: int = 20,
        price: str = "all",
        lang: str = None,
        country: str = None,
    ) -> List[AppOverview]:
        return await self._arun(self._search(term, num, price, lang, country))

    def _list(
        self,
        collection: Union[Collection, str],
        category: Union[Category, str],
        age: Union[Age, str, None],
        num: int,
        lang: Optional[str],
        country: Optional[str],
    ) -> Operation[List[AppOverview]]:
        payload = LIST_PAYLOAD_TEMPLATE.format(
            num=num, collection=collection, category=category
        )
        response_text = yield HttpRequest(
            "POST",
            RPC_PATH,
            self._build_list_params(age, lang, country),
            payload,
            {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
        )
        return self._parse_list_results(response_text)

    def list(
        self,
        collection: Union[Collection, str] = Collection.TOP_FREE,
        category: Union[Category, str] = Category.APPLICATION,
        age: Union[Age, str] = None,
        num: int = 50,
        lang: str = None,
        country: str = None,
    ) -> List[AppOverview]:
        return self._run(self._list(collection, category, age, num, lang, country))

    async def alist(
        self,
        collection: Union[Collection, str] = Collection.TOP_FREE,
        category: Union[Category, str] = Category.APPLICATION,
        age: Union[Age, str] = None,
        num: int = 50,
        lang: str = None,
        country: str = None,
    ) -> List[AppOverview]:
        return await self._arun(
            self._list(collection, category, age, num, lang, country)
        )

    def _build_list_params(
        self, age: Union[Age, str], lang: str, country: str
    ) -> Dict[str, Any]:
        params = {
            "rpcids": "vyAe2",
            "source-path": "/store/apps",
            "f.sid": "-4178618388443751758",
            "bl": "boq_playuiserver_20220612.08_p0",
            "hl": lang,
            "gl": country,
            "authuser": "0",
            "soc-app": "121",
            "soc-platform": "1",
            "soc-device": "1",
            "_reqid": "82003",
            "rt": "c",
        }
        if age:
            params["age"] = age
        return params

    def _reviews(
        self,
        app_id: str,
        lang: Optional[str],
        country: Optional[str],
        sort: Sort,
        num: int,
        pagination_token: Optional[str],
    ) -> Operation[tuple[List[Review], Optional[str]]]:
        rpc_id = "UsvDTd"
        req_json = json.dumps(
            [None, None, [2, int(sort), [num, None, pagination_token], None, []], [app_id, 7]]
        )
        form_data = {"f.req": json.dumps([[[rpc_id, req_json, None, "generic"]]])}
        params = {"rpcids": rpc_id, "hl": lang, "gl": country}
        response_text = yield HttpRequest("POST", RPC_PATH, params, form_data)
        return self._parse_reviews(response_text)

    def reviews(
        self,
        app_id: str,
        lang: str = None,
        country: str = None,
        sort: Sort = Sort.NEWEST,
        num: int = 100,
        pagination_token: str = None,
    ) -> tuple[List[Review], Optional[str]]:
        return self._run(
            self._reviews(app_id, lang, country, sort, num, pagination_token)
        )

    async def areviews(
        self,
        app_id: str,
        lang: str = None,
        country: str = None,
        sort: Sort = Sort.NEWEST,
        num: int = 100,
        pagination_token: str = None,
    ) -> tuple[List[Review], Optional[str]]:
        return await self._arun(
            self._reviews(app_id, lang, country, sort, num, pagination_token)
        )

    def _suggest(
        self, term: str, lang: Optional[str], country: Optional[str]
    ) -> Operation[List[str]]:
        if not term:
            raise ValueError("Term cannot be empty")
        rpc_id = "IJ4APc"
        inner_json = json.dumps([[None, [term], [10], [2], 4]])
        form_data = {"f.req": json.dumps([[[rpc_id, inner_json, None, "generic"]]])}
        params = {
            "rpcids": rpc_id,
            "hl": lang,
            "gl": country,
            "bl": "boq_playuiserver_20190903.08_p0",
            "authuser": "0",
            "soc-app": "121",
            "soc-platform": "1",
            "soc-device": "1",
            "rt": "c",
        }
        response_text = yield HttpRequest("POST", RPC_PATH, params, form_data)
        return self._parse_suggestions(response_text)

    def suggest(self, term: str, lang: str = None, country: str = None) -> List[str]:
        return self._run(self._suggest(term, lang, country))

    async def asuggest(
        self, term: str, lang: str = None, country: str = None
    ) -> List[str]:
        return await self._arun(self._suggest(term, lang, country))
