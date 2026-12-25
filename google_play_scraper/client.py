from typing import Iterable, List, Optional, Self, TypeVar, Union

import httpx

from .constants import (
    Age, AppCluster, Category, Collection, DeviceType, Promotion, ReviewSentiment, Sort,
)
from .exceptions import GooglePlayError
from .internal.apps import AppResult, fetch_app, fetch_apps
from .internal.categories import fetch_categories
from .internal.charts import list_apps
from .internal.clusters import fetch_similar
from .internal.developers import fetch_developer, fetch_developer_apps
from .internal.devices import fetch_device_details
from .internal.events import fetch_events
from .internal.home import fetch_home
from .internal.operation import HttpRequest, Locale, Operation, resume
from .internal.promotions import fetch_promotion
from .internal.request import Requester
from .internal.review_history import fetch_review, fetch_review_history
from .internal.reviews import fetch_reviews
from .internal.search import search_apps
from .internal.sitemaps import fetch_sitemap, fetch_sitemap_index
from .internal.stories import fetch_stories
from .internal.suggestions import suggest_terms
from .models import (
    AppDetails, AppEvent, AppOverview, CategoryInfo, Developer, DeviceDetails, EditorialStory,
    HomeRow, Review, ReviewVersion, SitemapEntry,
)

T = TypeVar("T")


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


