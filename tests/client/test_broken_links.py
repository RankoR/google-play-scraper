"""A link that Python cannot parse costs only itself, or the entry that needs it."""

import pytest

from tests.fixtures import (
    app_record, app_row_rpc, apps_rpc, card, cluster, event, event_list_rpc, events_rpc,
    featured_section, home_row, home_rpc, put, search_rpc, search_section, similar_cluster,
    similar_rpc, sitemap_xml, story,
)

# An address with an open bracket, and one with a sign that stands for `a/c`.
BROKEN = ["https://[broken", "//[broken/store/apps/dev?id=1", "https://example\u2100.test/?id=1"]


@pytest.fixture(params=BROKEN)
def broken(request):
    return request.param


def test_the_details_of_an_app_lose_only_the_link(play, broken):
    record = put(app_record(), [68, 1, 4, 2], broken)
    put(record, [118], [[["Puzzle", [None, None, None, None, [None, None, broken]]]]])
    play.answer(apps_rpc(record, app_record()))
    one, other = play.apps(["com.example.a", "com.example.b"])
    assert (one.title, one.developer_url, one.tags[0].name) == ("Example App", None, "Puzzle")
    assert one.tags[0].url is None
    assert other.developer_url is not None


def test_a_row_of_the_store_loses_only_its_link(play, broken):
    rows = [put(home_row("A", "com.example.one"), [21, 1, 2, 4, 2], broken), home_row("B")]
    one, other = play.answer(home_rpc(*rows)).home()
    assert (one.title, one.more_url, len(one.apps)) == ("A", None, 1)
    assert other.more_url is not None


def test_a_group_with_a_broken_link_does_not_hide_the_wanted_one(play, broken):
    groups = [cluster("com.example.one", link=broken), similar_cluster("com.example.two")]
    (app,) = play.answer(similar_rpc(*groups)).similar("com.example.app")
    assert app.app_id == "com.example.two"


def test_a_featured_result_with_a_broken_link_is_skipped(play, broken, caplog):
    featured = put(featured_section(app_record(), app_id=None), [23, 17, 0, 0, 4, 2], broken)
    page = search_rpc(featured, search_section([card("com.example.one")]))
    (app,) = play.answer(page).search("example")
    assert app.app_id == "com.example.one"
    assert len(caplog.records) == 1


def test_an_event_with_a_broken_link_is_skipped(play, broken, caplog):
    entries = [put([], [7, 4, 2], link) for link in (broken, "/store/apps/eventdetails/42")]
    play.answer(app_row_rpc("ZittHe", *entries), events_rpc(event()))
    assert [found.id for found in play.events("com.example.app")] == ["42"]
    assert len(caplog.records) == 1


def test_an_event_with_an_unusable_id_is_skipped(play, caplog):
    play.answer(event_list_rpc("9" * 2100, "42"), events_rpc(event(), event()))
    assert [found.id for found in play.events("com.example.app")] == ["42"]
    assert len(caplog.records) == 1


def test_a_story_with_a_broken_link_is_skipped(play, broken, caplog):
    (found,) = play.answer(app_row_rpc("yowZ5", story(broken), story())).stories("com.example.app")
    assert found.id == "mc_example"
    assert len(caplog.records) == 1


def test_a_page_with_a_broken_address_is_skipped(play, caplog):
    good = "https://play.google.com/store/apps/details?id=com.example.app"
    play.answer(sitemap_xml("https://[broken", good))
    (entry,) = play.sitemap("https://play.google.com/sitemaps/example-0.xml.gz")
    assert entry.app_id == "com.example.app"
    assert len(caplog.records) == 1
