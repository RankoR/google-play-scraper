"""Tells an answer without entries from one whose format Google changed, for all lists."""

import json
from copy import deepcopy

import pytest

from google_play_scraper import ParsingError, ReviewNotFound
from tests.fixtures import (
    EMPTY_ANSWERS, LIFETIME, app_row_rpc, batch_rpc, card, categories_rpc, chart_rpc,
    cluster, developer_apps_rpc, empty_rpc, event, event_list_rpc, home_row, home_rpc, html_data,
    next_page_rpc, promotion_rpc, put, review_row, review_rpc, reviews_rpc, rpc, search_rpc,
    search_section, similar_cluster, similar_rpc, story,
)

APP = "com.example.app"
TWO = ("com.example.one", "com.example.two")
CARDS = [card(app_id) for app_id in TWO]
EVERY = "*"

# For each list: the method, its call, a good answer, and the way to the message with the
# fields of an entry. `EVERY` stands for all entries of a list.
LISTS = {
    "search": (
        lambda play: play.search("example"),
        "lGYRle", search_rpc(search_section(CARDS)), (0, 1, EVERY, 22, 0, EVERY, 0),
    ),
    "search, next page": (
        lambda play: play.search("example"),
        "qnKhOb", next_page_rpc(search_section(CARDS)), (0, 22, 0, EVERY, 0),
    ),
    "list": (
        lambda play: play.list(),
        "vyAe2", chart_rpc(CARDS), (0, 1, EVERY, 28, 0, EVERY, 0),
    ),
    "similar": (
        lambda play: play.similar(APP),
        "ag2B9c", similar_rpc(similar_cluster(*TWO)), (1, 1, EVERY, 21, 0, EVERY),
    ),
    "similar, next page": (
        lambda play: play.similar(APP),
        "qnKhOb", next_page_rpc(cluster(*TWO)), (0, 21, 0, EVERY),
    ),
    "developer_apps": (
        lambda play: play.developer_apps("1000000000000000001"),
        "MRTdke", developer_apps_rpc(*TWO), (0, 1, EVERY, 21, 0, EVERY),
    ),
    "promotion": (
        lambda play: play.promotion("example"),
        "WY8VIe", promotion_rpc(cluster(*TWO)), (1, 1, EVERY, 21, 0, EVERY),
    ),
    "promotion with screenshots": (
        lambda play: play.promotion("example"),
        "WY8VIe", promotion_rpc(search_section(CARDS)), (1, 1, EVERY, 22, 0, EVERY, 0),
    ),
    "promotion, next page": (
        lambda play: play.promotion("example"),
        "qnKhOb", next_page_rpc(cluster(*TWO)), (0, 21, 0, EVERY),
    ),
    "home": (
        lambda play: play.home(),
        "w3QCWb", home_rpc(home_row("A", *TWO), home_row("B", *TWO)),
        (0, 1, EVERY, 21, 0, EVERY),
    ),
    "home of a device": (
        lambda play: play.home(device="tv"),
        "di6f4", home_rpc(home_row("A", *TWO), rpc_id="di6f4"), (0, 1, EVERY, 21, 0, EVERY),
    ),
    "events": (
        lambda play: play.events(APP),
        "ZittHe", event_list_rpc("41", "42"), (1, 1, EVERY, 52, 0, EVERY, 7, 4),
    ),
    "events, details": (
        lambda play: play.events(APP),
        "QegzEc", rpc("QegzEc", event()), (0, 1, EVERY, 35, 4, 1),
    ),
    "stories": (
        lambda play: play.stories(APP),
        "yowZ5", app_row_rpc("yowZ5", story(), story()), (1, 1, EVERY, 52, 0, EVERY, 7, 4),
    ),
    "categories": (
        lambda play: play.categories(),
        "KT5WVe", categories_rpc(), (0, 1, EVERY, 3, EVERY, 3, EVERY, 1),
    ),
    "suggest": (
        lambda play: play.suggest("example"),
        "IJ4APc", rpc("IJ4APc", [[[["alpha"], ["beta"]], ["TRACKING"], LIFETIME]]), (0, 0, EVERY),
    ),
    "reviews": (
        lambda play: play.reviews(APP)[0],
        "UsvDTd", reviews_rpc(review_row("1"), review_row("2")), (0, EVERY),
    ),
    "review": (
        lambda play: [play.review(APP, "7")],
        "oCPfdb", review_rpc(review_row("7")), (0, EVERY),
    ),
    "review_history": (
        lambda play: play.review_history(APP, "7"),
        "oCPfdb", review_rpc(review_row("7"), review_row("7")), (0, EVERY),
    ),
}

# The answers to the calls before the one under test.
FIRST_ANSWERS = {
    "lGYRle": search_rpc(search_section([card("com.example.first")], token="NEXT")),
    "ag2B9c": similar_rpc(similar_cluster("com.example.first", token="NEXT")),
    "WY8VIe": promotion_rpc(cluster("com.example.first", token="NEXT")),
    "ZittHe": event_list_rpc("41"),
    "QegzEc": batch_rpc("QegzEc", {0: event(), 1: event()}),
}


