"""Checks of the arguments that the methods have in common.

Google answers many invalid values with an empty list, which would look like a
correct result.
"""

from ..constants import Age

AGE_CODES = {Age.FIVE_UNDER: 2, Age.SIX_EIGHT: 3, Age.NINE_UP: 4}


def check_app_id(value: str) -> str:
    if not value or any(char.isspace() or not char.isprintable() for char in value):
        raise ValueError(f"app_id cannot be empty or contain spaces: {value!r}")
    return value


def check_text(name: str, value: str) -> str:
    if not value or not value.strip():
        raise ValueError(f"{name} cannot be empty")
    return value


def check_developer_id(value: str) -> str:
    # Google answers the name of a developer with an empty list.
    if not (value.isascii() and value.isdigit()):
        raise ValueError(f"developer_id must be the numeric ID of the developer: {value!r}")
    return value
