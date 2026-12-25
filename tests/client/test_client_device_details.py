import pytest

from google_play_scraper import AppNotFound, DeviceType, HttpStatusError, ParsingError, RpcError
from tests.fixtures import app_record, apps_rpc, fold, put, rpc

DEVICES = ["phone", "tablet", "watch", "chromebook", "tv", "car", "pc", "xr"]


def answer_with(change):
    """Records that differ by `change`, which gets the position of the device type."""
    return apps_rpc(*(put(app_record(), *change(position)) for position in range(8)))


def test_one_request_asks_for_every_device_type(play):
    play.answer(apps_rpc(*[app_record()] * 8))
    details = play.device_details("com.example.app", lang="pt", country="br")
    assert [entry.device for entry in details] == DEVICES
    assert set(DEVICES) == set(DeviceType)
    (request,) = play.requests
    assert request.params == {"rpcids": "Ws7gDc", "hl": "pt", "gl": "br"}
    options = [[None] * 7 + [[None, 2]] + [None] * 14 + [[1]]]
    for position, (call, code) in enumerate(zip(request.calls, [6, 4, 2, 5, 1, 3, 7, 8])):
        device = [[None, None, None, None, None, [None, code]]]
        assert (call.rpc_id, call.tag) == ("Ws7gDc", str(position))
        assert call.arguments == [
            None, None, [[52, 79, 182]], options, None, [["com.example.app", 7], device],
        ]
    assert len(request.calls) == 8


def test_reads_the_data_of_each_device_type(play):
    play.answer(answer_with(lambda position: ([51, 2, 1], position)))
    for position, entry in enumerate(play.device_details("com.example.app")):
        assert (entry.score, entry.ratings, entry.reviews) == (4.5, position, 321)
        assert entry.histogram == {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5}
        assert [str(shot) for shot in entry.screenshots] == ["https://example.test/shot.png"]
        assert entry.integrations == []


def test_a_folded_record_reads_the_same(play):
    records = [fold(app_record(), 10) if position % 2 else app_record() for position in range(8)]
    details = play.answer(apps_rpc(*records)).device_details("com.example.app")
    contents = [entry.model_dump(exclude={"device"}) for entry in details]
    assert contents == [contents[0]] * 8


def test_the_integrations_have_a_fixed_order(play):
    entries = [
        [7, None, [[], "Android Auto"]],
        [3, None, [[], "Widgets"], True],
        [99, None, [[], "Future"]],
        [2, None, [[], ""]],
        [None, None, [[], "No kind"]],
    ]
    play.answer(
        answer_with(lambda position: ([181, 0], entries[::-1] if position % 2 else entries))
    )
    for entry in play.device_details("com.example.app"):
        assert [(found.kind, found.name) for found in entry.integrations] == [
            ("android_auto", "Android Auto"), ("unknown", "Future"), ("widgets", "Widgets"),
        ]


@pytest.mark.parametrize(
    "code, kind",
    [
        (2, "complications"), (3, "widgets"), (6, "optional_controllers"), (7, "android_auto"),
        (8, "gamepad"), (9, "health_connect"), (10, "glasses"), (11, "watch_widgets"),
        (12, "keyboard"), (1, "unknown"),
    ],
)
def test_reads_the_kind_of_an_integration(play, code, kind):
    play.answer(answer_with(lambda _: ([181, 0], [[code, None, [[], "Name"]]])))
    assert play.device_details("com.example.app")[0].integrations[0].kind == kind


def test_the_rating_of_another_device_type_is_left_out(play):
    changes = [([51, 5], [None, [], []]), ([51, 5], [None, [], [2]])] + [([51], None)] * 6
    phone, *others = play.answer(answer_with(changes.__getitem__)).device_details("com.example.app")
    assert (phone.score, phone.ratings) == (4.5, 1234)
    for entry in others:
        rating = (entry.score, entry.ratings, entry.reviews, entry.histogram)
        assert rating == (None, None, None, None)
        assert len(entry.screenshots) == 1


@pytest.mark.parametrize("last, error", [(5, AppNotFound), (3, RpcError), (None, ParsingError)])
def test_one_failed_part_fails_the_call(play, last, error):
    with pytest.raises(error):
        play.answer(apps_rpc(*[app_record()] * 7, last)).device_details("com.example.app")


@pytest.mark.parametrize(
    "answer, error",
    [
        (500, HttpStatusError),
        (rpc("OTHER", []), ParsingError),
        (apps_rpc(*[app_record()] * 7), ParsingError),
    ],
)
def test_other_failures_are_errors(play, answer, error):
    with pytest.raises(error):
        play.answer(answer).device_details("com.example.app")


def test_an_invalid_id_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.device_details("two words")
