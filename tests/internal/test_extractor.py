import time
from datetime import datetime, timezone

import pytest

from google_play_scraper.internal.extractor import (
    ElementSpec, at, boolean, extract_from_spec, fields, integer, items, nonempty, number,
    plain_text, text, timestamp, url,
)


def test_at_follows_positions():
    value = ["zero", [None, ["deep"]]]
    assert at(value, 0) == "zero"
    assert at(value, 1, 1, 0) == "deep"
    assert at(value) is value


@pytest.mark.parametrize("path", [[9], [1, 0, 5], [0, 0], [1, 1, 0]])
def test_at_returns_none_for_missing_steps_and_other_types(path):
    assert at(["zero", [None, 1]], *path) is None


def test_at_reads_folded_fields_at_any_depth():
    message = ["title", None, {"2": "second", "146": [{"1": ["deep"]}]}]
    assert at(message, 0) == "title"
    assert at(message, 1) == "second"
    assert at(message, 145, 0, 0) == "deep"
    assert at([{"3": 0}], 2) == 0


def test_at_prefers_the_value_in_its_own_place():
    assert at(["own", {"1": "folded"}], 0) == "own"
    # The object itself is no field.
    assert at(["title", {"5": 1}], 1) is None
    assert at([{}], 0) is None


def test_items_is_always_a_list():
    assert items([[1, 2]], 0) == [1, 2]
    assert items([1, 2]) == [1, 2]
    assert items([], 0) == items(["text"], 0) == items(None) == []


def test_fields_yields_the_numbers_of_all_set_fields():
    assert list(fields(["a", None, 0, {"7": "b", "x": 1}])) == [(1, "a"), (3, 0), (7, "b")]
    # Only an object at the end holds folded fields.
    assert list(fields([{"7": "b"}, "a"])) == [(1, {"7": "b"}), (2, "a")]
    assert list(fields([])) == list(fields(None)) == list(fields("text")) == []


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
        (timestamp, 1_600_000_000, datetime(2020, 9, 13, 12, 26, 40, tzinfo=timezone.utc)),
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


@pytest.mark.parametrize("zone", ["UTC", "Europe/Berlin", "America/New_York"])
def test_dates_do_not_depend_on_the_time_zone_of_the_computer(monkeypatch, zone):
    # One o'clock comes twice in Berlin on this day.
    before, after = 1_729_987_200, 1_729_990_800
    with monkeypatch.context() as patch:
        patch.setenv("TZ", zone)
        time.tzset()
        dates = [timestamp(before).isoformat(), timestamp(after).isoformat()]
    time.tzset()
    assert dates == ["2024-10-27T00:00:00+00:00", "2024-10-27T01:00:00+00:00"]


def test_url_accepts_web_links():
    assert str(url("https://example.test/a?b=1")) == "https://example.test/a?b=1"


def test_plain_text_decodes_entities_and_keeps_line_breaks():
    markup = (
        "One<br>Two<br/>Three<BR><b>Bold</b> &amp; &#39;quoted&#39; "
        "&quot;hi&quot; &lt;tag&gt;"
    )
    assert plain_text(markup) == "One\r\nTwo\r\nThree\r\nBold & 'quoted' \"hi\" <tag>"
    assert plain_text("Plain text, 1 < 2 and <3") == "Plain text, 1 < 2 and <3"


@pytest.mark.parametrize(
    "markup, expected",
    [
        ("<p>One</p><p>Two</p>", "One\r\nTwo"),
        ("<div>One<div>Two</div></div>Three", "One\r\nTwo\r\nThree"),
        ("One<br><h1>Title</h1><b>Two</b> three", "One\r\nTitle\r\nTwo three"),
        ("List:<ul><li>One</li><li>Two</li></ul>End", "List:\r\nOne\r\nTwo\r\nEnd"),
        ("One<hr>Two<P>Three &amp; four", "One\r\nTwo\r\nThree & four"),
        ("<p>One</p> <p>Two</p>", "One \r\nTwo"),
    ],
)
def test_a_block_starts_on_a_new_line(markup, expected):
    assert plain_text(markup) == expected


@pytest.mark.parametrize(
    "markup, expected",
    [
        ("<h3><b>Title</b></h3><br><br><p>One</p>", "Title\r\n\r\nOne"),
        ("<h3>Title</h3> <br>One", "Title \r\nOne"),
        ("<ul><br>  <li>One</li><br>  <li>Two</li><br></ul>", "\r\n  One\r\n  Two\r\n"),
        ("<p>One</p>\n<p>Two</p>\nThree", "One\nTwo\nThree"),
        ("<div><p></p><p>One</p></div><hr>", "One"),
        ("One <b>two</b><i>three</i><span>four</span>", "One twothreefour"),
    ],
)
def test_a_block_adds_no_line_break_to_an_existing_one(markup, expected):
    assert plain_text(markup) == expected


def test_an_unusable_first_value_leads_to_the_fallback_path():
    spec = ElementSpec([0], nonempty, fallback_path=[1])
    assert spec.extract(["first", "second"]) == "first"
    assert spec.extract([" ", "second"]) == "second"
    assert spec.extract([" ", ""]) is None


def test_a_failing_converter_yields_none():
    spec = ElementSpec([0], lambda value: value / 2)
    assert spec.extract([7]) == 3.5
    assert spec.extract(["text"]) is None
    assert spec.extract([None]) is None


def test_a_table_yields_every_name_even_without_a_value():
    specs = {"first": ElementSpec([0]), "missing": ElementSpec([5])}
    assert extract_from_spec(["value"], specs) == {"first": "value", "missing": None}
