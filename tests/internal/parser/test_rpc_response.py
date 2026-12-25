import json
import pickle

import pytest

from google_play_scraper import ParsingError, RpcError
from google_play_scraper.internal.parser import parse_rpc_response

ROW = ["wrb.fr", "RPC", "[1, 2]", None]


@pytest.mark.parametrize(
    "body",
    [
        json.dumps([ROW]),
        ")]}'\n" + json.dumps([ROW]),
        f")]}}'\n\n24\n{json.dumps([ROW])}\n25\n[[\"e\", 4]]\n",
        json.dumps([["wrb.fr", "OTHER", "[9]", None], ROW, ["di", 12]]),
        json.dumps([[ROW]]),
        f"24\r\n{json.dumps([ROW])}\r\n25\r\n",
        "\n".join(["[[broken]]", json.dumps([["other", "RPC", "[9]"]]), json.dumps([ROW])]),
    ],
    ids=[
        "plain", "prefixed", "chunked", "among other rows", "nested", "with CRLF",
        "after unreadable lines",
    ],
)
def test_finds_the_answer_to_a_call(body):
    assert parse_rpc_response(body, "RPC", "test") == [1, 2]


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\x85"])
def test_a_text_with_a_line_separator_does_not_cut_a_chunk(separator):
    text = f"one{separator}two"
    row = ["wrb.fr", "RPC", f'["{text}"]', None]
    chunk = json.dumps([row], ensure_ascii=False)
    assert parse_rpc_response(f")]}}'\n\n24\n{chunk}\n25\n[[\"e\", 4]]\n", "RPC", "test") == [text]


@pytest.mark.parametrize(
    "body",
    [
        "",
        "not json",
        "[]",
        "{}",
        "[[broken]]",
        json.dumps([["wrb.fr", "OTHER", "[1]", None]]),
        json.dumps([["other", "RPC", "[1]"]]),
        json.dumps([["wrb.fr"]]),
        json.dumps([["wrb.fr", "RPC"]]),
        json.dumps([["wrb.fr", "RPC", None]]),
        json.dumps([["wrb.fr", "RPC", None, None, None, ["?"]]]),
        json.dumps([["wrb.fr", "RPC", ""]]),
        json.dumps([["wrb.fr", "RPC", "[1,"]]),
        json.dumps([["wrb.fr", "RPC", [1]]]),
    ],
)
def test_an_answer_that_cannot_be_read_is_an_error(body):
    with pytest.raises(ParsingError, match="Unexpected test response"):
        parse_rpc_response(body, "RPC", "test")


@pytest.mark.parametrize(
    "code, text",
    [(5, "test request rejected with RPC status 5 (not found)"),
     (99, "test request rejected with RPC status 99")],
)
def test_a_rejected_call_reports_its_status(code, text):
    body = json.dumps([["wrb.fr", "RPC", None, None, None, [code], "generic"]])
    with pytest.raises(RpcError) as caught:
        parse_rpc_response(body, "RPC", "test")
    assert (caught.value.code, str(caught.value)) == (code, text)
    copy = pickle.loads(pickle.dumps(caught.value))
    assert (copy.code, str(copy)) == (code, text)
