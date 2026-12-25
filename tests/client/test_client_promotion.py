import pytest

from google_play_scraper import HttpStatusError, ParsingError, Promotion, RpcError
from tests.fixtures import (
    card, chart_rpc, cluster, fold, image, next_page_rpc, promotion_rpc, rejected_rpc, rpc,
    search_section,
)

FIELDS = [[1, 10, 14, 20, 52, 69, 73, 79, 80, 95, 96, 97, 101]]
PAGE = [
    [8, [20, 200]],
    None,
    None,
    [1, 122],
    [None, None, None, [[[[7, 1], FIELDS], [[7, 122], FIELDS]]]],
    None,
    None,
    [[[1, 2], [10, 8, 9]]],
]


def ids(apps):
    return [app.app_id for app in apps]


def plain(*app_ids, token=None):
    return cluster(*app_ids, token=token)


def with_screenshots(*app_ids, token=None):
    return search_section([card(app_id) for app_id in app_ids], token)


@pytest.mark.parametrize("first", [plain, with_screenshots])
@pytest.mark.parametrize("second", [plain, with_screenshots])
def test_reads_both_layouts_on_every_page(play, first, second):
    play.answer(
        promotion_rpc(first("com.example.one", token="NEXT")),
        next_page_rpc(second("com.example.two", "com.example.three", token="UNUSED")),
    )
    apps = play.promotion(Promotion.EARLY_ACCESS_GAMES, num=2, lang="pt", country="br")
    assert ids(apps) == ["com.example.one", "com.example.two"]
    one, two = play.requests
    assert one.params == {"rpcids": "WY8VIe", "hl": "pt", "gl": "br"}
    name = "promotion_30029b2_earlyaccessgames"
    assert one.calls[0].arguments == [[None, PAGE, [[name, 2]]], [1]]
    assert two.params == {"rpcids": "qnKhOb", "hl": "pt", "gl": "br"}
    assert two.calls[0].arguments == [[None, PAGE, None, "NEXT"], [1]]


def test_the_cards_read_like_those_of_a_chart(play):
    play.answer(
        promotion_rpc(plain("com.example.one")),
        promotion_rpc(fold(with_screenshots("com.example.one"), 0)),
        chart_rpc([card("com.example.one")]),
    )
    apps = [play.promotion("a"), play.promotion("b"), play.list()]
    assert apps[0] == apps[1] == apps[2]


def test_the_header_image_that_google_appends_is_no_screenshot(play):
    entry = card("com.example.one")
    entry[2].append(image("https://example.test/header.png"))
    (app,) = play.answer(promotion_rpc(search_section([entry]))).promotion("a")
    assert [shot.path for shot in app.screenshots] == ["/shot-1.png", "/shot-2.png"]


def test_a_full_first_page_needs_no_second_request(play):
    play.answer(promotion_rpc(plain("com.example.one", "com.example.two", token="NEXT")))
    assert ids(play.promotion("a", num=1)) == ["com.example.one"]


def test_drops_duplicates_and_ends_when_a_page_adds_nothing(play):
    play.answer(
        promotion_rpc(plain("com.example.one", token="PAGE_2")),
        next_page_rpc(plain("com.example.one", "com.example.two", token="PAGE_3")),
        next_page_rpc(plain("com.example.two", token="PAGE_4")),
    )
    assert ids(play.promotion("a")) == ["com.example.one", "com.example.two"]


def test_an_unknown_promotion_is_empty_also_when_its_page_is_folded(play):
    page = [{"4": [], "5": False, "6": ["TRACKING"]}]
    assert play.answer(rpc("WY8VIe", [None, page])).promotion("promotion_unknown") == []


@pytest.mark.parametrize("section", [plain(), search_section([])])
def test_an_empty_list_of_cards_is_empty(play, section):
    assert play.answer(promotion_rpc(section)).promotion("a") == []


def test_unreadable_cards_are_skipped_when_others_are_readable(play):
    section = search_section([["moved"], card("com.example.one")])
    assert ids(play.answer(promotion_rpc(section)).promotion("a")) == ["com.example.one"]


@pytest.mark.parametrize(
    "answer",
    [
        rpc("WY8VIe", []),
        rpc("WY8VIe", [None, []]),
        rpc("WY8VIe", [None, [None, []]]),
        promotion_rpc([{"30": ["moved"]}]),
        promotion_rpc(search_section([["moved"]])),
    ],
)
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(answer).promotion("a")


@pytest.mark.parametrize(
    "answer, error",
    [
        (500, HttpStatusError),
        (rejected_rpc("qnKhOb", 5), RpcError),
        (rpc("qnKhOb", []), ParsingError),
        (rpc("qnKhOb", [[None, "moved"]]), ParsingError),
        (next_page_rpc(search_section([["moved"]])), ParsingError),
    ],
)
def test_a_failed_next_page_is_an_error(play, answer, error):
    play.answer(promotion_rpc(plain("com.example.one", token="NEXT")), answer)
    with pytest.raises(error):
        play.promotion("a")


def test_an_empty_name_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="promotion"):
        play.promotion(" ")


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.promotion("a", num=num) == []
