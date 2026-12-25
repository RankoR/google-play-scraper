from datetime import datetime

import pytest

from google_play_scraper import HttpStatusError, ParsingError, RpcError
from tests.fixtures import (
    EMPTY_PAGE, app_row_rpc, event, event_list_rpc, events_rpc, missing_event, rejected_rpc, rpc,
)

NO_EVENTS = rpc("ZittHe", [None, EMPTY_PAGE])
OTHER_PAGE = missing_event("/store/apps/details?id=com.example.app")


def titles(events):
    return [found.title for found in events]


def test_reads_the_details_of_all_listed_events_with_one_request(play):
    play.answer(event_list_rpc("41", "42"), events_rpc(event(), event("Second")))
    first, second = play.events("com.example.app", lang="pt", country="br")
    assert first.model_dump(mode="json", exclude={"start", "end"}) == {
        "id": "41",
        "url": "https://play.google.com/store/apps/eventdetails/41",
        "kind": "event",
        "kind_text": "Example kind",
        "title": "Example title",
        # The text is no markup.
        "description": "Example <3 description",
        "image": "https://example.test/event.png",
    }
    assert first.start == datetime.fromtimestamp(1_600_000_000)
    assert first.end == datetime.fromtimestamp(1_600_003_600)
    assert (second.id, second.title) == ("42", "Second")

    listing, details = play.requests
    assert listing.params == {"rpcids": "ZittHe", "hl": "pt", "gl": "br"}
    assert listing.calls[0].arguments == [
        [None, [[3, [10]], None, None, [184]], ["com.example.app", 7]]
    ]
    assert details.params == {"rpcids": "QegzEc", "hl": "pt", "gl": "br"}
    page = [[8, [20, 50]], None, None, [68], [None, None, None, [[[[7, 68], [[1]]]]]]]
    assert [(call.tag, call.arguments) for call in details.calls] == [
        ("0", [None, "41", page]), ("1", [None, "42", page]),
    ]


@pytest.mark.parametrize(
    "field, kind",
    [
        ([[2]], "event"),
        ([None, [[[]]]], "offer"),
        ([None, None, []], "major_update"),
        ([{"3": []}], "major_update"),
        ([None, None, None, []], None),
        (None, None),
    ],
)
def test_the_kind_does_not_depend_on_its_localized_name(play, field, kind):
    play.answer(event_list_rpc("1"), events_rpc(event(kind=field)))
    (found,) = play.events("com.example.app")
    assert (found.kind, found.kind_text) == (kind, "Example kind")


def test_an_event_needs_only_a_title(play):
    bare = [[None, [[{"36": [{"5": [None, ["Example"]]}]}]]]]
    play.answer(event_list_rpc("1"), events_rpc(bare))
    (found,) = play.events("com.example.app")
    assert set(found.model_dump(exclude_none=True)) == {"id", "url", "title"}


def test_an_empty_list_is_requested_once_more(play):
    play.answer(NO_EVENTS, NO_EVENTS)
    assert play.events("com.example.app") == []
    assert play.requests[0] == play.requests[1]
    play.answer(NO_EVENTS, event_list_rpc("1"), events_rpc(event()))
    assert titles(play.events("com.example.app")) == ["Example title"]


def test_an_event_that_is_gone_is_left_out(play):
    play.answer(event_list_rpc("1", "2"), events_rpc(missing_event(), event()))
    assert [found.id for found in play.events("com.example.app")] == ["2"]
    play.answer(event_list_rpc("1"), events_rpc(missing_event()))
    assert play.events("com.example.app") == []


def test_unreadable_events_are_skipped_when_others_are_readable(play, caplog):
    play.answer(event_list_rpc("1", "2", "3"), events_rpc(5, OTHER_PAGE, event()))
    assert [found.id for found in play.events("com.example.app")] == ["3"]
    assert len(caplog.records) == 2


def test_an_entry_without_a_readable_link_is_skipped(play, caplog):
    play.answer(event_list_rpc("", "2"), events_rpc(event()))
    assert [found.id for found in play.events("com.example.app")] == ["2"]
    assert len(caplog.records) == 1


@pytest.mark.parametrize(
    "answers, error",
    [
        ([rpc("ZittHe", [])], ParsingError),
        ([rpc("ZittHe", [None, []])], ParsingError),
        ([rpc("ZittHe", [None, [None, [[{"54": [[]]}]]]])], ParsingError),
        ([event_list_rpc("")], ParsingError),
        ([app_row_rpc("ZittHe", ["moved"])], ParsingError),
        ([NO_EVENTS, rejected_rpc("ZittHe", 5)], RpcError),
        ([event_list_rpc("1"), 500], HttpStatusError),
        ([event_list_rpc("1"), events_rpc(5)], RpcError),
        ([event_list_rpc("1"), events_rpc(OTHER_PAGE)], ParsingError),
        ([event_list_rpc("1"), rejected_rpc("QegzEc", 5)], ParsingError),
    ],
)
def test_failures_are_errors(play, answers, error):
    with pytest.raises(error):
        play.answer(*answers).events("com.example.app")


def test_an_invalid_id_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.events("two words")
