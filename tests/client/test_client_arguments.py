"""The checks of all arguments, which run before the first request."""

import pytest

from google_play_scraper import Category, Sort
from tests.fixtures import cluster, empty_rpc, promotion_rpc
from tests.play import FakePlay

APP = {"app_id": "com.example.app"}
DEVELOPER = {"developer_id": "1000000000000000001"}

# A call with valid arguments for each method.
CALLS = {
    "app": APP,
    "search": {"term": "example"},
    "list": {},
    "reviews": APP,
    "review": {**APP, "review_id": "review-1"},
    "review_history": {**APP, "review_id": "review-1"},
    "suggest": {"term": "example"},
    "similar": APP,
    "developer_apps": DEVELOPER,
    "developer": DEVELOPER,
    "sitemap": {"file": "https://play.google.com/sitemaps/example-0.xml.gz"},
    "home": {},
    "promotion": {"promotion": "example"},
    "events": APP,
    "stories": APP,
    "device_details": APP,
}

NO_TEXTS = [None, 5, True, b"example", ["example"], "", "  "]
NO_IDS = [*NO_TEXTS, "two words", "line\n"]
NO_NUMBERS = [None, "5", 2.5, 5.0, True, [5]]
NO_ENUM_VALUES = [5, True, ["example"], "", "example"]

INVALID = [
    *((method, "app_id", NO_IDS) for method, arguments in CALLS.items() if "app_id" in arguments),
    *((method, "developer_id", [*NO_IDS, "Example"]) for method in ("developer", "developer_apps")),
    *((method, "review_id", NO_TEXTS) for method in ("review", "review_history")),
    *((method, "term", NO_TEXTS) for method in ("search", "suggest")),
    *(
        (method, "num", NO_NUMBERS)
        for method in ("search", "list", "similar", "developer_apps", "home", "promotion")
    ),
    *((method, "category", NO_TEXTS) for method in ("list", "home")),
    ("list", "collection", NO_TEXTS),
    ("promotion", "promotion", NO_TEXTS),
    ("list", "age", NO_ENUM_VALUES),
    ("home", "age", NO_ENUM_VALUES),
    ("home", "device", [None, *NO_ENUM_VALUES]),
    ("similar", "cluster", [None, *NO_ENUM_VALUES]),
    ("search", "price", [None, 0, 1, True, ["free"], "", "Free", "FREE", "free ", "unknown"]),
    ("sitemap", "file", NO_TEXTS),
    ("reviews", "num", [*NO_NUMBERS, 0, -1, 4501]),
    ("reviews", "sort", [None, 0, 4, 3.0, True, "", "0", "RATING", "rating", [3]]),
    ("reviews", "score", [0, 6, "5", 2.0, True, [1]]),
    ("reviews", "app_version_code", [0, -1, 2**31, "1", 1.0, True, [1]]),
    ("reviews", "pagination_token", [5, True, b"TOKEN", ["TOKEN"], "", " "]),
    ("reviews", "keyword", NO_TEXTS[1:]),
    ("reviews", "device_codename", NO_TEXTS[1:]),
    ("reviews", "sentiment", NO_ENUM_VALUES),
    ("reviews", "device_type", NO_ENUM_VALUES),
]


@pytest.mark.parametrize(
    "method, argument, value",
    [(method, argument, value) for method, argument, values in INVALID for value in values],
)
def test_an_invalid_argument_is_rejected_without_a_request(play, method, argument, value):
    with pytest.raises(ValueError):
        getattr(play, method)(**{**CALLS[method], argument: value})
    assert play.requests == []


@pytest.mark.parametrize("app_id", NO_IDS)
def test_one_invalid_id_among_others_is_rejected_without_a_request(play, app_id):
    with pytest.raises(ValueError, match="app_id"):
        play.apps(["com.example.app", app_id])


@pytest.mark.parametrize(
    "method, argument, value, text",
    [
        ("search", "term", None, "term cannot be empty"),
        ("search", "term", 5, "term must be text: 5"),
        ("app", "app_id", "two words", "app_id cannot be empty or contain spaces: 'two words'"),
        ("developer", "developer_id", 7, "developer_id must be text: 7"),
        ("developer", "developer_id", "Example", "must be the numeric ID of the developer"),
        ("list", "num", True, "num must be a whole number: True"),
        ("reviews", "num", 4501, "num must be between 1 and 4500"),
        ("reviews", "score", "5", "score must be between 1 and 5"),
        ("search", "price", "Free", "price must be all, free or paid: 'Free'"),
        ("sitemap", "file", None, "file must be https://play.google.com/sitemaps/"),
    ],
)
def test_the_message_names_the_argument(method, argument, value, text):
    with pytest.raises(ValueError) as caught:
        getattr(FakePlay(use_async=False), method)(**{**CALLS[method], argument: value})
    assert text in str(caught.value)


@pytest.mark.parametrize(
    "method, arguments",
    [
        ("search", {"price": "Free"}),
        ("list", {"age": "AGE_RANGE9"}),
        ("list", {"collection": None}),
        ("similar", {"cluster": "example"}),
        ("home", {"device": "fridge"}),
        ("promotion", {"promotion": ""}),
    ],
)
def test_a_limit_without_results_does_not_hide_an_invalid_argument(play, method, arguments):
    with pytest.raises(ValueError):
        getattr(play, method)(**{**CALLS[method], "num": 0, **arguments})


@pytest.mark.parametrize("sort", [Sort.RATING, "3", 3])
def test_every_form_of_an_order_is_sent_and_checked_alike(play, sort):
    play.answer(empty_rpc("UsvDTd")).reviews(**APP, sort=sort)
    assert play.requests[0].calls[0].arguments[2][1] == 3
    with pytest.raises(ValueError, match="Sort.RATING"):
        play.reviews(**APP, sort=sort, keyword="word")


def test_unknown_charts_categories_and_promotions_are_sent(play):
    play.answer(empty_rpc("vyAe2"), empty_rpc("w3QCWb"), promotion_rpc(cluster("com.example.one")))
    play.list("future_chart", "FUTURE_CATEGORY")
    play.home("FUTURE_CATEGORY")
    play.promotion("future_promotion", num=1)
    chart, home, promotion = (request.calls[0].arguments[0] for request in play.requests)
    assert chart[2] == [2, "future_chart", "FUTURE_CATEGORY"]
    assert home[2] == "FUTURE_CATEGORY"
    assert promotion[2] == [["future_promotion", 2]]


def test_a_plain_text_is_the_same_category(play):
    play.answer(empty_rpc("w3QCWb"), empty_rpc("w3QCWb"))
    play.home("FAMILY", age="AGE_RANGE1")
    play.home(Category.FAMILY, age="AGE_RANGE1")
    assert play.requests[0] == play.requests[1]
