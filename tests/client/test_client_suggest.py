import pytest

from google_play_scraper import ParsingError
from tests.fixtures import empty_rpc, rpc, suggestions_rpc


def test_reads_the_terms(play):
    assert play.answer(suggestions_rpc("alpha", "beta")).suggest("al") == ["alpha", "beta"]


def test_sends_the_term_and_the_locale(play):
    play.answer(empty_rpc("IJ4APc")).suggest('a "term"', lang="pt", country="br")
    (request,) = play.requests
    assert request.params == {"rpcids": "IJ4APc", "hl": "pt", "gl": "br"}
    assert request.calls[0].arguments == [[None, ['a "term"'], [10], [2], 4]]


def test_skips_entries_without_a_text(play, caplog):
    answer = [[[["alpha"], None, [], [1], ["beta", "extra"]]]]
    assert play.answer(rpc("IJ4APc", answer)).suggest("al") == ["alpha", "beta"]
    assert len(caplog.records) == 1


@pytest.mark.parametrize(
    "answer", [[], [None], [[None, ["TOKEN"]]], [[[]]], ["bad"], [["bad"]], [1], [[[[1], [""]]]]]
)
def test_an_unknown_format_is_an_error(play, answer):
    with pytest.raises(ParsingError):
        play.answer(rpc("IJ4APc", answer)).suggest("al")


def test_an_empty_term_is_rejected_without_a_request(play):
    with pytest.raises(ValueError, match="term"):
        play.suggest("")
