# play-store-scraper-ng

[![Tests](https://github.com/RankoR/google-play-scraper/actions/workflows/tests.yml/badge.svg?branch=master)](https://github.com/RankoR/google-play-scraper/actions/workflows/tests.yml)
[![PyPI version](https://img.shields.io/pypi/v/play-store-scraper-ng.svg)](https://pypi.org/project/play-store-scraper-ng/)

Modern, typed Google Play Store scraper client for Python. Fetch app details, search results, charts, similar apps, developers, reviews, events, store pages and sitemaps with a clean API and Pydantic models.

Based on and inspired by the original work at https://github.com/facundoolano/google-play-scraper, reworked with type hints, Pydantic models, and a simpler client API.


## Features

- Simple high-level client: `GooglePlayClient`
- Typed data models for responses via Pydantic
- Synchronous and asynchronous methods for all data
- Locale and country support (e.g., `hl=en`, `gl=us`)
- Optional throttling, timeouts, retries, proxy support, and SSL verification control
- Python 3.11+


| Data | Method | Result |
| --- | --- | --- |
| Details of an app | `app()` | `AppDetails` |
| Details of many apps | `apps()` | list of `AppDetails` or errors |
| Rating and screenshots by device | `device_details()` | list of `DeviceDetails` |
| Events and offers of an app | `events()` | list of `AppEvent` |
| Editorial stories about an app | `stories()` | list of `EditorialStory` |
| Search | `search()` | list of `AppOverview` |
| Search suggestions | `suggest()` | list of `str` |
| Charts | `list()` | list of `AppOverview` |
| Similar apps | `similar()` | list of `AppOverview` |
| Apps of a developer | `developer_apps()` | list of `AppOverview` |
| Profile of a developer | `developer()` | `Developer` or `None` |
| Reviews | `reviews()` | list of `Review`, and a token |
| One review | `review()` | `Review` |
| Versions of a review | `review_history()` | list of `ReviewVersion` |
| Home and category pages | `home()` | list of `HomeRow` |
| Promotions, such as pre-registration | `promotion()` | list of `AppOverview` |
| Categories | `categories()` | list of `CategoryInfo` |
| Sitemaps of the whole catalogue | `sitemap_index()`, `sitemap()` | list of `str`, list of `SitemapEntry` |


## Installation

Install from PyPI:

```
pip install play-store-scraper-ng
```

Requires Python 3.11 or newer.


### Do not install it together with `google-play-scraper`

`google-play-scraper` on PyPI is another package, but both are imported as `google_play_scraper`. They install their files into the same folder and overwrite each other, so one environment can have only one of them:

- When both are installed, `from google_play_scraper import GooglePlayClient` fails with an `ImportError`.
- Uninstalling one of them deletes files that the other one needs.
- `pip install` and `pip check` show no error.

The other package can also be there because some third package depends on it. This command tells whether it is installed:

```
pip show google-play-scraper
```

If it is, or if it was, uninstall both and install this one again. Without the first command `pip` finds that this package is already installed, and restores nothing.

```
pip uninstall -y google-play-scraper play-store-scraper-ng
pip install play-store-scraper-ng
```

If you need both, use two virtual environments.


## Quickstart

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient(country="us", lang="en")

# Fetch app details by ID
details = client.app("com.whatsapp")
print(details.title, details.score, details.installs)

# Search apps
results = client.search("todo list", num=10)
for app in results:
    print(app.title, app.score)
```

## Async Usage

The client also supports `async` usage with asyncio. Async methods are prefixed with 'a' (e.g., `app` -> `aapp`). Every method has such a twin with the same arguments.

```python
import asyncio
from google_play_scraper import GooglePlayClient, Sort, Collection, Category

async def main():
    async with GooglePlayClient() as client:
        # Async app details
        details = await client.aapp("com.whatsapp")
        print(f"App: {details.title}, Score: {details.score}")

        # Async search
        results = await client.asearch("photo editor", num=5)
        for app in results:
            print(f"Search result: {app.title}")

        # Async list
        top_free_games = await client.alist(
            collection=Collection.TOP_FREE,
            category=Category.GAME,
            num=10
        )
        for app in top_free_games:
            print(f"Top game: {app.title}")

        # Async reviews
        reviews, _ = await client.areviews("com.burbn.instagram", sort=Sort.NEWEST, num=5)
        for r in reviews:
            print(f"Review by {r.user_name}: {(r.text or '')[:50]}...")

        # Async suggestions
        suggestions = await client.asuggest("video")
        print(f"Suggestions for 'video': {suggestions}")


if __name__ == "__main__":
    asyncio.run(main())
```

One client can be used in several event loops, for example with several calls of `asyncio.run()`. Each loop has its own connections.


## Usage

### Client initialization

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient(
    country="us",                 # default country code for requests
    lang="en",                    # default language for responses
    proxies={"https": "http://host:port"},  # optional proxies
    throttle_requests_per_second=2,         # optional rate limit
    verify_ssl=True,              # set to False to skip SSL verification (not recommended)
    timeout=30.0,                 # seconds to wait for a connection and for data
    retries=0,                    # how often a failed request is sent again
)
```

All options are passed by name. So are `lang` and `country`, which override the defaults in a call: `client.app("com.whatsapp", lang="de", country="de")`.


### Closing the client

```python
import asyncio
from google_play_scraper import GooglePlayClient

with GooglePlayClient() as client:
    print(client.suggest("photo ed"))

async def main():
    async with GooglePlayClient() as client:
        print(await client.asuggest("photo ed"))

asyncio.run(main())
```

Or without `with`:

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
try:
    print(client.suggest("photo ed"))
finally:
    client.close()  # or `await client.aclose()` in asynchronous code
```

Closing is optional. Without it, the connections stay open until the client is garbage collected.

`close()` and `with` close only the connections of the synchronous methods. `aclose()` and `async with` close everything. When event loops in other threads still use the client, `aclose()` tells them to close their connections, and does not wait for it. `asyncio.run()` closes the asynchronous connections at its end in any case.


### Get app details

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
app = client.app("com.spotify.music", lang="en", country="us")

print(app.title)
print(app.score, app.score_text)
print(app.price, app.currency)
print(app.developer, app.developer_email)
print(app.installs, app.min_installs, app.max_installs)
print(app.released_at, app.updated)
print(app.screenshots[:3])
```

Returns an `AppDetails` model (extends `AppOverview`). Besides the texts, numbers and images of the listing it has:

- `data_safety`: the declaration of the developer about shared and collected data
- `permissions`, `signing_certificates`, `target_sdk`, `min_sdk` and `version`
- `countries` where the app is offered, `availability`, `wear_os` and `pc_version`
- `price`, `sale`, `in_app_price_range`, `contains_ads` and `in_play_pass`
- `released_at`, the exact time of the release, and `released`, its day in California as a text in the requested language. Both are `None` in pre-registration and for a few other apps
- `chart_rank`, `tags`, `children`, `content_descriptors` and `is_government`
- `developer_id`, `developer_legal`, `developer_phone` and other contacts

A field is `None` or empty when Google sends nothing for it. Numbers are `None` then too, never 0: an app without ratings has `None` in `score`, `ratings` and `histogram`. Many fields depend on the country. When Google translated the description by machine, `description` has the translation, and `description_translation` the original.

Google refuses the details call at times. Then the page of the website is read instead, and `from_web_page` is `True`. The page has no `data_safety`, `signing_certificates`, `countries` and `wear_os`.


### Get details of many apps

```python
from google_play_scraper import GooglePlayClient, GooglePlayError

client = GooglePlayClient()
app_ids = ["com.spotify.music", "com.example.missing.app"]

for app_id, app in zip(app_ids, client.apps(app_ids)):
    if isinstance(app, GooglePlayError):
        print(app_id, "failed:", app)
    else:
        print(app_id, app.title)
```

One request has up to 50 apps. The result has one entry for each ID, in the same order. An app that is missing or cannot be read is an error in its place, not an exception.

When Google refuses the details of an app, its page is read instead, with one more request for each such app. A rate limit, a lost connection, three HTTP errors in a row, or ten pages in a row without readable data end the whole call. All details that have arrived stay in the result, and every other app gets the last error.


### Search

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
apps = client.search("timer", num=100, price="all", lang="en", country="us")
for a in apps:
    # a is AppOverview
    print(a.app_id, a.title, a.score)
```

`price` can be one of: `"all"` (default), `"free"`, `"paid"`. Anything else raises `ValueError`.

`num` caps the results. Google returns at most about 250 apps for a term, 50 with each request.

A featured app, which Play shows above the ordinary results for some terms, comes first. Apps are deduplicated by ID before applying `num`. The order is not a guaranteed ranking on every user's device; country, language and personalization can affect it.


### List collections

```python
from google_play_scraper import GooglePlayClient, Collection, Category, Age

client = GooglePlayClient()

top_free_tools = client.list(
    collection=Collection.TOP_FREE,
    category=Category.TOOLS,
    num=50,
    lang="en",
    country="us",
)

for app in top_free_tools:
    print(app.title, app.score)
```

A chart has at most 200 apps. Besides `TOP_FREE`, `TOP_PAID` and `GROSSING` there are `TOP_NEW_FREE`, `TOP_NEW_PAID` and `TRENDING`. `age` works with the `FAMILY` categories. A category or chart that the enums do not have can be passed as plain text; an unknown one is usually an empty list.


### Similar apps and developers

```python
from google_play_scraper import AppCluster, GooglePlayClient

client = GooglePlayClient()
similar = client.similar("com.mojang.minecraftpe", num=50)
siblings = client.similar("com.mojang.minecraftpe", AppCluster.SAME_DEVELOPER)

developer_id = client.app("com.google.android.apps.maps").developer_id
if developer_id:
    apps = client.developer_apps(developer_id, num=100)
    profile = client.developer(developer_id)
```

Developers are found by the numeric ID, which only the app details have. Google lists at most about 150 apps of a developer, and only those of the country. An unknown ID gives an empty list. `developer()` returns `None` for the many developers without a branded page.


### Reviews with pagination

```python
from google_play_scraper import GooglePlayClient, Sort

client = GooglePlayClient()

reviews, next_token = client.reviews(
    app_id="com.whatsapp",
    sort=Sort.NEWEST,     # or Sort.RATING / Sort.HELPFULNESS
    num=100,              # number of reviews to fetch (up to a server-side limit)
    lang="en",
    country="us",
)
```

`client.reviews` returns a tuple of `(reviews: list[Review], next_token: str | None)`. To request the next page, pass the token to the next call:

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
reviews, next_token = client.reviews("com.whatsapp", num=100)
if next_token:
    more_reviews, next_token = client.reviews("com.whatsapp", num=100, pagination_token=next_token)
```


Reviews can be filtered:

```python
from google_play_scraper import DeviceType, GooglePlayClient, ReviewSentiment

client = GooglePlayClient()
app_id = "com.whatsapp"

client.reviews(app_id, score=1, device_type=DeviceType.TABLET)
client.reviews(app_id, sentiment=ReviewSentiment.CRITICAL, app_version_code=262510000)
client.reviews(app_id, device_codename="oriole")      # Build.DEVICE of a Pixel 6
client.reviews(app_id, keyword="battery", lang="de")  # German reviews
```

- Pass the same order and filters with a `pagination_token`. The token does not hold the filters.
- `keyword` works only with the country `us`; `lang` still selects the reviews.
- These pairs raise `ValueError`, because Google rejects them or ignores a part: `score` with `sentiment`, `device_type` with `device_codename`, and `keyword` with `app_version_code` or `Sort.RATING`.
- `num` can be from 1 to 4500.
- An app that does not exist has an empty list of reviews.


### One review and its history

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
reviews, _ = client.reviews("com.whatsapp", num=1)
review = client.review("com.whatsapp", reviews[0].id)
for version in client.review_history("com.whatsapp", review.id):
    print(version.date, version.score, version.text)
```

The versions are sorted newest first. About half of the histories have a date only for the current version.


### Events, stories and devices

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
for event in client.events("com.mojang.minecraftpe"):
    print(event.kind, event.title, event.start, event.end)
for story in client.stories("com.spotify.music"):
    print(story.title, story.url)
for details in client.device_details("com.spotify.music"):
    print(details.device, details.score, len(details.screenshots))
```

`device_details()` has one entry for every `DeviceType`. The rating is `None` when Google has none for the type.


### Store pages, promotions and categories

```python
from google_play_scraper import Category, DeviceType, GooglePlayClient, Promotion

client = GooglePlayClient()
for row in client.home(Category.GAME, device=DeviceType.TV, num=10):
    print(row.title, [app.title for app in row.apps])

games = client.promotion(Promotion.PRE_REGISTRATION_GAMES, num=100)

for info in client.categories():
    print(info.category, info.name, info.parent)
```

- Google composes the pages of `home()` anew for each visit. Do not use them as a ranking; `list()` reads the charts.
- Devices other than phones have only the pages `APPLICATION` and `GAME`, and a PC only `GAME`.
- Google does not document the promotions and can drop them at any time. Then the list is empty. Any ID from a link `https://play.google.com/store/apps/collection/<ID>` works as plain text.


### Sitemaps

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient(throttle_requests_per_second=2)
files = client.sitemap_index()
for page in client.sitemap(files[0]):
    if page.app_id:
        print(page.app_id)
```

This is the only source with all apps of the store. There are about 90,000 files of about 250 KB, together about 20 GB. A file lists about 400 pages, and about 50 of them are apps. File names change with every build of the catalogue, so read the index again before each run.


### Search suggestions

```python
from google_play_scraper import GooglePlayClient

client = GooglePlayClient()
suggestions = client.suggest("photo ed")
print(suggestions)
```


## Data models

All return types are validated Pydantic models that are easy to consume and serialize.

- `AppOverview`: the fields of the apps in all lists, such as `app_id`, `title`, `developer`, `score`, `price`, `installs`, `genre`, `description` and `screenshots`. `summary` and `developer_id` are only in the details, because Google leaves them out of the lists
- `AppDetails`: extends `AppOverview` with the complete data of `app()` and `apps()`
- `Review`: `score`, `text`, `date`, `user_name`, `thumbs_up`, `version`, `device_type`, `edited`, the reply of the developer, and answers to the questions of Google

Texts are plain text. `description_html` keeps the markup of a description. Dates are `datetime` values in UTC with a time zone; `date.astimezone()` converts one to the time zone of your system.

Enums have the value `UNKNOWN`, or the field is `None`, when Google sends something that this version does not know.

See `google_play_scraper/models.py` for full fields.


## Constants

Import enums to select what you need:

```python
from google_play_scraper import (
    Age, AppCluster, Category, Collection, DeviceType, Promotion, ReviewSentiment, Sort,
)
```

They are strings, so `"tablet"` works in place of `DeviceType.TABLET`. Only `Sort` has numbers: `"3"` and `3` work in place of `Sort.RATING`.


## Error handling

All errors of the library are a `GooglePlayError`:

- `AppNotFound`: there is no such app. Google gives the same answer for an app that is blocked in the country
- `ReviewNotFound`: the app has no such review
- `QuotaExceeded`: Google blocks the request with status 429 or 503 or with a captcha
- `NetworkError`: the connection failed or timed out
- `HttpStatusError`: any other HTTP status, with the number in `status_code`
- `RpcError`: Google rejected the call, with its status in `code`
- `ParsingError`: the answer has an unknown format, so Google may have changed it. An empty list means that Google sent an empty one

Invalid arguments raise `ValueError` before any request, also `None` or a number in place of a text. Only `apps()` raises `TypeError`, when it gets one ID in place of a list. Single entries that cannot be read are skipped with a warning in the `google_play_scraper` logger.

Handle errors explicitly:

```python
from google_play_scraper import GooglePlayClient
from google_play_scraper import AppNotFound, GooglePlayError

client = GooglePlayClient()
try:
    app = client.app("com.nonexistent.app")
except AppNotFound:
    print("App not found")
except GooglePlayError as e:
    print("General error:", e)
```


## Configuration, proxies, and rate limiting

- Locale/country: set defaults via `GooglePlayClient(country=..., lang=...)` and override per call
- Rate limiting: `throttle_requests_per_second` to avoid temporary blocking. It also spaces out parallel calls, for example with `asyncio.gather` or from several threads. Synchronous and asynchronous calls of a client share one limit, and each client has its own. In the thread of a running event loop use the `a*` methods: a synchronous call there waits for its turn behind all other calls and blocks the loop
- Timeout: `timeout` is the longest wait in seconds for a connection, and for each part of an answer. When it ends, the call raises `NetworkError`. Parallel calls that wait for a free connection have no limit
- Retries: `retries` is how often a request is sent again after a timeout, a lost connection or the HTTP status 500, 502 or 504, with a growing pause. The default is 0. A request that Google blocks is never repeated, and one with an invalid certificate neither
- Proxies: `proxies` has the address of a proxy under `https` or `all`, for example `{"https": "http://user:password@host:port"}`. An entry for `http` is allowed, but alone it is an error, because Google Play uses only `https`. Any other key raises `ValueError`, so that no request goes out without the proxy by mistake. SOCKS needs `pip install "httpx[socks]"`
- Proxies of the environment: without `proxies`, variables such as `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY` are used. With `proxies` they are ignored. The synchronous methods read them when the client is created, and the asynchronous ones at their first request in each event loop, so keep them set
- SSL: set `verify_ssl=False` only for troubleshooting. It also works with a proxy given in `proxies`. `SSL_CERT_FILE` and `SSL_CERT_DIR` name your own certificates


## Best practices and Notes

- Use conservative `throttle_requests_per_second` and caching when scraping at scale
- This library is for educational and research purposes; use it responsibly
- API responses and page structures can change without notice; pin versions and add monitoring


### robots.txt

The [robots.txt](https://play.google.com/robots.txt) of Google Play disallows the path `/_` for all robots. Almost every call of this library goes to `/_/PlayStoreUi/data/batchexecute`. The file also disallows `/store/search`, the page that `search()` reads when Google refuses its call.

Only these requests go to other paths, which it allows:

- `sitemap_index()` and `sitemap()`
- the page of an app under `/store/apps/details`, which `app()` and `apps()` read when Google refuses their call

This was the state in December 2026. Read the file and the Terms of Service of Google Play, and decide yourself whether and how you use this library.


## Examples and demos

See the `demo/` directory for runnable examples.

Each one is in `demo/sync/` and in `demo/async/`:

- `demo_app.py` — fetch app details
- `demo_apps.py` — fetch the details of many apps
- `demo_app_page.py` — events, stories and devices of an app
- `demo_search.py` — search apps
- `demo_list.py` — list collections and categories
- `demo_similar.py` — similar apps and others of the same developer
- `demo_developer.py` — profile and apps of a developer
- `demo_reviews.py` — fetch reviews with pagination
- `demo_review_filters.py` — filter reviews and read the history of one
- `demo_suggest.py` — query suggestions
- `demo_store.py` — home page, promotions and categories
- `demo_sitemap.py` — read the sitemaps of the catalogue

Run with:

```
python -m demo.sync.demo_app
python -m demo.async.demo_app
```


## Links

- PyPI: https://pypi.org/project/play-store-scraper-ng/
- Source: https://github.com/RankoR/google-play-scraper
- Issues: https://github.com/RankoR/google-play-scraper/issues


## Contributing

PRs and issues are welcome! Please run the tests and the type checks locally before submitting changes:

```
pip install --upgrade pip
pip install -e . --group dev
pytest
mypy
```


## License

MIT License. See `LICENSE`.
