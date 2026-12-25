import pytest

from google_play_scraper import AppCluster, AppNotFound, HttpStatusError, ParsingError, RpcError
from tests.fixtures import (
    card, chart_rpc, cluster, empty_rpc, fold, next_page_rpc, put, rejected_rpc, rpc,
    similar_cluster, similar_rpc,
)

PAGE = [[3, [50, 100]], None, None, [1, 8]]


def ids(apps):
    return [app.app_id for app in apps]


def test_sends_the_application_and_the_locale(play):
    play.answer(empty_rpc("ag2B9c"))
    assert play.similar("com.example.app", lang="pt", country="br") == []
    (request,) = play.requests
    assert request.params == {"rpcids": "ag2B9c", "hl": "pt", "gl": "br"}
    (call,) = request.calls
    assert call.arguments == [[None, ["com.example.app", 7], None, PAGE], [1]]


@pytest.mark.parametrize(
    "developer",
    [
        cluster("com.example.sibling", name="more_by_1000000000000000001"),
        cluster("com.example.sibling", link="/store/apps/dev?id=1000000000000000001"),
        cluster("com.example.sibling", link="https://play.google.com/store/apps/dev?id=1"),
    ],
)
def test_the_groups_are_told_apart_by_name_or_link(play, developer):
    games = cluster("com.example.game", name="similar_apps_GAME")
    answer = similar_rpc(developer, games)
    play.answer(answer, answer, answer)
    assert ids(play.similar("com.example.app")) == ["com.example.game"]
    for wanted in (AppCluster.SAME_DEVELOPER, "same_developer"):
        assert ids(play.similar("com.example.app", wanted)) == ["com.example.sibling"]


def test_the_cards_read_like_those_of_a_chart(play):
    app_id = "com.example.one"
    play.answer(similar_rpc(similar_cluster(app_id)), chart_rpc([card(app_id)]))
    assert play.similar("com.example.app") == play.list()


def test_a_folded_group_reads_the_same(play):
    section = fold(similar_cluster("com.example.one", token="NEXT"), 0)
    play.answer(similar_rpc(section), next_page_rpc(cluster("com.example.two")))
    assert ids(play.similar("com.example.app")) == ["com.example.one", "com.example.two"]


def test_follows_the_pages_up_to_the_limit(play):
    play.answer(
        similar_rpc(similar_cluster("com.example.one", token="NEXT")),
        next_page_rpc(cluster("com.example.two", "com.example.three", token="UNUSED")),
    )
    apps = play.similar("com.example.app", num=2, lang="pt", country="br")
    assert ids(apps) == ["com.example.one", "com.example.two"]
    request = play.requests[1]
    assert request.params == {"rpcids": "qnKhOb", "hl": "pt", "gl": "br"}
    assert request.calls[0].arguments == [[None, PAGE, None, "NEXT"], [1]]


def test_drops_duplicates_and_ends_when_a_page_adds_nothing(play):
    play.answer(
        similar_rpc(similar_cluster("com.example.one", token="PAGE_2")),
        next_page_rpc(cluster("com.example.one", "com.example.two", token="PAGE_3")),
        next_page_rpc(cluster("com.example.two", token="PAGE_4")),
    )
    assert ids(play.similar("com.example.app")) == ["com.example.one", "com.example.two"]


@pytest.mark.parametrize(
    "answer, error",
    [
        (500, HttpStatusError),
        (rejected_rpc("qnKhOb", 5), RpcError),
        (rpc("qnKhOb", []), ParsingError),
        ("broken", ParsingError),
    ],
)
def test_a_failed_next_page_is_an_error(play, answer, error):
    play.answer(similar_rpc(similar_cluster("com.example.one", token="NEXT")), answer)
    with pytest.raises(error):
        play.similar("com.example.app")


def test_a_missing_group_is_empty(play):
    play.answer(similar_rpc(similar_cluster("com.example.one")))
    assert play.similar("com.example.app", AppCluster.SAME_DEVELOPER) == []


def test_a_group_with_an_empty_list_of_cards_is_empty(play):
    assert play.answer(similar_rpc(similar_cluster())).similar("com.example.app") == []


def test_a_missing_application(play):
    with pytest.raises(AppNotFound, match="com.example.app"):
        play.answer(rejected_rpc("ag2B9c", 5)).similar("com.example.app")


UNKNOWN = cluster("com.example.one", name="future")


@pytest.mark.parametrize(
    "answer",
    [
        rpc("ag2B9c", []),
        similar_rpc(),
        similar_rpc(UNKNOWN),
        similar_rpc(put(similar_cluster(), [21, 0], [["moved"]])),
        similar_rpc(put(similar_cluster(), [21, 0], None)),
    ],
)
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(answer).similar("com.example.app")


def test_an_unknown_group_next_to_the_wanted_one_does_no_harm(play):
    answer = similar_rpc(UNKNOWN, similar_cluster("com.example.two"))
    assert ids(play.answer(answer).similar("com.example.app")) == ["com.example.two"]


@pytest.mark.parametrize(
    "arguments", [("",), ("two words",), ("com.example.app", "unknown_group")]
)
def test_invalid_arguments_are_rejected_without_a_request(play, arguments):
    with pytest.raises(ValueError):
        play.similar(*arguments)


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.similar("com.example.app", num=num) == []
