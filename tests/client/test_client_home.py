import pytest

from google_play_scraper import Age, Category, HttpStatusError, ParsingError, RpcError
from tests.fixtures import (
    card, chart_rpc, empty_rpc, fold, home_chart_block, home_row, home_rpc, pageless_rpc, put,
    rejected_rpc, rpc,
)

PAGE = [[8, [50, 50]], None, None, [1]]
NEXT_PAGE = [[8, [50, 50], None, "NEXT"], None, None, [1]]


def titles(rows):
    return [row.title for row in rows]


def rows_page(*names, token=None):
    return home_rpc(*(home_row(name, "com.example.app") for name in names), token=token)


def test_reads_the_rows(play):
    first = home_row("First row", "com.example.one", "com.example.two")
    second = put(home_row("Second row", "com.example.one"), [21, 1, 2], None)
    play.answer(home_rpc(first, fold(second, 0)), chart_rpc([card("com.example.one")]))
    one, two = play.home()
    assert (one.title, two.title) == ("First row", "Second row")
    assert [app.app_id for app in one.apps] == ["com.example.one", "com.example.two"]
    link = "https://play.google.com/store/apps/collection/cluster?gsr=X"
    assert (str(one.more_url), two.more_url) == (link, None)
    assert two.apps == play.list()


def test_a_row_can_be_without_applications(play):
    (row,) = play.answer(home_rpc(home_row("Empty row"))).home()
    assert row.apps == []


def test_asks_for_the_page_of_a_category(play):
    play.answer(rows_page("A"))
    play.home(Category.FAMILY, Age.SIX_EIGHT, lang="pt", country="br")
    (request,) = play.requests
    assert request.params == {"rpcids": "w3QCWb", "hl": "pt", "gl": "br"}
    assert request.calls[0].arguments == [[None, 2, "FAMILY", 3, PAGE, None, 2], [1, 1]]


@pytest.mark.parametrize(
    "device, number",
    [("tv", 1), ("watch", 2), ("car", 3), ("tablet", 4), ("chromebook", 5), ("xr", 8)],
)
def test_asks_for_the_store_of_a_device(play, device, number):
    play.answer(empty_rpc("di6f4")).home("GAME", device=device)
    (call,) = play.requests[0].calls
    assert (call.rpc_id, call.arguments) == ("di6f4", [[None, PAGE, None, number, "GAME"], [1, 1]])


def test_a_next_page_repeats_the_query(play):
    play.answer(
        home_rpc(home_row("A"), token="NEXT", rpc_id="di6f4"),
        home_rpc(home_row("B"), rpc_id="di6f4"),
    )
    assert titles(play.home(Category.GAME, device="pc")) == ["A", "B"]
    first, second = (request.calls[0].arguments for request in play.requests)
    assert first == [[[None, None, None, None, None, []], PAGE, 9], [1, 1]]
    assert second == [[[None, None, None, None, None, []], NEXT_PAGE, 9], [1, 1]]


@pytest.mark.parametrize(
    "num, expected", [(1, ["A"]), (2, ["A", "B"]), (3, ["A", "B", "C"]), (9, list("ABCDE"))]
)
def test_follows_the_pages_up_to_the_limit(play, num, expected):
    pages = [rows_page("A", "B", token="P2"), rows_page("C", "D", token="P3"), rows_page("E")]
    play.answer(*pages[: (len(expected) + 1) // 2])
    assert titles(play.home(num=num)) == expected


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.home(num=num) == []


def test_a_page_without_rows_does_not_end_the_list(play):
    assert titles(play.answer(pageless_rpc("NEXT"), rows_page("A")).home()) == ["A"]
    assert titles(play.answer(rows_page("A", token="NEXT"), empty_rpc("w3QCWb")).home()) == ["A"]


def test_a_repeated_token_ends_the_list(play):
    play.answer(rows_page("A", token="P2"), rows_page("B", token="P2"))
    assert titles(play.home()) == ["A", "B"]


def test_endless_pages_without_rows_end_the_list(play):
    empty_pages = [pageless_rpc(token) for token in ("P3", "P4", "P5")]
    play.answer(rows_page("A", token="P2"), *empty_pages)
    assert titles(play.home()) == ["A"]


@pytest.mark.parametrize("tokens", [("P2", "P3", "P4"), ("P2", "P2")])
def test_pages_that_never_lead_to_a_row_are_an_error(play, tokens):
    play.answer(*(pageless_rpc(token) for token in tokens))
    with pytest.raises(ParsingError):
        play.home()


def test_a_page_with_only_the_charts_has_no_rows(play):
    page = [None, [home_chart_block()], None, [], True, []]
    assert play.answer(rpc("w3QCWb", [page])).home(Category.FAMILY_ACTION) == []


@pytest.mark.parametrize(
    "page",
    [
        [None, [home_chart_block()], None, [], True, [], [home_row("Moved", "com.example.one")]],
        [None, [put([], [27], home_row("Moved", "com.example.one")[21])], None, [], True, []],
    ],
)
def test_rows_at_another_place_than_the_charts_are_an_error(play, page):
    with pytest.raises(ParsingError):
        play.answer(rpc("w3QCWb", [page])).home()


UNREADABLE = [
    ["moved"],
    put(home_row("Row"), [21, 0], [["moved"], ["moved"]]),
    put(home_row("Row", "com.example.one"), [21, 1], None),
]


@pytest.mark.parametrize("section", UNREADABLE)
def test_unreadable_rows_are_skipped_when_others_are_readable(play, section, caplog):
    unreadable = home_rpc(section, home_chart_block(), token="P2")
    assert titles(play.answer(unreadable, rows_page("A")).home()) == ["A"]
    assert caplog.records
    play.answer(rows_page("A", token="P2"), home_rpc(section))
    assert titles(play.home()) == ["A"]


@pytest.mark.parametrize("section", UNREADABLE)
def test_only_unreadable_rows_are_an_error(play, section):
    play.answer(home_rpc(section, token="P2"), home_rpc(home_chart_block()))
    with pytest.raises(ParsingError):
        play.home()


@pytest.mark.parametrize("answer", [[], [[]], [None], [["moved"]], [[None, "moved"]], [[None, []]]])
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("w3QCWb", answer)).home()


def test_a_failed_next_page_is_an_error(play):
    with pytest.raises(HttpStatusError):
        play.answer(rows_page("A", token="P2"), 500).home()


def test_an_unknown_category_is_rejected_by_google(play):
    with pytest.raises(RpcError) as caught:
        play.answer(rejected_rpc("w3QCWb", 13)).home("FUTURE_CATEGORY")
    assert caught.value.code == 13


@pytest.mark.parametrize(
    "arguments",
    [
        {"age": Age.NINE_UP},
        {"category": "FAMILY", "age": "AGE_RANGE9"},
        {"category": Category.TOOLS, "device": "tv"},
        {"category": Category.FAMILY, "device": "tablet"},
        {"category": Category.APPLICATION, "device": "pc"},
        {"category": Category.FAMILY, "device": "tv", "age": Age.NINE_UP},
        {"device": "fridge"},
    ],
)
def test_pages_that_do_not_exist_need_no_request(play, arguments):
    with pytest.raises(ValueError):
        play.home(**arguments)
