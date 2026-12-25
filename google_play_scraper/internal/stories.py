"""Stories by the editors of Google Play that feature an application."""

import logging
from typing import Any, List, Optional

from .app_rows import parse_row, row_request
from .arguments import check_app_id
from .extractor import ElementSpec, at, extract_from_spec, nonempty, plain_text, url
from .listing import query_param, store_link
from .operation import Locale, Operation
from ..exceptions import ParsingError
from ..models import EditorialStory

logger = logging.getLogger(__name__)

STORY_SPECS = {
    "title": ElementSpec([2, 1], plain_text),
    "subtitle": ElementSpec([3, 1], lambda value: plain_text(nonempty(value))),
    "label": ElementSpec([6], nonempty),
    "image": ElementSpec([4, 3, 2], url),
}


def fetch_stories(app_id: str, locale: Locale) -> Operation[List[EditorialStory]]:
    check_app_id(app_id)
    return parse_stories((yield row_request("yowZ5", app_id, locale)))


def parse_stories(body: str) -> List[EditorialStory]:
    entries = parse_row(body, "yowZ5", "stories")
    stories = [story for entry in entries if (story := read_story(entry))]
    if len(stories) < len(entries):
        if not stories:
            raise ParsingError("Unexpected stories response: no readable story")
        logger.warning("stories: skipping stories without a link or a title")
    return stories


def read_story(entry: Any) -> Optional[EditorialStory]:
    link = at(entry, 7, 4, 2)
    page, story_id = store_link(link), query_param(link, "id")
    fields = extract_from_spec(entry, STORY_SPECS)
    if not page or page.path != "/store/apps/editorial" or not story_id or not fields["title"]:
        return None
    return EditorialStory(id=story_id, url=page, **fields)
