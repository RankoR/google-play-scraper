from datetime import datetime

import pytest

from google_play_scraper.internal.extractor import (
    ElementSpec, at, boolean, integer, items, nonempty, number, plain_text, text, timestamp, url,
)


def test_at_follows_indexes_and_keys():
    value = ["zero", [None, {"key": ["deep"]}]]
    assert at(value, 0) == "zero"
    assert at(value, 1, 1, "key", 0) == "deep"
    assert at(value) is value


@pytest.mark.parametrize("path", [[9], [-1], [1, 0, 5], [0, 0], ["key"], [1, 1, 0], [1.5]])
def test_at_returns_none_for_missing_steps_and_other_types(path):
    assert at(["zero", [None, {"key": 1}]], *path) is None


def test_items_is_always_a_list():
    assert items([[1, 2]], 0) == [1, 2]
    assert items([1, 2]) == [1, 2]
    assert items([], 0) == items(["text"], 0) == items(None) == []


@pytest.mark.parametrize(
    "convert, value, expected",
    [
        (text, "a", "a"),
        (text, "", ""),
        (text, 1, None),
        (nonempty, " a ", " a "),
        (nonempty, "  ", None),
        (nonempty, ["a"], None),
        (integer, 7, 7),
        (integer, 0, 0),
        (integer, "1,234+", 1234),
        (integer, "none", None),
        (integer, -1, None),
        (integer, True, None),
        (integer, 1.5, None),
        (number, 4.5, 4.5),
        (number, 4, 4.0),
        (number, "4,7", 4.7),
        (number, "good", None),
        (number, True, None),
        (number, [4], None),
        (boolean, True, True),
        (boolean, 0, False),
        (boolean, 1, True),
        (boolean, "yes", None),
        (boolean, None, None),
        (url, "not a link", None),
        (url, "ftp://example.test", None),
        (url, 1, None),
        (timestamp, 1_600_000_000, datetime.fromtimestamp(1_600_000_000)),
        (timestamp, 0, None),
        (timestamp, None, None),
        (timestamp, "1600000000", None),
        (timestamp, 10**30, None),
        (plain_text, None, None),
        (plain_text, "", ""),
    ],
)
def test_converters_return_none_for_unusable_values(convert, value, expected):
    assert convert(value) == expected


def test_url_accepts_web_links():
    assert str(url("https://example.test/a?b=1")) == "https://example.test/a?b=1"


def test_plain_text_decodes_entities_and_keeps_line_breaks():
    markup = (
        "One<br>Two<br/>Three<BR><b>Bold</b> &amp; &#39;quoted&#39; "
        "&quot;hi&quot; &lt;tag&gt;"
    )
    assert plain_text(markup) == "One\r\nTwo\r\nThree\r\nBold & 'quoted' \"hi\" <tag>"
    assert plain_text("Plain text, 1 < 2 and <3") == "Plain text, 1 < 2 and <3"


def test_an_unusable_first_value_leads_to_the_fallback_path():
    spec = ElementSpec([0], nonempty, fallback_path=[1])
    assert spec.extract(["first", "second"]) == "first"
    assert spec.extract([" ", "second"]) == "second"
    assert spec.extract([" ", ""]) is None
