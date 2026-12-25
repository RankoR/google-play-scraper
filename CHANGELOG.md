# Changelog

## 0.2.0 (unreleased)

- Descriptions, summaries and release notes are plain text: entities are decoded and markup is
  removed. `description_html` keeps the original. **Breaking** if you decoded them yourself.
- The results of `search()` and `list()` have the full description in `description` and
  `description_html`. It was in `summary`, which is `None` there now. **Breaking**
- When Google Play sends its machine translation of a description, `description` holds it. The new
  `description_translation` marks this, with both languages and the original text.
- An answer in an unknown format raises `ParsingError`. It was an empty list, or `AppNotFound` for
  application details. **Breaking**
- New method `apps()` for the details of many applications, 50 with each request.
- New method `similar()` for the similar applications of an application, or with
  `AppCluster.SAME_DEVELOPER` for others of the same developer.
- New methods `developer_apps()` for the applications of a developer, and `developer()` for the
  profile. Both take the numeric ID.
- New methods `review()` for one review by its ID, and `review_history()` for all its versions. A
  missing review raises the new `ReviewNotFound`.
- New methods `sitemap_index()` and `sitemap()` for the sitemaps of the whole catalogue.
- New method `categories()` for the menu of the store, with localized names.
- New method `home()` for the rows of the home pages and the category pages, also for the store
  of another device type.
- New method `promotion()` for lists such as the games in pre-registration or in early access.
- New method `events()` for the events, offers and major updates of an application.
- New method `stories()` for the editorial stories that feature an application.
- New method `device_details()` for the rating, the screenshots and the integrations of an
  application on each type of device.
- `app()` uses the same call as `apps()`. The page of the website is read only when Google refuses it;
  `from_web_page` tells that. An ID with a space raises `ValueError`.
- The results of `search()` and `list()` have `genre`, `installs`, `content_rating`,
  `header_image`, `screenshots` and `video`.
- New fields `sale`, `in_app_price_range` and `in_play_pass` of all applications, and `contains_ads`
  of the details. The results of `search()` and `list()` have `price` and `currency` too.
- New fields of the details:
  - `data_safety`: shared and collected data, its purposes, and the security practices.
  - `permissions`, in the groups of the website.
  - `signing_certificates` with the SHA-1 and SHA-256 fingerprints.
  - `target_sdk`, `min_sdk`, `countries`, `wear_os` and `pc_version`.
  - `chart_rank`, `tags`, `content_descriptors`, `interactive_elements`, `children` with the
    approval by teachers, and `is_government`.
  - `developer_phone` and `developer_legal`.
- `price` is `None` when Google sends no price. It was 0.0. **Breaking**
- `search()` returns up to about 250 results. It stopped at about 30, whatever `num` was. An empty
  term raises `ValueError`.
- New errors `NetworkError` and `HttpStatusError` with the status in `status_code`; both are a
  `GooglePlayError` as before. HTTP status 404 is an `AppNotFound` only for application details.
- A redirect to the captcha page of Google raises `QuotaExceeded`.
- A call that Google Play rejects raises the new `RpcError` with the status in `code`. It was an
  empty list. **Breaking**
- `reviews()` accepts a `num` from 1 to 4500, the most that Google allows, and raises `ValueError`
  otherwise. A larger number gave an empty page without an error. **Breaking**
- `reviews()` has the filters `score`, `sentiment`, `device_type`, `device_codename`,
  `app_version_code` and `keyword`. Pairs that Google does not combine raise `ValueError`.
- New fields `device_type`, `edited`, `answers` and `reply_author` of a review.
- The `age` of `list()` has an effect: it was sent where Google does not read it. An unknown age
  range raises `ValueError`.
- New charts `Collection.TOP_NEW_FREE`, `TOP_NEW_PAID` and `TRENDING`, six `Category.FAMILY_*`
  themes and `Category.ANDROID_AUTO`.
- Fields that Google sends in the folded form of a record are read. Most applications lost some of
  their details, such as `updated` and `version`, without an error.
- A missing or invalid optional value no longer fails the whole application or review page. Details
  of applications in pre-registration raised a `ValidationError` of pydantic. `installs` and
  `description` are `None` when Google sends none.
- `available` is `False` for applications in pre-registration, and `None` when Google sends no
  known status. It was `True` for both. The new `availability` tells the cases apart. **Breaking**
- `developer_id` is always the numeric ID. It was the name for a developer without a page of their
  own. The link is in the new `developer_url`. **Breaking**
- `developer_address` falls back to the address of the legal entity.
- `title` of a review is filled when Google sends one.
- `ParsingError` and `QuotaExceeded` can be imported from `google_play_scraper`.
- Entries that cannot be read are skipped with a warning in the `google_play_scraper` logger.
