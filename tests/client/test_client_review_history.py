import pytest

from google_play_scraper import (
    HttpStatusError, ParsingError, QuotaExceeded, ReviewNotFound, RpcError,
)
from tests.fixtures import (
    LIFETIME, empty_rpc, rejected_rpc, review_row, review_rpc, reviews_rpc, rpc,
)

ARGUMENTS = ("com.example.app", "review-1")
NO_REVIEW = empty_rpc("oCPfdb")
NO_HISTORY = rejected_rpc("oCPfdb", 13)
MISSING = rejected_rpc("oCPfdb", 3)


def version(text, seconds=None, **changes):
    """A row of a history, which has neither an ID nor a reply."""
    date = [seconds, 0] if seconds else []
    return review_row(None, _4=text, _5=date, _6=0, _7=None, **changes)


def modes(play):
    """Which calls were made: `history` or `review`."""
    calls = [request.calls[0].arguments for request in play.requests]
    names = {4: "history", 2: "review"}
    return [names[arguments[1][0]] for arguments in calls]


def test_reads_one_review(play):
    play.answer(review_rpc(review_row()), reviews_rpc(review_row()))
    review = play.review(*ARGUMENTS)
    (request,) = play.requests
    assert request.params == {"rpcids": "oCPfdb", "hl": "en", "gl": "us"}
    assert request.calls[0].arguments == [
        None, [2, None, [1]], ["com.example.app", 7], "review-1",
    ]
    assert play.reviews("com.example.app")[0] == [review]


@pytest.mark.parametrize("answer", [MISSING, NO_REVIEW])
def test_a_missing_review(play, answer):
    with pytest.raises(ReviewNotFound, match="review-1"):
        play.answer(answer).review(*ARGUMENTS)


@pytest.mark.parametrize(
    "answer",
    [
        rpc("oCPfdb", 1),
        rpc("oCPfdb", []),
        rpc("oCPfdb", [None, [review_row()]]),
        rpc("oCPfdb", [None, None, [review_row()]]),
        rpc("oCPfdb", [None, None, LIFETIME, [review_row()]]),
        rpc("oCPfdb", [None, None, []]),
        rpc("oCPfdb", [None, None, [None]]),
        rpc("oCPfdb", ["text"]),
        review_rpc(["review-1"]),
        review_rpc(review_row("another-review")),
    ],
)
def test_an_unknown_format_is_not_a_missing_review(play, answer):
    with pytest.raises(ParsingError):
        play.answer(answer).review(*ARGUMENTS)


@pytest.mark.parametrize(
    "answer",
    [
        [], [None], [None, [review_row()]], [None, None, [review_row()]],
        [[None, None, *review_row()]],
    ],
)
def test_a_history_in_an_unknown_format_is_an_error_after_one_request(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("oCPfdb", answer)).review_history(*ARGUMENTS)


@pytest.mark.parametrize("arguments", [("", "id"), ("com.example.app", ""), ("a b", "id")])
def test_invalid_ids_are_rejected_without_a_request(play, arguments):
    for method in (play.review, play.review_history):
        with pytest.raises(ValueError):
            method(*arguments)


def test_a_history_with_dates_needs_one_request(play):
    current = version("Current", 1_600_000_100, _2=1, _12=[[["vaf_example", [2]]]], _16=1)
    first = [None, ["Example User"], 5, None, None, [1_500_000_000]]
    newest, oldest = play.answer(review_rpc(current, first)).review_history(*ARGUMENTS)
    assert (newest.score, newest.title, newest.text) == (1, "Example title", "Current")
    assert newest.date.timestamp() == 1_600_000_100
    assert (newest.version, newest.device_type) == ("1.0.0", "phone")
    assert [(answer.question, answer.choice) for answer in newest.answers] == [
        ("vaf_example", "no")
    ]
    assert oldest.date.timestamp() == 1_500_000_000
    assert oldest.model_dump(exclude_none=True, exclude={"date"}) == {"score": 5, "answers": []}
    (request,) = play.requests
    assert request.calls[0].arguments == [
        None, [4, None, [20]], ["com.example.app", 7], "review-1",
    ]


def test_a_version_with_a_text_at_the_place_of_the_score_is_skipped(play, caplog):
    versions = [version("Current", 1_600_000_100), ["gp:7", ["Example User"], "4 stars"]]
    (current,) = play.answer(review_rpc(*versions)).review_history(*ARGUMENTS)
    assert current.text == "Current"
    assert len(caplog.records) == 1


def test_a_history_without_dates_takes_the_current_one_from_the_review(play):
    play.answer(review_rpc(version("Current"), version("First")), review_rpc(review_row()))
    current, first = play.review_history(*ARGUMENTS)
    assert (current.text, current.date.timestamp()) == ("Current", 1_600_000_000)
    assert (first.text, first.date) == ("First", None)
    assert modes(play) == ["history", "review"]


@pytest.mark.parametrize("answer", [NO_REVIEW, NO_HISTORY, MISSING, "broken"])
def test_a_refused_review_leaves_the_history_without_a_date(play, answer, caplog):
    play.answer(review_rpc(version("Current"), version("First")), answer)
    assert [found.date for found in play.review_history(*ARGUMENTS)] == [None, None]
    assert len(caplog.records) == 1


@pytest.mark.parametrize("history", [NO_HISTORY, NO_REVIEW])
def test_a_review_without_a_history_is_its_only_version(play, history):
    review = review_row(_14=[False])
    play.answer(history, review_rpc(review))
    (only,) = play.review_history(*ARGUMENTS)
    assert (only.text, only.version, only.device_type) == ("Example review", "1.0.0", "tablet")
    assert only.date.timestamp() == 1_600_000_000
    assert len(only.answers) == 2
    assert modes(play) == ["history", "review"]


@pytest.mark.parametrize("history, error", [(NO_HISTORY, RpcError), (NO_REVIEW, ParsingError)])
def test_a_missing_history_of_an_edited_review_is_an_error(play, history, error):
    play.answer(history, review_rpc(review_row(_14=[True])))
    with pytest.raises(error):
        play.review_history(*ARGUMENTS)


@pytest.mark.parametrize("answers", [[MISSING], [NO_REVIEW, NO_REVIEW], [NO_HISTORY, MISSING]])
def test_a_missing_review_has_no_history(play, answers):
    with pytest.raises(ReviewNotFound):
        play.answer(*answers).review_history(*ARGUMENTS)


def test_an_unreadable_earlier_version_is_skipped(play):
    play.answer(review_rpc(version("Current", 1_600_000_000), ["moved"]))
    assert len(play.review_history(*ARGUMENTS)) == 1


@pytest.mark.parametrize("rows", [[["moved"]], [["moved"], version("First", 1_500_000_000)]])
def test_an_unreadable_current_version_is_an_error(play, rows):
    with pytest.raises(ParsingError):
        play.answer(review_rpc(*rows)).review_history(*ARGUMENTS)


@pytest.mark.parametrize(
    "answers, error",
    [
        ([429], QuotaExceeded),
        ([rejected_rpc("oCPfdb", 7)], RpcError),
        (["broken"], ParsingError),
        ([review_rpc(version("Current")), 500], HttpStatusError),
        ([review_rpc(version("Current")), 429], QuotaExceeded),
    ],
)
def test_other_failures_are_errors(play, answers, error):
    with pytest.raises(error):
        play.answer(*answers).review_history(*ARGUMENTS)
