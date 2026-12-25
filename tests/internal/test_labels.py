import pytest

from google_play_scraper import Age, Category, ChartRank, Tag, TeacherNote
from google_play_scraper.internal.labels import (
    read_category, read_chart_rank, read_children, read_tags,
)
from tests.fixtures import app_record, fold, put, tags, teacher_notes


def test_an_unknown_category_stays_visible():
    assert read_category("GAME_PUZZLE") is Category.GAME_PUZZLE
    assert read_category("FUTURE_CATEGORY") == "FUTURE_CATEGORY"
    assert read_category("") is read_category(None) is None


def test_reads_the_position_in_a_chart():
    rank = read_chart_rank(["top free tools", [], "#12"])
    assert rank == ChartRank(rank=12, chart="top free tools")


@pytest.mark.parametrize(
    "label",
    [None, [], ["top free tools", []], ["top free tools", [], "#"], [None, [], "#1"]],
)
def test_an_application_without_a_position(label):
    assert read_chart_rank(label) is None


def test_reads_tags_from_lists_of_any_depth():
    puzzle, match_three = read_tags(tags())
    assert (puzzle.id, puzzle.name) == ("/m/example1", "Puzzle")
    assert puzzle.category is Category.GAME_PUZZLE
    assert (match_three.name, match_three.category) == ("Match 3", None)
    assert str(match_three.url) == (
        "https://play.google.com/store/search?q=Match+3+games&c=apps"
    )


def test_leaves_out_missing_parts_of_tags():
    sparse = [[["Puzzle", []], ["Match 3", None], ["", []], "broken", [None, []]]]
    assert read_tags(sparse) == [Tag(name="Puzzle"), Tag(name="Match 3")]
    assert read_tags([]) == read_tags(None) == []


def test_reads_the_approval_by_teachers():
    children = read_children(app_record())
    assert children.ages == "Ages 6-12"
    assert children.age_ranges == [Age.SIX_EIGHT, Age.NINE_UP]
    assert children.teacher_approved is True
    assert children.teacher_notes == [
        TeacherNote(title="Learning", points=["Numbers", "Letters"]),
        TeacherNote(title="Content may vary", points=["Made by users"]),
    ]


def test_reads_folded_notes():
    record = app_record()
    put(record, [116], [["Appropriate for", ["Ages 6-12"]], {"3": ["Learning", ["Numbers", 5]]}])
    assert read_children(record).teacher_notes == [
        TeacherNote(title="Learning", points=["Numbers"])
    ]


@pytest.mark.parametrize("keep", range(4))
def test_folded_tags_read_the_same(keep):
    (puzzle,), (match_three,) = tags()[0][0], tags()[1]
    folded = [[[fold(puzzle, keep)]], [fold(match_three, keep)]]
    assert read_tags(folded) == read_tags(tags())


@pytest.mark.parametrize("keep", range(2))
def test_a_folded_list_of_tag_groups_reads_the_same(keep):
    assert read_tags(fold(tags(), keep)) == read_tags(tags())


@pytest.mark.parametrize("keep", range(2))
def test_a_folded_note_reads_the_same(keep):
    record = app_record()
    complete = read_children(record)
    heading, _, learning, varying = teacher_notes()
    put(record, [116], [heading, None, fold(learning, keep), [fold(varying[0], keep)]])
    assert read_children(record) == complete


@pytest.mark.parametrize("code", [3, 4, None])
def test_an_audience_of_children_does_not_need_an_approval(code):
    record = []
    ages = "Ages up to 5"
    put(record, [111], [code, "Up to 5", ages, ages, None, None, 1, [[2, []], [99, []], None]])
    children = read_children(record)
    assert (children.ages, children.age_ranges) == (ages, [Age.FIVE_UNDER])
    assert (children.teacher_approved, children.teacher_notes) == (False, [])


@pytest.mark.parametrize("field", [None, [], [3, None, None, None, None, None, 1]])
def test_an_application_for_adults(field):
    record = []
    put(record, [111], field)
    assert read_children(record) is None
