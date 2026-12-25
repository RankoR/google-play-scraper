"""Events, offers and major updates that the page of an application announces."""

import logging
from typing import Any, List, Optional

from .app_rows import parse_row, row_request
from .arguments import check_app_id
from .extractor import ElementSpec, at, extract_from_spec, nonempty, text, timestamp, url
from .listing import link_path, store_link
from .operation import HttpRequest, Locale, Operation, rpc_batch_request
from .parser import parse_rpc_batch
from ..constants import AppEventKind
from ..exceptions import GooglePlayError, ParsingError
from ..models import AppEvent

logger = logging.getLogger(__name__)

EVENT_PATH = "/store/apps/eventdetails/"

# 68 is the component for events, and the item type 7 an Android application.
PAGE_SPEC = [[8, [20, 50]], None, None, [68], [None, None, None, [[[[7, 68], [[1]]]]]]]


def read_kind(fields: Any) -> Optional[AppEventKind]:
    """Reads the kind, which has no code of its own: each one fills another field."""
    kinds = (AppEventKind.EVENT, AppEventKind.OFFER, AppEventKind.MAJOR_UPDATE)
    return next((kind for index, kind in enumerate(kinds) if at(fields, index) is not None), None)


EVENT_SPECS = {
    "kind": ElementSpec([3, 1], read_kind),
    "kind_text": ElementSpec([3, 0], nonempty),
    "title": ElementSpec([1, 0], text),
    "description": ElementSpec([1, 1], nonempty),
    "start": ElementSpec([2, 1, 0, 0, 0], timestamp),
    "end": ElementSpec([2, 1, 0, 1, 0], timestamp),
    "image": ElementSpec([4, 0, 3, 2], url),
}


def fetch_events(app_id: str, locale: Locale) -> Operation[List[AppEvent]]:
    check_app_id(app_id)
    request = row_request("ZittHe", app_id, locale)
    # The list has neither dates nor descriptions. Google now and then sends an empty one
    # for an application that has events, so one empty answer proves nothing.
    event_ids = parse_event_ids((yield request)) or parse_event_ids((yield request))
    if not event_ids:
        return []
    return parse_events((yield events_request(event_ids, locale)), event_ids)


def events_request(event_ids: List[str], locale: Locale) -> HttpRequest:
    calls = [[None, event_id, PAGE_SPEC] for event_id in event_ids]
    return rpc_batch_request("QegzEc", calls, locale)


def parse_event_ids(body: str) -> List[str]:
    entries = parse_row(body, "ZittHe", "events")
    # The list names an event only in the link to its page.
    links = [link_path(at(entry, 7, 4, 2)) for entry in entries]
    found = [link.removeprefix(EVENT_PATH) for link in links if link.startswith(EVENT_PATH)]
    event_ids = [event_id for event_id in found if event_id]
    if len(event_ids) < len(entries):
        if not event_ids:
            raise ParsingError("Unexpected events response: no event with a readable link")
        logger.warning("events: skipping events without a readable link")
    return event_ids


def parse_events(body: str, event_ids: List[str]) -> List[AppEvent]:
    """Returns the events that still exist.

    One that cannot be read is skipped, unless that holds for all of them.
    """
    events = []
    failure = None
    answers = parse_rpc_batch(body, "QegzEc", len(event_ids), "events")
    for event_id, answer in zip(event_ids, answers):
        try:
            if isinstance(answer, GooglePlayError):
                raise answer
            event = read_event(answer, event_id)
        except GooglePlayError as error:
            logger.warning("events: skipping the unreadable event %s: %s", event_id, error)
            failure = failure or error
        else:
            if event:
                events.append(event)
    if failure and not events:
        raise failure
    return events


def read_event(answer: Any, event_id: str) -> Optional[AppEvent]:
    """Returns `None` for an event that no longer exists."""
    fields = extract_from_spec(at(answer, 0, 1, 0, 35, 4), EVENT_SPECS)
    if fields["title"] is None:
        # Google sends the visitor to another page when the event is gone.
        if at(answer, 1, 4, 2) == f"{EVENT_PATH}notfound":
            return None
        raise ParsingError("Unexpected events response: no event with a title")
    page = store_link(EVENT_PATH + event_id)
    if page is None:
        raise ParsingError("Unexpected events response: no valid ID")
    return AppEvent(id=event_id, url=page, **fields)