class GooglePlayClient:
    def __init__(
        self,
        *,
        country: str = "us",
        lang: str = "en",
        proxies: Optional[dict] = None,
        throttle_requests_per_second: Optional[float] = None,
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

    def close(self) -> None:
        """Closes the connections of the synchronous methods.

        Those of the asynchronous methods can only be closed in their event loop, so this
        leaves them as they are, and the asynchronous methods still work. After using
        those, call `aclose()` or use `async with`, which close everything.

        Closing twice does nothing. A synchronous request after it raises `RuntimeError`.
        A client that is never closed keeps its connections until it is garbage collected.
        """
        self._requester.close()

    async def aclose(self) -> None:
        """Closes all connections, also those of the synchronous methods.

        Call it in the event loop that ran the requests. Closing twice, or after
        `close()`, does no harm. Any request after it raises `RuntimeError`.
        """
        await self._requester.aclose()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    def _run(self, operation: Operation[T]) -> T:
        try:
            request = next(operation)
            while True:
                try:
                    body = self._send(request)
                except GooglePlayError as error:
                    request = resume(operation.throw, error)
                else:
                    request = resume(operation.send, body)
        except StopIteration as stop:
            return stop.value

    async def _arun(self, operation: Operation[T]) -> T:
        try:
            request = next(operation)
            while True:
                try:
                    body = await self._asend(request)
                except GooglePlayError as error:
                    request = resume(operation.throw, error)
                else:
                    request = resume(operation.send, body)
        except StopIteration as stop:
            return stop.value

    def _send(self, request: HttpRequest) -> str:
        if request.method == "GET":
            return self._requester.get(
                request.path, params=request.params, localized=request.localized
            )
        return self._requester.post(request.path, params=request.params, data=request.data)

    async def _asend(self, request: HttpRequest) -> str:
        if request.method == "GET":
            return await self._requester.aget(
                request.path, params=request.params, localized=request.localized
            )
        return await self._requester.apost(request.path, params=request.params, data=request.data)

    def _locale(self, lang: Optional[str], country: Optional[str]) -> Locale:
        return self._requester.merge_locale_params({"hl": lang, "gl": country})

    def app(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> AppDetails:
        """Fetches the details of an app.

        When Google refuses the details call or changes its answer, the page of the
        website is read instead, and `from_web_page` is set.
        """
        return self._run(fetch_app(app_id, self._locale(lang, country)))

    async def aapp(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> AppDetails:
        return await self._arun(fetch_app(app_id, self._locale(lang, country)))

    def apps(
        self, app_ids: Iterable[str], *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[AppResult]:
        """Fetches the details of several apps, 50 with each request.

        The result has one entry for each ID, in the same order: the details, or a
        `GooglePlayError` in place of an app that is missing or cannot be read.

        When Google refuses a call, the page of the website is read instead, one for
        each app. A lost connection, a rate limit, or three HTTP errors in a row end
        this: finished results stay, and all other apps get that error.
        """
        return self._run(fetch_apps(app_ids, self._locale(lang, country)))

    async def aapps(
        self, app_ids: Iterable[str], *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[AppResult]:
        return await self._arun(fetch_apps(app_ids, self._locale(lang, country)))

    def search(
        self,
        term: str,
        num: int = 20,
        price: str = "all",
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        """Searches apps, at most about 250 for a term.

        When Google refuses the search call, the search page of the website is read
        instead, which may hold fewer results.
        """
        return self._run(search_apps(term, num, price, self._locale(lang, country)))

    async def asearch(
        self,
        term: str,
        num: int = 20,
        price: str = "all",
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        return await self._arun(search_apps(term, num, price, self._locale(lang, country)))

    def list(
        self,
        collection: Union[Collection, str] = Collection.TOP_FREE,
        category: Union[Category, str] = Category.APPLICATION,
        age: Union[Age, str, None] = None,
        num: int = 50,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        """Fetches a chart, which holds at most 200 apps.

        An unknown collection or category is usually an empty chart, not an error.
        `TOP_NEW_PAID` has apps in few categories.
        """
        return self._run(list_apps(collection, category, age, num, self._locale(lang, country)))

    async def alist(
        self,
        collection: Union[Collection, str] = Collection.TOP_FREE,
        category: Union[Category, str] = Category.APPLICATION,
        age: Union[Age, str, None] = None,
        num: int = 50,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        return await self._arun(
            list_apps(collection, category, age, num, self._locale(lang, country))
        )

    def reviews(
        self,
        app_id: str,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
        sort: Sort = Sort.NEWEST,
        num: int = 100,
        pagination_token: Optional[str] = None,
        score: Optional[int] = None,
        sentiment: Union[ReviewSentiment, str, None] = None,
        device_type: Union[DeviceType, str, None] = None,
        keyword: Optional[str] = None,
        device_codename: Optional[str] = None,
        app_version_code: Optional[int] = None,
    ) -> tuple[List[Review], Optional[str]]:
        """Fetches a page of 1 to 4500 reviews and the token of the next page.

        The page is empty when the application has no reviews in this language and
        country, and also when there is no such application.

        To continue with a token, pass the same order and the same filters again. The
        token does not hold the filters: without them the next page is not filtered.

        - `score` keeps the reviews with this number of stars.
        - `sentiment` keeps the reviews that Google selected as positive or critical. It
          cannot be combined with `score`.
        - `device_type` keeps the reviews written on one kind of device.
        - `device_codename` keeps those written on one model. It is the case-sensitive
          `Build.DEVICE` of Android, for example `oriole`. It cannot be combined with
          `device_type`. An unknown one gives an empty page.
        - `app_version_code` keeps the reviews of one build. It is the `versionCode`;
          `Review.version` holds the version name.
        - `keyword` keeps the reviews that contain a word or phrase, in any inflected
          form. Google searches only in the country `us`, so another one raises
          `ValueError`; `lang` still selects the reviews. A page can hold fewer than
          `num` reviews, and Google changes the texts slightly. `score` and `sentiment`
          can then match an earlier version of an edited review. It cannot be combined
          with `Sort.RATING` or `app_version_code`.
        """
        return self._run(
            fetch_reviews(
                app_id,
                sort,
                num,
                pagination_token,
                self._locale(lang, country),
                score=score,
                sentiment=sentiment,
                device_type=device_type,
                keyword=keyword,
                device_codename=device_codename,
                app_version_code=app_version_code,
            )
        )

    async def areviews(
        self,
        app_id: str,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
        sort: Sort = Sort.NEWEST,
        num: int = 100,
        pagination_token: Optional[str] = None,
        score: Optional[int] = None,
        sentiment: Union[ReviewSentiment, str, None] = None,
        device_type: Union[DeviceType, str, None] = None,
        keyword: Optional[str] = None,
        device_codename: Optional[str] = None,
        app_version_code: Optional[int] = None,
    ) -> tuple[List[Review], Optional[str]]:
        return await self._arun(
            fetch_reviews(
                app_id,
                sort,
                num,
                pagination_token,
                self._locale(lang, country),
                score=score,
                sentiment=sentiment,
                device_type=device_type,
                keyword=keyword,
                device_codename=device_codename,
                app_version_code=app_version_code,
            )
        )

    def review(self, app_id: str, review_id: str) -> Review:
        """Fetches one review by its ID, in whatever language and country it is.

        Raises `ReviewNotFound` when the app has no such review.
        """
        return self._run(fetch_review(app_id, review_id, self._locale(None, None)))

    async def areview(self, app_id: str, review_id: str) -> Review:
        return await self._arun(fetch_review(app_id, review_id, self._locale(None, None)))

    def review_history(self, app_id: str, review_id: str) -> List[ReviewVersion]:
        """Fetches every version of a review, newest first.

        The first one is the current version. A review that was never edited has one
        version. One version does not prove that, because Google keeps no history for
        some reviews and does not mark every edited one.

        Raises `ReviewNotFound` when the app has no such review.
        """
        return self._run(fetch_review_history(app_id, review_id, self._locale(None, None)))

    async def areview_history(self, app_id: str, review_id: str) -> List[ReviewVersion]:
        return await self._arun(
            fetch_review_history(app_id, review_id, self._locale(None, None))
        )

    def suggest(
        self, term: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[str]:
        return self._run(suggest_terms(term, self._locale(lang, country)))

    async def asuggest(
        self, term: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[str]:
        return await self._arun(suggest_terms(term, self._locale(lang, country)))

    def similar(
        self,
        app_id: str,
        cluster: Union[AppCluster, str] = AppCluster.SIMILAR,
        num: int = 20,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        """Fetches the apps that Google Play shows with an app.

        These are similar apps, or with `AppCluster.SAME_DEVELOPER` other apps of the
        same developer. The result depends on the country, and is empty when Google
        shows no such group. A missing app raises `AppNotFound`.
        """
        return self._run(fetch_similar(app_id, cluster, num, self._locale(lang, country)))

    async def asimilar(
        self,
        app_id: str,
        cluster: Union[AppCluster, str] = AppCluster.SIMILAR,
        num: int = 20,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        return await self._arun(
            fetch_similar(app_id, cluster, num, self._locale(lang, country))
        )

    def developer_apps(
        self,
        developer_id: str,
        num: int = 20,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        """Fetches the apps of a developer.

        Every developer has a numeric ID, which is in `developer_id` of the app details.
        Google lists at most about 150 apps, and only those of the country.

        The result is empty for an unknown ID and for a developer without apps in the
        country. Google gives the same answer for both.
        """
        return self._run(fetch_developer_apps(developer_id, num, self._locale(lang, country)))

    async def adeveloper_apps(
        self,
        developer_id: str,
        num: int = 20,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        return await self._arun(
            fetch_developer_apps(developer_id, num, self._locale(lang, country))
        )

    def developer(
        self, developer_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> Optional[Developer]:
        """Fetches the profile of a developer by the numeric ID.

        Returns `None` when there is no profile. Only developers with a branded page have
        one, and Google gives the same answer for an unknown ID.
        """
        return self._run(fetch_developer(developer_id, self._locale(lang, country)))

    async def adeveloper(
        self, developer_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> Optional[Developer]:
        return await self._arun(fetch_developer(developer_id, self._locale(lang, country)))

    def sitemap_index(self) -> List[str]:
        """Fetches the addresses of the sitemap files for the whole catalogue.

        No other source lists all apps, with new and unpopular ones too. Google names the
        index files in `robots.txt`, so this takes one request for that file and one for
        each index. The result has about 90,000 files in no useful order.

        File names change with every build of the catalogue, so read the index again
        before each run.
        """
        return self._run(fetch_sitemap_index())

    async def asitemap_index(self) -> List[str]:
        return await self._arun(fetch_sitemap_index())

    def sitemap(self, file: str) -> List[SitemapEntry]:
        """Fetches the store pages that a sitemap file lists.

        `file` is an address from `sitemap_index()`. A file has about 400 pages, and
        about 50 of them are apps. It is a download of about 250 KB that unpacks to about
        8 MB. All files together are about 20 GB of downloads: decide how many you need,
        and set `throttle_requests_per_second`.

        An app in a sitemap can be missing or not offered in your country. Google removes
        the files of an older build, which gives an `HttpStatusError`.
        """
        return self._run(fetch_sitemap(file))

    async def asitemap(self, file: str) -> List[SitemapEntry]:
        return await self._arun(fetch_sitemap(file))

    def categories(
        self, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[CategoryInfo]:
        """Fetches the categories in the menu of the store, with localized names.

        The menu depends on the country: some countries list the `FAMILY_*` themes and
        others only the kids category. It never lists `Category.APPLICATION`, which stands
        for all apps. A listed category can have empty charts.
        """
        return self._run(fetch_categories(self._locale(lang, country)))

    async def acategories(
        self, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[CategoryInfo]:
        return await self._arun(fetch_categories(self._locale(lang, country)))

    def home(
        self,
        category: Union[Category, str] = Category.APPLICATION,
        age: Union[Age, str, None] = None,
        device: Union[DeviceType, str] = DeviceType.PHONE,
        num: int = 20,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[HomeRow]:
        """Fetches the rows of a store page, at most `num`.

        `Category.APPLICATION` and `Category.GAME` are the two home pages. Any other
        category has a page only for phones, and a PC has only `Category.GAME`. `age`
        works only with `Category.FAMILY` on the page for phones.

        Google composes these pages anew for each visit. The rows, their order and their
        apps change between two calls, depend on the country, and may depend on the
        region of the caller. Do not use them as a ranking; `list()` reads the charts.

        The result is empty for a category whose page has no rows, such as a `FAMILY_*`
        theme. Google rejects an unknown category with an `RpcError`.
        """
        return self._run(fetch_home(category, age, device, num, self._locale(lang, country)))

    async def ahome(
        self,
        category: Union[Category, str] = Category.APPLICATION,
        age: Union[Age, str, None] = None,
        device: Union[DeviceType, str] = DeviceType.PHONE,
        num: int = 20,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[HomeRow]:
        return await self._arun(
            fetch_home(category, age, device, num, self._locale(lang, country))
        )

    def promotion(
        self,
        promotion: Union[Promotion, str],
        num: int = 50,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        """Fetches the apps of a promotion, for example of the games in pre-registration.

        Most promotions have between 20 and 110 apps, and the content depends on the
        country. The list is empty when Google does not know the promotion, has nothing in
        it for the country, or fills it with something other than apps.
        """
        return self._run(fetch_promotion(promotion, num, self._locale(lang, country)))

    async def apromotion(
        self,
        promotion: Union[Promotion, str],
        num: int = 50,
        *,
        lang: Optional[str] = None,
        country: Optional[str] = None,
    ) -> List[AppOverview]:
        return await self._arun(fetch_promotion(promotion, num, self._locale(lang, country)))

    def events(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[AppEvent]:
        """Fetches the events, offers and major updates that the page of an app announces.

        The list and the details take one request each. Google sometimes sends an empty
        list by mistake, so an empty one is requested once more. It stays empty when the
        app announces nothing in the country, and also when there is no such app.
        """
        return self._run(fetch_events(app_id, self._locale(lang, country)))

    async def aevents(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[AppEvent]:
        return await self._arun(fetch_events(app_id, self._locale(lang, country)))

    def stories(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[EditorialStory]:
        """Fetches the stories by the editors of Google Play that feature an app.

        Each one has a title and a link, not the text. Google changes their order from
        call to call. The list is empty when no story features the app in the country, and
        also when there is no such app.
        """
        return self._run(fetch_stories(app_id, self._locale(lang, country)))

    async def astories(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[EditorialStory]:
        return await self._arun(fetch_stories(app_id, self._locale(lang, country)))

    def device_details(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[DeviceDetails]:
        """Fetches the rating, the screenshots and the integrations for each type of device.

        The result has one entry for every `DeviceType`, also for those that the app does
        not run on. All of them take one request, and fail together. A missing app raises
        `AppNotFound`.
        """
        return self._run(fetch_device_details(app_id, self._locale(lang, country)))

    async def adevice_details(
        self, app_id: str, *, lang: Optional[str] = None, country: Optional[str] = None
    ) -> List[DeviceDetails]:
        return await self._arun(fetch_device_details(app_id, self._locale(lang, country)))
