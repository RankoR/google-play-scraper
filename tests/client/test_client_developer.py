import pytest

from google_play_scraper import ParsingError, RpcError
from tests.fixtures import (
    EMPTY_PAGE, app_record, cluster, developer_apps_rpc, developer_record, developer_rpc, fold,
    next_page_rpc, put, rejected_rpc, rpc,
)

ID = "1000000000000000001"
PAGE = [[3, [50, 100]], None, None, [1, 8]]


def ids(apps):
    return [app.app_id for app in apps]


def test_lists_the_applications_over_several_pages(play):
    play.answer(
        developer_apps_rpc("com.example.one", token="NEXT"),
        next_page_rpc(cluster("com.example.two", "com.example.three")),
    )
    apps = play.developer_apps(ID, num=2, lang="pt", country="br")
    assert ids(apps) == ["com.example.one", "com.example.two"]
    first, second = play.requests
    assert first.params == {"rpcids": "MRTdke", "hl": "pt", "gl": "br"}
    assert first.calls[0].arguments == [None, None, [None, PAGE, None, [ID, 8]], None, [1]]
    assert second.params == {"rpcids": "qnKhOb", "hl": "pt", "gl": "br"}
    assert second.calls[0].arguments == [[None, PAGE, None, "NEXT"], [1]]


def test_an_unknown_developer_has_no_applications(play):
    assert play.answer(rpc("MRTdke", [EMPTY_PAGE])).developer_apps(ID) == []


@pytest.mark.parametrize("answer", [[], [[None, []]], [[None, [["moved"]]]]])
def test_an_unknown_list_of_applications_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("MRTdke", answer)).developer_apps(ID)


def test_a_rejected_list_of_applications_is_an_error(play):
    with pytest.raises(RpcError):
        play.answer(rejected_rpc("MRTdke", 5)).developer_apps(ID)


@pytest.mark.parametrize("num", [0, -1])
def test_a_limit_without_results_needs_no_request(play, num):
    assert play.developer_apps(ID, num=num) == []


@pytest.mark.parametrize(
    "record", [developer_record(), fold(developer_record(), 0), fold(developer_record(), 3)]
)
def test_reads_the_profile(play, record):
    developer = play.answer(developer_rpc(record)).developer(ID, lang="pt", country="br")
    assert developer.model_dump(mode="json") == {
        "developer_id": ID,
        "name": "Example Developer",
        "store_url": f"https://play.google.com/store/apps/dev?id={ID}",
        "website": "https://example.test/",
        "description": "Apps & games\r\nfor everyone",
        "icon": "https://example.test/icon.png",
        "header_image": "https://example.test/header.png",
    }
    (request,) = play.requests
    assert request.params == {"rpcids": "Ws7gDc", "hl": "pt", "gl": "br"}
    assert request.calls[0].arguments == [None, None, [[1, 2, 3, 5, 6]], None, None, [[ID, 8]]]


def test_a_profile_needs_only_a_name(play):
    record = put([], [4, 0], "Example Developer")
    developer = play.answer(developer_rpc(record)).developer(ID)
    assert set(developer.model_dump(exclude_none=True)) == {"developer_id", "name", "store_url"}


def test_a_developer_without_a_profile(play):
    assert play.answer(rejected_rpc("Ws7gDc", 5)).developer(ID) is None


@pytest.mark.parametrize(
    "answer", [developer_rpc([]), rpc("Ws7gDc", [None, [None, None, app_record()]])]
)
def test_an_unknown_profile_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(answer).developer(ID)


@pytest.mark.parametrize("developer_id", ["", "Example Developer", "12a", "١٢"])
def test_a_name_is_no_id(play, developer_id):
    for method in (play.developer, play.developer_apps):
        with pytest.raises(ValueError, match="numeric"):
            method(developer_id)
