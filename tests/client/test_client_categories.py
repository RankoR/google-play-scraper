import pytest

from google_play_scraper import Category, ParsingError
from tests.fixtures import categories_rpc, menu_link, rpc


def rows(categories):
    return [(info.category, info.name, info.parent) for info in categories]


def test_reads_the_categories_with_their_parents_and_skips_other_links(play):
    categories = play.answer(categories_rpc()).categories(lang="pt", country="br")
    assert rows(categories) == [
        ("ART_AND_DESIGN", "Art & Design", None),
        ("FUTURE_CATEGORY", "Future", None),
        ("GAME", "Games", None),
        ("GAME_ACTION", "Action", "GAME"),
        ("FAMILY", "Kids", None),
        ("FAMILY_PRETEND", "Pretend Play", "FAMILY"),
    ]
    assert isinstance(categories[0].category, Category)
    assert isinstance(categories[3].parent, Category)
    (request,) = play.requests
    assert request.params == {"rpcids": "KT5WVe", "hl": "pt", "gl": "br"}
    assert request.calls[0].arguments == []


def menu(*links):
    return rpc("KT5WVe", [[None, [[2, None, "Categories", [[5, None, None, list(links)]]]]]])


def test_a_category_without_an_id_or_a_name_is_skipped(play, caplog):
    links = [
        [6, ["/store/apps/category/TOOLS"]],
        [6, ["/store/apps/category/", "No ID"]],
        [6, None],
        menu_link("/store/apps/category/WEATHER", "Weather"),
    ]
    assert rows(play.answer(menu(*links)).categories()) == [("WEATHER", "Weather", None)]
    assert len(caplog.records) == 2


def test_the_glasses_are_a_known_category(play):
    answer = menu(menu_link("/store/apps/category/AI_GLASSES", "Glasses"))
    (info,) = play.answer(answer).categories()
    assert info.category is Category.AI_GLASSES
    assert (info.name, info.parent) == ("Glasses", None)


@pytest.mark.parametrize(
    "answer",
    [
        rpc("KT5WVe", []),
        rpc("KT5WVe", [[None, []]]),
        rpc("KT5WVe", [[None, [[1, ["/store/apps", "Home"]]]]]),
        menu(["moved"]),
    ],
)
def test_a_menu_without_categories_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(answer).categories()
