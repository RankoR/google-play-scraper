"""What users get back from JSON that they saved."""

import inspect
from datetime import datetime, timezone
from enum import Enum
from typing import Any, get_args, get_origin

import pytest
from pydantic import BaseModel

from google_play_scraper import AppDetails, Category, CategoryInfo, Review, Tag, models

MODELS = [
    model for _, model in inspect.getmembers(models, inspect.isclass)
    if issubclass(model, BaseModel) and model.__module__ == models.__name__
]


SIMPLE = {
    str: "text", int: 7, float: 4.5, bool: True,
    datetime: datetime(2020, 9, 13, 12, 26, 40, tzinfo=timezone.utc),
}


def example(annotation: Any) -> Any:
    """Makes a value for the type of a field, never `None` and never an empty list."""
    arguments = get_args(annotation)
    if get_origin(annotation) is dict:
        return {"1": 7}
    if get_origin(annotation) is list:
        is_enum = inspect.isclass(arguments[0]) and issubclass(arguments[0], Enum)
        return list(arguments[0]) if is_enum else [example(arguments[0])]
    if arguments:  # Optional, a union or an annotated type.
        return example(arguments[0])
    if annotation in SIMPLE:
        return SIMPLE[annotation]
    if issubclass(annotation, BaseModel):
        return complete(annotation)
    if issubclass(annotation, Enum):
        return next(iter(annotation))
    return "https://example.test/a?b=1"


def complete(model: Any) -> Any:
    return model(**{name: example(field.annotation) for name, field in model.model_fields.items()})


def with_types(value: Any) -> Any:
    """A category equals its text, so a comparison of values alone would not tell them apart."""
    if isinstance(value, BaseModel):
        return {name: with_types(getattr(value, name)) for name in type(value).model_fields}
    if isinstance(value, list):
        return [with_types(entry) for entry in value]
    return (type(value), value)


@pytest.mark.parametrize("model", MODELS)
def test_a_complete_model_survives_json_and_a_dictionary(model):
    original = complete(model)
    assert None not in original.model_dump().values()
    for copy in (
        model.model_validate_json(original.model_dump_json()),
        model.model_validate(original.model_dump()),
        model.model_validate(original.model_dump(mode="json")),
    ):
        assert with_types(copy) == with_types(original)


@pytest.mark.parametrize(
    "value, expected",
    [("GAME", Category.GAME), (Category.GAME, Category.GAME), ("FUTURE", "FUTURE")],
)
def test_a_known_category_is_never_plain_text(value, expected):
    data = {"name": "Example", "category": value, "parent": value}
    for info in (
        CategoryInfo(**data),
        CategoryInfo.model_validate(data),
        CategoryInfo.model_validate_json(CategoryInfo(**data).model_dump_json()),
        Tag(name="Example", category=value),
    ):
        assert (type(info.category), info.category) == (type(expected), expected)
    assert (type(CategoryInfo(**data).parent), CategoryInfo(**data).parent) == (
        type(expected), expected,
    )


def test_json_of_an_older_version_is_readable():
    app = AppDetails.model_validate_json(
        '{"app_id": "a.b", "title": "Example", "updated": "2020-09-13T14:26:40", "comments": [],'
        ' "min_installs": 0, "histogram": {}, "tags": [{"name": "Games", "category": "GAME"}]}'
    )
    # Nobody knows the time zone of the computer that saved it.
    assert app.updated == datetime(2020, 9, 13, 14, 26, 40)
    assert app.tags[0].category is Category.GAME
    review = Review.model_validate_json(
        '{"id": "1", "user_name": "Example", "score": 5, "date": "2020-09-13T14:26:40"}'
    )
    assert review.date == datetime(2020, 9, 13, 14, 26, 40)
