"""Reads values out of the nested arrays that Google Play sends."""

from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any, Callable, Iterator, Optional, Tuple

from pydantic import HttpUrl, TypeAdapter, ValidationError

_URL = TypeAdapter(HttpUrl)


def at(message: Any, *path: int) -> Any:
    """Follows a path of field positions through nested messages.

    Field `n` of a message is at index `n - 1` of its list. Google may instead fold
    any run of fields into one object at the end of the list, keyed by the field
    number: `["title", {"146": [...]}]`. Both forms are read at any depth.

    Returns `None` when a step is missing, null, or of another type.
    """
    for index in path:
        message = _field(message, index)
        if message is None:
            return None
    return message


def _field(message: Any, index: int) -> Any:
    if not isinstance(message, list):
        return None
    value = message[index] if index < len(message) else None
    if message and isinstance(message[-1], dict):
        folded = message[-1]
        if value is None or value is folded:
            return folded.get(str(index + 1))
    return value


def items(value: Any, *path: int) -> list:
    """Returns the list at a path, or an empty one when there is none."""
    found = at(value, *path)
    return found if isinstance(found, list) else []


def fields(message: Any) -> Iterator[Tuple[int, Any]]:
    """Yields the numbers and the values of the fields that are set in a message."""
    for number, value in enumerate(items(message), start=1):
        if isinstance(value, dict) and number == len(message):
            yield from ((int(key), folded) for key, folded in value.items() if key.isdecimal())
        elif value is not None:
            yield number, value


# Converters return `None` for a value that they cannot use. Google changes these
# formats without notice, and one odd field must not make the rest unreadable.


def text(value: Any) -> Optional[str]:
    return value if isinstance(value, str) else None


def nonempty(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and value.strip() else None


def integer(value: Any) -> Optional[int]:
    """Reads a count, also from a text such as `1,234+`."""
    if isinstance(value, str):
        digits = "".join(char for char in value if char in "0123456789")
        return int(digits) if digits else None
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def number(value: Any) -> Optional[float]:
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.replace(",", ".")
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def boolean(value: Any) -> Optional[bool]:
    return bool(value) if isinstance(value, int) else None


def url(value: Any) -> Optional[HttpUrl]:
    try:
        return _URL.validate_python(value)
    except ValidationError:
        return None


def timestamp(value: Any) -> Optional[datetime]:
    if not isinstance(value, int) or not value:
        return None
    try:
        return datetime.fromtimestamp(value, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


# Elements that start on a new line and end with one.
_BLOCKS = {
    "blockquote", "center", "dd", "div", "dl", "dt", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
    "li", "ol", "p", "pre", "table", "tr", "ul",
}


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._line_has_text = False
        self._at_block = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "br":
            self._append("\r\n")
        elif tag in _BLOCKS:
            self._at_block = True

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCKS:
            self._at_block = True

    def handle_data(self, data: str) -> None:
        visible = data.lstrip()
        if visible and self._at_block:
            has_own_break = "\n" in data[:-len(visible)]
            if self._line_has_text and not has_own_break:
                self._append("\r\n")
            self._at_block = False
        self._append(data)

    def _append(self, part: str) -> None:
        self.parts.append(part)
        _, line_break, line = part.rpartition("\n")
        self._line_has_text = bool(line.strip()) or (self._line_has_text and not line_break)


def plain_text(value: Any) -> Optional[str]:
    """Removes the markup of a text, decodes its entities, and keeps line breaks.

    A block such as a paragraph is on lines of its own, without empty lines around it.
    """
    if not isinstance(value, str):
        return None
    collector = _TextCollector()
    collector.feed(value)
    collector.close()
    return "".join(collector.parts)


class ElementSpec:
    """
    Defines how to locate a piece of data within the complex nested arrays.

    The fallback path is read when the first one yields nothing.
    """

    def __init__(
            self,
            path: list[int],
            transformer: Optional[Callable[[Any], Any]] = None,
            fallback_path: Optional[list[int]] = None
    ):
        self.path = path
        self.transformer = transformer
        self.fallback_path = fallback_path

    def extract(self, source: Any) -> Any:
        value = self._read(source, self.path)
        if value is None and self.fallback_path:
            value = self._read(source, self.fallback_path)
        return value

    def _read(self, source: Any, path: list[int]) -> Any:
        value = at(source, *path)
        if value is None or self.transformer is None:
            return value
        try:
            return self.transformer(value)
        except Exception:
            return None


def extract_from_spec(source: Any, specs: dict[str, ElementSpec]) -> dict[str, Any]:
    """Applies a dictionary of ElementSpecs to a source object."""
    return {key: spec.extract(source) for key, spec in specs.items()}
