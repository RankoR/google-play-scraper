"""Checks of the arguments that the methods have in common.

Google answers many invalid values with an empty list, which would look like a
correct result. All checks run before the first request and raise `ValueError`, also for
a value of a wrong type.
"""

from typing import Any, Optional, Union

from ..constants import Age, Sort

AGE_CODES = {Age.FIVE_UNDER: 2, Age.SIX_EIGHT: 3, Age.NINE_UP: 4}

PRICE_CODES = {"all": 0, "free": 1, "paid": 2}


def check_app_id(value: str) -> str:
    if not value or any(
        char.isspace() or not char.isprintable() for char in _require_text("app_id", value)
    ):
        raise ValueError(f"app_id cannot be empty or contain spaces: {value!r}")
    return value


def check_text(name: str, value: str) -> str:
    if not value or not _require_text(name, value).strip():
        raise ValueError(f"{name} cannot be empty")
    return value


def check_developer_id(value: str) -> str:
    # Google answers the name of a developer with an empty list.
    if not (_require_text("developer_id", value).isascii() and value.isdigit()):
        raise ValueError(f"developer_id must be the numeric ID of the developer: {value!r}")
    return value


def check_num(value: int) -> int:
    if not is_whole(value):
        raise ValueError(f"num must be a whole number: {value!r}")
    return value


def is_whole(value: Any) -> bool:
    """Tells whether a value is an integer. `True` is one for Python, but no number here."""
    return isinstance(value, int) and not isinstance(value, bool)


def read_sort(value: Union[Sort, str, int]) -> Sort:
    return Sort(str(value))


def read_age(value: Union[Age, str, None]) -> Optional[int]:
    """Returns the number of an age range for the calls."""
    return None if value is None else AGE_CODES[Age(value)]


def read_price(value: str) -> int:
    """Returns the number of a price filter for the calls."""
    code = PRICE_CODES.get(value) if isinstance(value, str) else None
    if code is None:
        raise ValueError(f"price must be all, free or paid: {value!r}")
    return code


def _require_text(name: str, value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be text: {value!r}")
    return value
