"""The values of Google behind the names of this library, as they are sent.

They are plain text here on purpose. A wrong one gives an empty or another list, not an error.
"""

import pytest

from google_play_scraper import (
    Age, Category, Collection, DeviceType, Promotion, ReviewSentiment, Sort,
)
from tests.fixtures import app_record, batch_rpc, empty_rpc
from tests.play import FakePlay


def sent(play, answer, method, *arguments, **options):
    """Calls a method and returns the arguments of its request."""
    getattr(play.answer(answer), method)(*arguments, **options)
    return play.requests[-1].calls[0].arguments


def test_collections(play):
    answer = empty_rpc("vyAe2")
    assert {name.name: sent(play, answer, "list", name)[0][2][1] for name in Collection} == {
        "TOP_FREE": "topselling_free",
        "TOP_PAID": "topselling_paid",
        "GROSSING": "topgrossing",
        "TOP_NEW_FREE": "topselling_new_free",
        "TOP_NEW_PAID": "topselling_new_paid",
        "TRENDING": "movers_shakers",
    }


def test_age_ranges(play):
    numbers = {"FIVE_UNDER": 2, "SIX_EIGHT": 3, "NINE_UP": 4}
    chart, home = empty_rpc("vyAe2"), empty_rpc("w3QCWb")
    assert {age.name: sent(play, chart, "list", age=age)[0][2][3] for age in Age} == numbers
    assert {
        age.name: sent(play, home, "home", Category.FAMILY, age)[0][3] for age in Age
    } == numbers


def test_orders_of_reviews(play):
    answer = empty_rpc("UsvDTd")
    assert {
        order.name: sent(play, answer, "reviews", "com.example.app", sort=order)[2][1]
        for order in Sort
    } == {"NEWEST": 2, "RATING": 3, "HELPFULNESS": 1}


def test_sentiments_of_reviews(play):
    answer = empty_rpc("UsvDTd")
    assert {
        value.name: sent(play, answer, "reviews", "com.example.app", sentiment=value)[2][4][6]
        for value in ReviewSentiment
    } == {"POSITIVE": 1, "CRITICAL": 2}


def test_prices(play):
    answer = empty_rpc("lGYRle")
    assert {
        price: sent(play, answer, "search", "example", price=price)[0][7]
        for price in ("all", "free", "paid")
    } == {"all": [2, 0], "free": [2, 1], "paid": [2, 2]}


def test_device_types_of_reviews(play):
    answer = empty_rpc("UsvDTd")
    assert {
        device.name: sent(play, answer, "reviews", "com.example.app", device_type=device)[2][4][8]
        for device in DeviceType
    } == {
        "PHONE": 2, "TABLET": 3, "WATCH": 4, "CHROMEBOOK": 5, "TV": 6, "CAR": 7, "PC": 8, "XR": 9,
    }


def test_device_types_of_the_store_home(play):
    numbers = {}
    for device in DeviceType:
        rpc_id = "w3QCWb" if device == DeviceType.PHONE else "di6f4"
        target, _ = sent(play, empty_rpc(rpc_id), "home", Category.GAME, device=device)
        # The calls for phones and for computers have other forms.
        place = {DeviceType.PHONE: 1, DeviceType.PC: 2}.get(device, 3)
        numbers[device.name] = (play.requests[-1].params["rpcids"], target[place])
    assert numbers == {
        "PHONE": ("w3QCWb", 2),
        "TABLET": ("di6f4", 4),
        "WATCH": ("di6f4", 2),
        "CHROMEBOOK": ("di6f4", 5),
        "TV": ("di6f4", 1),
        "CAR": ("di6f4", 3),
        "PC": ("di6f4", 9),
        "XR": ("di6f4", 8),
    }


def test_device_types_of_the_details(play):
    record = [None, [None, None, app_record()]]
    play.answer(batch_rpc("Ws7gDc", dict.fromkeys(range(8), record)))
    devices = [details.device.name for details in play.device_details("com.example.app")]
    numbers = [call.arguments[5][1][0][5][1] for call in play.requests[0].calls]
    assert dict(zip(devices, numbers, strict=True)) == {
        "PHONE": 6, "TABLET": 4, "WATCH": 2, "CHROMEBOOK": 5, "TV": 1, "CAR": 3, "PC": 7, "XR": 8,
    }


def test_promotions(play):
    answer = empty_rpc("WY8VIe")
    assert {
        name.name: sent(play, answer, "promotion", name)[0][2] for name in Promotion
    } == {
        "PRE_REGISTRATION_GAMES": [["promotion_3000000d51_pre_registration_games", 2]],
        "EARLY_ACCESS_GAMES": [["promotion_30029b2_earlyaccessgames", 2]],
        "TABLET_APPS": [["promotion_beto_tablet_featured_apps", 2]],
        "CHROMEBOOK_APPS": [["promotion_apps_all_chrome_catchall_cluster_09022022", 2]],
        "WATCH_APPS": [["promotion_300309f_wearos_essentials", 2]],
        "WATCH_FACES": [
            ["promotion_apps_home_wear_category_page_new_and_trending_watch_faces", 2]
        ],
        "CAR_STREAMING": [["promotion_android_auto_embedded_streaming", 2]],
        "TV_GAMES": [["promotion_300177e_ATV_smerch_games", 2]],
        "PC_GAMES": [["promotion_battlestar_featured_games", 2]],
    }


CATEGORIES = """
    GAME FAMILY APPLICATION AI_GLASSES ANDROID_WEAR ART_AND_DESIGN AUTO_AND_VEHICLES BEAUTY
    BOOKS_AND_REFERENCE BUSINESS COMICS COMMUNICATION DATING EDUCATION ENTERTAINMENT EVENTS
    FINANCE FOOD_AND_DRINK HEALTH_AND_FITNESS HOUSE_AND_HOME LIBRARIES_AND_DEMO LIFESTYLE
    MAPS_AND_NAVIGATION MEDICAL MUSIC_AND_AUDIO NEWS_AND_MAGAZINES PARENTING PERSONALIZATION
    PHOTOGRAPHY PRODUCTIVITY SHOPPING SOCIAL SPORTS TOOLS TRAVEL_AND_LOCAL VIDEO_PLAYERS
    WATCH_FACE WEATHER GAME_ACTION GAME_ADVENTURE GAME_ARCADE GAME_BOARD GAME_CARD GAME_CASINO
    GAME_CASUAL GAME_EDUCATIONAL GAME_MUSIC GAME_PUZZLE GAME_RACING GAME_ROLE_PLAYING
    GAME_SIMULATION GAME_SPORTS GAME_STRATEGY GAME_TRIVIA GAME_WORD FAMILY_ACTION
    FAMILY_BRAINGAMES FAMILY_CREATE FAMILY_EDUCATION FAMILY_MUSICVIDEO FAMILY_PRETEND
    ANDROID_AUTO_PROJECTED
""".split()


@pytest.mark.parametrize("category, value", list(zip(Category, CATEGORIES, strict=True)))
def test_categories(category, value):
    # One name of this library is shorter than the ID.
    assert category.name == value.removesuffix("_PROJECTED")
    play = FakePlay(use_async=False).answer(empty_rpc("vyAe2"))
    play.list(category=category)
    assert play.requests[0].calls[0].arguments[0][2] == [2, "topselling_free", value]
