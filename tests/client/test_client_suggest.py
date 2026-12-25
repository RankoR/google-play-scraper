import pytest

from google_play_scraper import ParsingError
from tests.fixtures import rpc, suggestions_rpc


def test_reads_the_terms(play):
    assert play.answer(suggestions_rpc("alpha", "beta")).suggest("al") == ["alpha", "beta"]


def test_sends_the_term_and_the_locale(play):
    play.answer(suggestions_rpc()).suggest('a "term"', lang="pt", country="br")
    (request,) = play.requests
    assert request.params["rpcids"] == "IJ4APc"
    assert (request.params["hl"], request.params["gl"]) == ("pt", "br")
    assert (request.params["soc-app"], request.params["rt"]) == ("121", "c")
    assert request.calls[0].arguments == [[None, ['a "term"'], [10], [2], 4]]


def test_skips_entries_without_a_text(play):
    answer = [[[["alpha"], None, [], [1], ["beta", "extra"]]]]
    assert play.answer(rpc("IJ4APc", answer)).suggest("al") == ["alpha", "beta"]


@pytest.mark.parametrize("answer", [[], [None], [[None, ["TOKEN"]]], [[[]]]])
def test_no_suggestions(play, answer):
    assert play.answer(rpc("IJ4APc", answer)).suggest("al") == []


@pytest.mark.parametrize("answer", [["bad"], [["bad"]], [1], [[{}]]])
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("IJ4APc", answer)).suggest("al")


def test_an_empty_term_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="Term"):
        play.suggest("")
