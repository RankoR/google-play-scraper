import pytest

from google_play_scraper import ParsingError
from tests.fixtures import EMPTY_PAGE, app_row_rpc, fold, page_link, put, rpc, story


@pytest.mark.parametrize("entry", [story(), fold(story(), 0), fold(story(), 3)])
def test_reads_a_story(play, entry):
    (found,) = play.answer(app_row_rpc("yowZ5", entry)).stories(
        "com.example.app", lang="pt", country="br"
    )
    assert found.model_dump(mode="json") == {
        "id": "mc_example",
        "url": "https://play.google.com/store/apps/editorial?id=mc_example",
        "title": "Example & title",
        "subtitle": "Example subtitle",
        "label": "Example label",
        "image": "https://example.test/story.png",
    }
    (request,) = play.requests
    assert request.params == {"rpcids": "yowZ5", "hl": "pt", "gl": "br"}
    assert request.calls[0].arguments == [
        [None, [[3, [10]], None, None, [184]], ["com.example.app", 7]]
    ]


def test_a_story_needs_only_a_title_and_a_link(play):
    bare = [{"3": [None, "Example"], "8": page_link("/store/apps/editorial?id=mc_example")}]
    (found,) = play.answer(app_row_rpc("yowZ5", bare)).stories("com.example.app")
    assert set(found.model_dump(exclude_none=True)) == {"id", "url", "title"}


def test_an_application_without_stories(play):
    assert play.answer(rpc("yowZ5", [None, EMPTY_PAGE])).stories("com.example.app") == []


@pytest.mark.parametrize(
    "entry",
    [
        story("/store/apps/editorial"),
        story("/store/apps/details?id=com.example.app"),
        story(None),
        put(story(), [2], None),
        ["moved"],
    ],
)
def test_unreadable_stories_are_skipped_when_others_are_readable(play, entry, caplog):
    play.answer(app_row_rpc("yowZ5", entry, story()), app_row_rpc("yowZ5", entry))
    assert len(play.stories("com.example.app")) == 1
    assert len(caplog.records) == 1
    with pytest.raises(ParsingError):
        play.stories("com.example.app")


@pytest.mark.parametrize("answer", [[], [None, [None, [["moved"]]]]])
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("yowZ5", answer)).stories("com.example.app")


def test_an_invalid_id_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="app_id"):
        play.stories("")
