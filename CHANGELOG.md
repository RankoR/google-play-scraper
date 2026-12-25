# Changelog

## 0.3.0 (2026-12-26)

Version 0.2.1 was never published. Its changes are part of this version.

### Breaking changes

- `lang` and `country` are passed only by name, in all methods. So is everything after `app_id` in
  `reviews()`, and every option of `GooglePlayClient`. Write `client.app("com.whatsapp", lang="de")`
  in place of `client.app("com.whatsapp", "de")`.
- All dates are in UTC and have a time zone. They were in the local time zone of the system,
  without one. Python does not compare the two kinds: use `datetime.now(timezone.utc)` in place of
  `datetime.now()`, and `date.astimezone()` where you need the local time. Convert stored dates of
  older versions before you compare them: loaded from JSON, they still have no time zone.
- `min_installs`, `max_installs`, `ratings`, `reviews` and `histogram` of `AppDetails` are `None`
  when Google sends no value. They were 0, or a histogram of zeros. Check for `None` before you
  calculate with them, or write `app.ratings or 0`.
- `AppDetails.comments` is removed. It was always empty. Remove it from your code, and use
  `reviews()` for the reviews.
- `proxies` accepts only the keys `http`, `https` and `all`. Any other key, an empty address, and
  `http` without `https` or `all` raise `ValueError`. Such entries were ignored, and the requests
  went out without the proxy. Correct them, or pass `None` to use no proxy. An invalid address is
  always a `ValueError` too; it was also an `httpx.InvalidURL` or an `AttributeError`. An address is
  a text: an `httpx.Proxy` also worked, although the type did not allow it.
- With `proxies`, the client ignores the proxy variables of the environment. `NO_PROXY` could turn
  the given proxy off. If you need these variables, set `HTTPS_PROXY` too and leave out `proxies`.
- `search()` raises `ValueError` for a `price` other than `"all"`, `"free"` and `"paid"`. It
  searched all prices, for example with `"Free"`. Correct the text.
- An invalid argument raises `ValueError` before any request, also one of a wrong type, such as
  `None` for an ID or `2.5` for `num`, and also with `num=0`. Some were sent to Google, and others
  raised `AttributeError`. Check values that can be `None`, such as `developer_id`, before the call.
  An empty text for `lang`, `country`, `age`, `sentiment`, `device_type` or `pagination_token` is
  invalid too: use `None`. One ID in place of a list for `apps()` is still a `TypeError`.
- The methods that return lists, and `reviews()`, raise `ParsingError` for more answers in an
  unknown format. They returned an empty list, and `reviews()` also a token, so that a loop over the
  pages never ended. Handle `GooglePlayError` in such loops. A real empty answer is still an empty
  list. `categories()` also raises it when it can read no link of a section, which it left out.
- `throttle_requests_per_second` is one limit for the synchronous and the asynchronous calls of a
  client together. They were counted separately. A negative number raises `ValueError`. In the
  thread of a running event loop, a synchronous call now waits behind all asynchronous calls and
  blocks the loop. Use the `a*` methods there.
- `verify_ssl` accepts only `True` and `False`. A path or an `ssl.SSLContext` also worked, although
  the type did not allow it. Set `SSL_CERT_FILE` to trust your own certificates.
- The asynchronous methods need asyncio. Without a throttle they also ran under trio before
  Python 3.14.
- The models do not turn texts such as `5,000,000+` or `4,5` into numbers anymore, and an invalid
  number raises a `ValidationError` of pydantic. It became 0. This matters only if you create the
  models yourself.

### New fields and options

- `timeout` of `GooglePlayClient`: how many seconds to wait for a connection and for data. The
  default is 30; it was always 5. Pass `timeout=5` to keep that.
- `retries` of `GooglePlayClient`: how often a request is sent again after a timeout, a lost
  connection or the HTTP status 500, 502 or 504, with a growing pause. The default is 0. A request
  that Google blocks is never repeated.
- The key `all` of `proxies`, for one proxy for everything.
- `GooglePlayClient` can be closed: `close()` and `with` for the synchronous methods, `aclose()`
  and `async with` for all connections. A client that is never closed works as before.
- `AppDetails.released_at`: the exact time of the release. `released` has only a text.
- `Category.AI_GLASSES`. `categories()` returned it as plain text.
- Python 3.15 is supported.

### Fixes

- `throttle_requests_per_second` also limits parallel calls, from asyncio tasks and from threads.
  They all waited for the same time and then sent their requests at once.
- `verify_ssl=False` also works with a proxy.
- A client works in any number of event loops, for example with several calls of `asyncio.run()` or
  in several threads. The second one raised `RuntimeError`.
- Many parallel calls wait for a free connection as long as they need. They failed with a
  `NetworkError` after 5 seconds, although the server answered.
- `NetworkError` always names the error of `httpx`. Its text was often empty.
- `apps()` keeps all details that have arrived when Google blocks the pages of other apps. It also
  stops after ten pages in a row without readable data; it read one page for every app. Its errors
  no longer keep whole pages in memory.
- One app that cannot be read is a `ParsingError` in the result of `apps()`. An unexpected value
  could make the whole call fail.
- An unexpected error while an answer is read is a `ParsingError`. It was, for example, a
  `ValueError`.
- A link that cannot be read costs only this link, or the one entry that needs it. It made the whole
  call fail.
- An app is no longer reported as `AppNotFound` only because its page has the words "not found" or
  "We're sorry".
- Paragraphs, headings and list entries of a description start on a new line. They ran together with
  the text before them.
- `content_descriptors` and `interactive_elements` have no HTML entities anymore.
- The names of the PC requirements end without a colon in French and Chinese too.
- A known category is a `Category` also after a model was written to JSON and read again.
- Texts with unusual line separators, such as U+2028, no longer break an answer.
- Tags, notes of teachers and links for the deletion of data are also read when Google sends them in
  its short form.
- The type hints accept `None` for all optional arguments, so a loop over the pages of `reviews()`
  passes mypy.
- `sort` of `reviews()` allows numbers, as `3` or `"3"`, also in its type. They already worked, but
  `keyword` with `sort=3`, which is `Sort.RATING`, was not rejected.
- `httpx` 1.0, which is in development, is excluded: the import of this library fails with it.
- The README explains the conflict with the package `google-play-scraper`, which installs its files
  into the same folder, and what `robots.txt` of Google Play disallows.
- The source distribution has no tests. It had one file of them, which could not run.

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
