"""Programs as users write them. `mypy --strict` checks this file, and nothing runs it."""

import asyncio
from datetime import datetime

from google_play_scraper import (
    Age, AppDetails, AppNotFound, AppOverview, Category, Collection, Developer, DeviceType,
    GooglePlayClient, GooglePlayError, Review, ReviewSentiment, Sort,
)


def all_reviews(app_id: str, lang: str | None = None, country: str | None = None) -> list[Review]:
    client = GooglePlayClient()
    found = []
    token = None
    while True:
        reviews, token = client.reviews(
            app_id, lang=lang, country=country, sort=Sort.NEWEST, num=200, pagination_token=token
        )
        found += reviews
        if not token:
            return found


async def newest_reviews(app_id: str, since: datetime, lang: str | None = None) -> list[Review]:
    found: list[Review] = []
    token: str | None = None
    async with GooglePlayClient(lang="de", country="de") as client:
        while True:
            reviews, token = await client.areviews(app_id, lang=lang, pagination_token=token)
            found += [review for review in reviews if review.date and review.date >= since]
            if token is None or len(found) < len(reviews):
                return found


def filtered_reviews(
    client: GooglePlayClient,
    app_id: str,
    score: int | None = None,
    sentiment: ReviewSentiment | None = None,
    device_type: DeviceType | None = None,
    keyword: str | None = None,
    app_version_code: int | None = None,
) -> list[str]:
    reviews, _ = client.reviews(
        app_id,
        score=score,
        sentiment=sentiment,
        device_type=device_type,
        keyword=keyword,
        app_version_code=app_version_code,
    )
    more, _ = client.reviews(app_id, sentiment="critical", device_type="tablet", sort=Sort.RATING)
    return [review.text for review in reviews + more if review.text]


def titles(client: GooglePlayClient, app_ids: set[str], lang: str | None) -> dict[str, str]:
    found = {}
    for app_id, app in zip(app_ids, client.apps(app_ids, lang=lang)):
        if isinstance(app, GooglePlayError):
            print(app_id, "failed:", app)
        else:
            found[app_id] = app.title
    return found


async def loaded(client: GooglePlayClient, app_ids: list[str]) -> list[AppDetails]:
    results: list[AppDetails | GooglePlayError] = await client.aapps(app_ids)
    return [app for app in results if isinstance(app, AppDetails)]


def details(
    client: GooglePlayClient, app_id: str, lang: str | None = None, country: str | None = None
) -> AppDetails | None:
    try:
        return client.app(app_id, lang=lang, country=country)
    except AppNotFound:
        return None


def profile(client: GooglePlayClient, app: AppDetails) -> Developer | None:
    return client.developer(app.developer_id) if app.developer_id else None


def charts(client: GooglePlayClient, age: Age | None, country: str | None) -> list[AppOverview]:
    games = client.list(Collection.TOP_FREE, Category.FAMILY, age, num=10, country=country)
    tools = client.list(collection="topselling_free", category="TOOLS", country=country)
    return games + tools


def main(proxies: dict[str, str] | None = None, rate: float | None = None) -> None:
    with GooglePlayClient(
        proxies=proxies, throttle_requests_per_second=rate, timeout=10, retries=2
    ) as client:
        print(titles(client, {"com.whatsapp"}, lang=None))
        print(filtered_reviews(client, "com.whatsapp", score=1))
        for app in charts(client, Age.FIVE_UNDER, "us"):
            print(app.title, app.score or "no rating")
        print(asyncio.run(loaded(client, ["com.whatsapp"])))
