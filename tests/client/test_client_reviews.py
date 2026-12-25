import pytest

from google_play_scraper import DeviceType, ParsingError, ReviewSentiment, Sort
from tests.fixtures import empty_rpc, fold, review_row, reviews_rpc, rpc
from tests.play import FakePlay

NO_REVIEWS = empty_rpc("UsvDTd")


def test_reads_reviews_and_the_token_of_the_next_page(play):
    (review,), token = play.answer(reviews_rpc(review_row())).reviews("com.example.app")
    assert token == "NEXT_REVIEWS"
    assert (review.id, review.user_name, review.score) == ("review-1", "Example User", 5)
    assert str(review.user_image) == "https://example.test/user.png"
    assert (review.title, review.text) == ("Example title", "Example review")
    assert review.date.timestamp() == 1_600_000_000
    assert review.reply_text == "Example reply"
    assert review.reply_date.timestamp() == 1_600_000_001
    assert review.reply_author == "Example Developer"
    assert (review.thumbs_up, review.version) == (7, "1.0.0")
    assert (review.device_type, review.edited) == (DeviceType.TABLET, True)
    assert [answer.model_dump(exclude_none=True) for answer in review.answers] == [
        {"question": "vaf_example", "choice": "yes"},
        {"question": "vaf_example_scale", "rating": 4},
    ]


def test_a_folded_row_reads_the_same(play):
    (one, other), _ = play.answer(reviews_rpc(review_row(), fold(review_row(), 1))).reviews("x")
    assert one == other


def test_sends_the_order_the_page_and_the_locale(play):
    play.answer(NO_REVIEWS)
    play.reviews(
        "com.example.app", lang="pt", country="br",
        sort=Sort.HELPFULNESS, num=25, pagination_token="TOKEN",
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
    assert (review.device_type, review.edited, review.answers) == (None, False, [])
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


def test_an_application_without_reviews_has_no_next_page(play):
    assert play.answer(NO_REVIEWS).reviews("com.example.app") == ([], None)


def test_the_last_page_has_no_token(play):
    (review,), token = play.answer(rpc("UsvDTd", [[review_row()]])).reviews("com.example.app")
    assert (review.id, token) == ("review-1", None)


@pytest.mark.parametrize(
    "answer",
    [
        {}, "text", ["text"], [1], [None], [[], [None, "TOKEN"]], [None, [None, "TOKEN"]],
        [["moved"], [None, "TOKEN"]], [[[None, *review_row()]] * 3, [None, "TOKEN"]],
    ],
)
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("UsvDTd", answer)).reviews("com.example.app")


@pytest.mark.parametrize("num", [1, 4500])
def test_accepts_the_page_sizes_of_google(play, num):
    play.answer(NO_REVIEWS).reviews("com.example.app", num=num)
    assert play.requests[0].calls[0].arguments[2][2][0] == num


@pytest.mark.parametrize("num", [-1, 0, 4501])
def test_rejects_other_page_sizes_without_a_request(play, num):
    with pytest.raises(ValueError, match="4500"):
        play.reviews("com.example.app", num=num)


def test_an_empty_id_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.reviews("")


@pytest.mark.parametrize(
    "code, device",
    [
        (0, None), (1, "phone"), (2, "tablet"), (3, "watch"), (4, "chromebook"), (5, "tv"),
        (6, "car"), (7, "pc"), (8, "xr"), (99, None), ([1], None),
    ],
)
def test_reads_the_device_of_the_reviewer(play, code, device):
    (review,), _ = play.answer(reviews_rpc(review_row(_16=code))).reviews("com.example.app")
    assert review.device_type == device


def test_an_unknown_answer_keeps_its_question(play):
    answers = [
        ["vaf_no", [2]], ["vaf_not_sure", [3]], ["vaf_alone"], ["vaf_new_choice", [9]],
        ["vaf_new_scale", None, [6]], [None, [1]], "x",
    ]
    (review,), _ = play.answer(reviews_rpc(review_row(_12=[answers]))).reviews("com.example.app")
    assert [(answer.question, answer.choice, answer.rating) for answer in review.answers] == [
        ("vaf_no", "no", None),
        ("vaf_not_sure", "not_sure", None),
        ("vaf_alone", None, None),
        ("vaf_new_choice", None, None),
        ("vaf_new_scale", None, None),
    ]


def test_only_the_results_for_a_keyword_hold_html(play):
    body = reviews_rpc(review_row(_4="It&#39;s <b>good</b> &amp; fast"))
    play.answer(body, body)
    (found,), _ = play.reviews("com.example.app", keyword="good")
    (listed,), _ = play.reviews("com.example.app")
    assert found.text == "It's good & fast"
    assert listed.text == "It&#39;s <b>good</b> &amp; fast"


@pytest.mark.parametrize(
    "filters, places",
    [
        ({}, {}),
        (
            {"score": 4, "device_codename": "oriole", "app_version_code": 2_100_000_000},
            {1: 4, 2: "oriole", 3: 2_100_000_000},
        ),
        (
            {"sentiment": ReviewSentiment.CRITICAL, "device_type": "tablet", "keyword": 'a "word"'},
            {6: 2, 8: 3, 9: 'a "word"'},
        ),
        ({"sentiment": "positive"}, {6: 1}),
    ],
)
def test_sends_the_filters_with_every_page(play, filters, places):
    play.answer(NO_REVIEWS, NO_REVIEWS)
    play.reviews("com.example.app", **filters)
    play.reviews("com.example.app", pagination_token="TOKEN", **filters)
    for request in play.requests:
        assert request.calls[0].arguments[2][4] == [places.get(index) for index in range(10)]


def test_every_device_type_has_its_number_in_the_filter(play):
    numbers = {}
    for device in DeviceType:
        play.answer(NO_REVIEWS).reviews("com.example.app", device_type=device)
        numbers[device] = play.requests[-1].calls[0].arguments[2][4][8]
    assert numbers == {
        "phone": 2, "tablet": 3, "watch": 4, "chromebook": 5, "tv": 6, "car": 7, "pc": 8, "xr": 9,
    }


@pytest.mark.parametrize(
    "filters, message",
    [
        ({"score": 0}, "score"),
        ({"score": 6}, "score"),
        ({"sentiment": "neutral"}, "neutral"),
        ({"device_type": "fridge"}, "fridge"),
        ({"keyword": " "}, "keyword"),
        ({"keyword": "word", "country": "de"}, "country us"),
        ({"device_codename": ""}, "device_codename"),
        ({"app_version_code": 0}, "app_version_code"),
        ({"app_version_code": 2**31}, "app_version_code"),
        ({"keyword": "word", "sort": Sort.RATING}, "Sort.RATING"),
        ({"keyword": "word", "app_version_code": 1}, "app_version_code"),
        ({"score": 1, "sentiment": "positive"}, "sentiment"),
        ({"device_codename": "oriole", "device_type": "phone"}, "device_type"),
    ],
)
def test_filters_that_google_ignores_or_rejects_need_no_request(play, filters, message):
    with pytest.raises(ValueError, match=message):
        play.reviews("com.example.app", **filters)


def test_a_keyword_works_with_the_country_us_and_any_language(play):
    play.answer(NO_REVIEWS).reviews(
        "com.example.app", lang="de", country="US", keyword="gut"
    )
    assert play.requests[0].params["hl"] == "de"


def test_a_keyword_depends_on_the_default_country_of_the_client():
    client = FakePlay(use_async=False, country="de")
    with pytest.raises(ValueError, match="country us"):
        client.reviews("com.example.app", keyword="gut")
