"""Reads values out of the nested arrays that Google Play sends."""

from datetime import datetime
from html.parser import HTMLParser
from typing import Any, Callable, Optional

from pydantic import HttpUrl, TypeAdapter, ValidationError

_URL = TypeAdapter(HttpUrl)


def at(value: Any, *path: int | str) -> Any:
    """Follows a path of list indexes and object keys.

    Returns `None` when a step is missing, null, or of another type.
    """
    for key in path:
        if isinstance(key, str):
            value = value.get(key) if isinstance(value, dict) else None
        elif isinstance(key, int):
            in_range = isinstance(value, list) and 0 <= key < len(value)
            value = value[key] if in_range else None
        else:
            return None
        if value is None:
            return None
    return value


def items(value: Any, *path: int | str) -> list:
    """Returns the list at a path, or an empty one when there is none."""
    found = at(value, *path)
    return found if isinstance(found, list) else []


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
        return datetime.fromtimestamp(value)
    except (OverflowError, OSError, ValueError):
        return None


class _TextCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "br":
            self.parts.append("\r\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def plain_text(value: Any) -> Optional[str]:
    """Removes the markup of a text, decodes its entities, and keeps line breaks."""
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
            path: list[int | str],
            transformer: Optional[Callable[[Any], Any]] = None,
            fallback_path: Optional[list[int | str]] = None
    ):
        self.path = path
        self.transformer = transformer
        self.fallback_path = fallback_path

    def extract(self, source: Any) -> Any:
        value = self._read(source, self.path)
        if value is None and self.fallback_path:
            value = self._read(source, self.fallback_path)
        return value

    def _read(self, source: Any, path: list[int | str]) -> Any:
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
