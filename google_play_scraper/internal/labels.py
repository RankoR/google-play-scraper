"""Labels in the record of an application: chart rank, tags, audience of children."""

from typing import Any, List, Optional, Union

from .arguments import AGE_CODES
from .extractor import at, fields, integer, items, nonempty
from .listing import store_link
from ..constants import Category
from ..models import ChartRank, ChildrenAudience, Tag, TeacherNote

AGES = {code: age for age, code in AGE_CODES.items()}


def read_category(value: Any) -> Union[Category, str, None]:
    """Returns the ID of a category as plain text when this version does not know it."""
    category = nonempty(value)
    return Category(category) if category in set(Category) else category


def read_chart_rank(label: Any) -> Optional[ChartRank]:
    # The position is a text such as `#2`, with the same digits in every language.
    chart, rank = nonempty(at(label, 0)), integer(at(label, 2))
    return ChartRank(rank=rank, chart=chart) if chart and rank else None


def read_tags(tags: Any) -> List[Tag]:
    """Reads the tags in the order of the website."""
    return [
        Tag(
            id=nonempty(at(tag, 3)),
            name=name,
            category=read_category(at(tag, 2)),
            url=store_link(at(tag, 1, 4, 2)),
        )
        for tag in _labelled(tags) if (name := nonempty(at(tag, 0)))
    ]


def read_children(record: Any) -> Optional[ChildrenAudience]:
    # Most applications have the field. It names ages only for an audience of children.
    ages = nonempty(at(record, 111, 2))
    if ages is None:
        return None
    codes = [integer(at(entry, 0)) for entry in items(record, 111, 7)]
    return ChildrenAudience(
        ages=ages,
        age_ranges=[AGES[code] for code in codes if code in AGES],
        # 1 and 2 are two forms of the badge. The codes 3 and 4 only name the ages.
        teacher_approved=integer(at(record, 111, 0)) in (1, 2),
        teacher_notes=[
            TeacherNote(title=title, points=[p for p in items(note, 1) if nonempty(p)])
            for number, notes in fields(at(record, 116))
            if number != 1  # The first heading repeats the ages.
            for note in _labelled(notes) if (title := nonempty(at(note, 0)))
        ],
    )


def _labelled(value: Any) -> List[list]:
    """Finds the entries of a list whose nesting varies.

    An entry starts with its name and a list, which can be missing.
    """
    if not isinstance(value, list) or not value:
        return []
    has_name = isinstance(at(value, 0), str) and isinstance(at(value, 1), (list, type(None)))
    # A list with one text holds a reason, not a name.
    if has_name and (len(value) > 1 or isinstance(value[-1], dict)):
        return [value]
    return [entry for _, child in fields(value) for entry in _labelled(child)]
