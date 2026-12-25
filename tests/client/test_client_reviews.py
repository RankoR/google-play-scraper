from datetime import datetime

import pytest

from google_play_scraper import ParsingError, Sort
from tests.fixtures import fold, review_row, reviews_rpc, rpc


def test_reads_reviews_and_the_token_of_the_next_page(play):
    (review,), token = play.answer(reviews_rpc(review_row())).reviews("com.example.app")
    assert token == "NEXT_REVIEWS"
    assert (review.id, review.user_name, review.score) == ("review-1", "Example User", 5)
    assert str(review.user_image) == "https://example.test/user.png"
    assert (review.title, review.text) == ("Example title", "Example review")
    assert review.date == datetime.fromtimestamp(1_600_000_000)
    assert review.reply_text == "Example reply"
    assert review.reply_date == datetime.fromtimestamp(1_600_000_001)
    assert (review.thumbs_up, review.version) == (7, "1.0.0")


def test_a_folded_row_reads_the_same(play):
    (one, other), _ = play.answer(reviews_rpc(review_row(), fold(review_row(), 1))).reviews("x")
    assert one == other


def test_sends_the_order_the_page_and_the_locale(play):
    play.answer(reviews_rpc())
    play.reviews(
        "com.example.app", "pt", "br", sort=Sort.HELPFULNESS, num=25, pagination_token="TOKEN"
    )
    (request,) = play.requests
    assert request.params == {"rpcids": "UsvDTd", "hl": "pt", "gl": "br"}
    (call,) = request.calls
    assert (call.rpc_id, call.tag) == ("UsvDTd", "generic")
    assert call.arguments[2][:3] == [2, 1, [25, None, "TOKEN"]]
    assert call.arguments[3] == ["com.example.app", 7]


def test_a_row_with_only_the_required_fields_is_readable(play):
    row = ["review-1", ["Example User"], 1]
    (review,), token = play.answer(reviews_rpc(row, token=None)).reviews("com.example.app")
    assert (review.thumbs_up, review.text, review.date, review.reply_text) == (0, None, None, None)
    assert token is None


@pytest.mark.parametrize("title", [None, "", 5])
def test_most_reviews_have_no_title(play, title):
    (review,), _ = play.answer(reviews_rpc(review_row(_3=title))).reviews("com.example.app")
    assert review.title is None


def test_skips_rows_without_an_id_a_user_or_a_score(play, caplog):
    rows = [review_row(None), review_row(_1=[None]), review_row(_2=None), "x", review_row("kept")]
    reviews, token = play.answer(reviews_rpc(*rows)).reviews("com.example.app")
    assert [review.id for review in reviews] == ["kept"]
    assert token == "NEXT_REVIEWS"
    assert len(caplog.records) == 4


@pytest.mark.parametrize("answer", [[], [None], [None, None], [[], [None, "TOKEN"]]])
def test_an_application_without_reviews(play, answer):
    assert play.answer(rpc("UsvDTd", answer)).reviews("com.example.app") == ([], None)


@pytest.mark.parametrize("answer", [{}, "text", ["text"], [1]])
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("UsvDTd", answer)).reviews("com.example.app")


@pytest.mark.parametrize("num", [1, 4500])
def test_accepts_the_page_sizes_of_google(play, num):
    play.answer(reviews_rpc()).reviews("com.example.app", num=num)
    assert play.requests[0].calls[0].arguments[2][2][0] == num


@pytest.mark.parametrize("num", [-1, 0, 4501])
def test_rejects_other_page_sizes_without_a_request(play, num):
    with pytest.raises(ValueError, match="4500"):
        play.reviews("com.example.app", num=num)


def test_an_empty_id_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.reviews("")