def unfold(value):
    """Puts the fields that Google folded into an object at their places."""
    if not isinstance(value, list):
        return value
    folded = value[-1] if value and isinstance(value[-1], dict) else {}
    message = [unfold(child) for child in (value[:-1] if folded else value)]
    for number, child in folded.items():
        put(message, [int(number) - 1], unfold(child))
    return message


def read_answer(name):
    """Returns the good answer of a list, with a page as Google sends it."""
    _, rpc_id, body, path = LISTS[name]
    answer = unfold(json.loads(json.loads(body)[0][2]))
    if rpc_id in EMPTY_ANSWERS and path[1:3] == (1, EVERY):
        for place, value in [(3, []), (4, False), (5, ["TRACKING"])]:
            put(answer, [path[0], place], value)
    return answer


def call(play, name, answer):
    """Calls a method whose request gets this answer, also from the page of the website."""
    method, rpc_id, *_ = LISTS[name]

    def respond(request):
        if request.path == "/store/search":
            return html_data(ds4=answer)
        asked = request.params["rpcids"]
        if asked != rpc_id:
            return FIRST_ANSWERS[asked]
        # Both forms of a tag: of a single call, and of the first one of a batch.
        row = ["wrb.fr", asked, json.dumps(answer), None, None, None]
        return json.dumps([[*row, "generic"], [*row, "0"]])

    return method(play.respond_with(respond))


def find(answer, path):
    """Returns the messages at a path."""
    found = [answer]
    for step in path:
        found = [
            child for message in found
            for child in (message if step == EVERY else message[step:step + 1])
            if isinstance(child, list)
        ]
    return found


def move_fields(message, places):
    message[:0] = [None] * places


def move_one_field(message, index):
    value = message[index] if index < len(message) else None
    message[index:index + 1] = [None]
    message += [None, None, value]


def moved_answers(name):
    """Yields the answer with a part at another place, for every part above the entries."""
    answer, path = read_answer(name), LISTS[name][3]
    for depth in range(len(path) + 1):
        step = path[depth] if depth < len(path) else None
        if step == EVERY:
            continue
        for places in range(1, 7):
            moved = deepcopy(answer)
            for message in find(moved, path[:depth]):
                move_fields(message, places)
            yield f"all fields at {path[:depth]} moved by {places}", moved
        if step is not None:
            moved = deepcopy(answer)
            for message in find(moved, path[:depth]):
                move_one_field(message, step)
            yield f"only the field at {path[:depth + 1]} moved", moved


@pytest.mark.parametrize("name", LISTS)
def test_an_answer_with_moved_parts_is_an_error(play, name):
    assert call(play, name, read_answer(name))
    accepted = []
    for change, answer in moved_answers(name):
        try:
            accepted.append((change, call(play, name, answer)))
        except ParsingError:
            pass
    assert accepted == []


# The first row of a history decides, and an answer with a single entry has no good ones left.
SKIPPING = [
    name for name, (*_, path) in LISTS.items()
    if name != "review_history" and len(find(read_answer(name), path)) > 1
]


@pytest.mark.parametrize("name", SKIPPING)
def test_one_entry_with_moved_fields_is_skipped_with_a_warning(play, name, caplog):
    path = LISTS[name][3]
    answer = read_answer(name)
    entries = find(answer, path)
    complete = call(play, name, read_answer(name))
    move_fields(entries[0], 1)
    caplog.clear()
    result = call(play, name, answer)
    assert result != complete
    assert len(result) in (len(complete), len(complete) - 1)
    assert caplog.records


# The methods whose first call can find nothing.
FIRST_CALLS = [
    name for name, (_, rpc_id, *_) in LISTS.items() if rpc_id in EMPTY_ANSWERS and name != "review"
]


@pytest.mark.parametrize("name", FIRST_CALLS)
def test_the_empty_answer_of_google_is_no_error(play, name):
    if name == "review_history":
        with pytest.raises(ReviewNotFound):
            call(play, name, EMPTY_ANSWERS["oCPfdb"])
    else:
        assert call(play, name, EMPTY_ANSWERS[LISTS[name][1]]) == []


def places(value, path=()):
    """Yields the path of each field in an answer, and of one more at the end of each list."""
    for index, child in enumerate(value):
        yield (*path, index)
        if isinstance(child, list):
            yield from places(child, (*path, index))
    yield (*path, len(value))


@pytest.mark.parametrize("name", FIRST_CALLS)
def test_an_empty_answer_with_anything_else_in_it_is_an_error(play, name):
    empty = EMPTY_ANSWERS[LISTS[name][1]]
    accepted = []
    for place in places(empty):
        answer = put(deepcopy(empty), place, ["MOVED", [7]])
        try:
            accepted.append((place, call(play, name, answer)))
        except ParsingError:
            pass
    assert accepted == []


# The lists whose answer holds a page with sections.
PAGES = [name for name in FIRST_CALLS if LISTS[name][3][1:3] == (1, EVERY)]


@pytest.mark.parametrize("name", PAGES)
def test_an_empty_list_of_sections_is_no_known_form(play, name):
    _, rpc_id, _, path = LISTS[name]
    with pytest.raises(ParsingError):
        call(play, name, put(deepcopy(EMPTY_ANSWERS[rpc_id]), [path[0], 1], []))


def test_an_empty_answer_leads_to_no_further_request(play):
    play.answer(empty_rpc("lGYRle")).search("example")
    assert len(play.requests) == 1
