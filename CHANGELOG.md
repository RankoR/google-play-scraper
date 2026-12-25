# Changelog

## 0.2.1 (2026-12-25)

- `throttle_requests_per_second` also limits parallel calls, from asyncio tasks and from threads.
  They all waited for the same time and then sent their requests at once.
- `GooglePlayClient` can be closed: `close()` and `with` for the synchronous methods, `aclose()`
  and `async with` for all connections. A client that is never closed works as before.
- New `Category.AI_GLASSES`. `categories()` returned it as plain text.
- Python 3.15 is supported.

## 0.2.0 (2026-12-25)

### Breaking changes

- The results of `search()` and `list()` have the full description in `description` and
  `description_html`. It was in `summary`, which is `None` there now.
- Descriptions, summaries and release notes are plain text: entities are decoded and markup is
  removed. `description_html` keeps the original. Do not decode them yourself anymore.
- `developer_id` is always the numeric ID. It was the name for a developer without a page of their
  own. The link is in the new `developer_url`.
- `price` is `None` when Google sends no price. It was 0.0.
- `available` is `False` for applications in pre-registration, and `None` when Google sends no
  known status. It was `True` for both. The new `availability` tells the cases apart.
- An answer in an unknown format raises `ParsingError`. It was an empty list, or `AppNotFound` for
  application details.
- A call that Google Play rejects raises the new `RpcError` with the status in `code`. It was an
  empty list.
- `reviews()` accepts a `num` from 1 to 4500, the most that Google allows, and raises `ValueError`
  otherwise. A larger number gave an empty page without an error.
- An empty search term, an ID with a space and an unknown age range raise `ValueError`.

### New methods

Each one has an asynchronous twin with the prefix `a`.

- `apps()` for the details of many applications, 50 with each request.
- `similar()` for the similar applications of an application, or with `AppCluster.SAME_DEVELOPER`
  for others of the same developer.
- `developer_apps()` for the applications of a developer, and `developer()` for the profile. Both
  take the numeric ID.
- `review()` for one review by its ID, and `review_history()` for all its versions. A missing
  review raises the new `ReviewNotFound`.
- `home()` for the rows of the home pages and the category pages, also for the store of another
  device type.
- `promotion()` for lists such as the games in pre-registration or in early access.
- `events()` for the events, offers and major updates of an application.
- `stories()` for the editorial stories that feature an application.
- `device_details()` for the rating, the screenshots and the integrations of an application on each
  type of device.
- `categories()` for the menu of the store, with localized names.
- `sitemap_index()` and `sitemap()` for the sitemaps of the whole catalogue.

### New fields and options

- The results of `search()` and `list()` have `genre`, `installs`, `content_rating`,
  `header_image`, `screenshots`, `video`, `price` and `currency`.
- All applications have `sale`, `in_app_price_range` and `in_play_pass`.
- The details have:
  - `data_safety`: shared and collected data, its purposes, and the security practices.
  - `permissions`, in the groups of the website.
  - `signing_certificates` with the SHA-1 and SHA-256 fingerprints.
  - `target_sdk`, `min_sdk`, `countries`, `wear_os` and `pc_version`.
  - `chart_rank`, `tags`, `content_descriptors`, `interactive_elements`, `children` with the
    approval by teachers, and `is_government`.
  - `developer_phone`, `developer_legal` and `contains_ads`.
  - `description_translation` when Google Play sends its machine translation of a description. It
    has both languages and the original text; `description` has the translation.
  - `from_web_page`, which tells that Google refused the details call and that the page of the
    website was read instead.
- `reviews()` has the filters `score`, `sentiment`, `device_type`, `device_codename`,
  `app_version_code` and `keyword`. Pairs that Google does not combine raise `ValueError`.
- Reviews have `device_type`, `edited`, `answers` and `reply_author`.
- New charts `Collection.TOP_NEW_FREE`, `TOP_NEW_PAID` and `TRENDING`, six `Category.FAMILY_*`
  themes and `Category.ANDROID_AUTO`.
- New errors `NetworkError` and `HttpStatusError` with the status in `status_code`; both are a
  `GooglePlayError` as before. HTTP status 404 is an `AppNotFound` only for application details.
- `ParsingError` and `QuotaExceeded` can be imported from `google_play_scraper`.

### Fixes

- `search()` returns up to about 250 results. It stopped at about 30, whatever `num` was.
- Fields that Google sends in the folded form of a record are read. Most applications lost some of
  their details, such as `updated` and `version`, without an error.
- A missing or invalid optional value no longer fails the whole application or review page. Details
  of applications in pre-registration raised a `ValidationError` of pydantic. `installs` and
  `description` are `None` when Google sends none.
- The `age` of `list()` has an effect: it was sent where Google does not read it.
- `developer_address` falls back to the address of the legal entity.
- `title` of a review is filled when Google sends one.
- A redirect to the captcha page of Google raises `QuotaExceeded`.
- Entries that cannot be read are skipped with a warning in the `google_play_scraper` logger.
