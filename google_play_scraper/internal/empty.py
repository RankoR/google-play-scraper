"""The forms of an answer without entries.

Google Play has few of them. Any other answer without a readable entry has an unknown
format, which is an error and no empty result.
"""

from typing import Any, Optional

from .arguments import is_whole
from .extractor import at, fields


def is_empty_page(answer: Any, page: int, token: Optional[str] = None) -> bool:
    """Tells whether the page at an index of an answer is one without sections."""
    return at(answer, page, 1) is None and has_only_sections(answer, page, token)


def has_only_sections(answer: Any, page: int, token: Optional[str] = None) -> bool:
    """Tells whether an answer holds nothing but the sections of a page.

    Behind the sections, a page has a field for the token of the next page, a flag and a
    tracking text. The answer to a search has tracking texts behind the page too.
    """
    rest = {number: value for number, value in fields(at(answer, page)) if number != 2}
    if set(rest) != {4, 5, 6} or not isinstance(rest[4], list):
        return False
    others = [value for number, value in fields(answer) if number != page + 1]
    return (
        dict(fields(rest[4])) == ({2: token} if token else {})
        # The website sends a number, and the calls `true` or `false`, which are equal to it.
        and rest[5] in (0, 1)
        and all(_is_tracking(value) for value in [rest[6], *others])
    )


def lacks_suggestions(answer: Any) -> bool:
    if [number for number, _ in fields(answer)] != [1]:
        return False
    rest = dict(fields(at(answer, 0)))
    return set(rest) == {2, 3} and _is_tracking(rest[2]) and _is_lifetime(rest[3])


def lacks_review(answer: Any) -> bool:
    rest = dict(fields(answer))
    return set(rest) == {3} and _is_lifetime(rest[3])


def _is_tracking(value: Any) -> bool:
    return isinstance(value, list) and (
        not value or (len(value) == 1 and isinstance(value[0], str))
    )


def _is_lifetime(value: Any) -> bool:
    """Tells whether a value has the form `[[None, [[1800], None, [72000]]]]`.

    The numbers are the seconds for which a browser may keep the answer.
    """
    seconds = [at(value, 0, 1, 0, 0), at(value, 0, 1, 2, 0)]
    return all(is_whole(number) for number in seconds) and (
        value == [[None, [[seconds[0]], None, [seconds[1]]]]]
    )
