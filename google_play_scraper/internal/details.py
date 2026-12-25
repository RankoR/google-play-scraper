"""The complete record of an application, and the requests that return it."""

from typing import Any, Dict, List, Optional, Union

from .compatibility import read_countries, read_pc_version, read_wear_os
from .data_safety import read_data_safety
from .extractor import (
    ElementSpec, at, integer, nonempty, plain_text, text, timestamp, url,
)
from .labels import read_chart_rank, read_children, read_tags
from .listing import RECORD_SPECS, read_fields, store_link
from .operation import NOT_FOUND, HttpRequest, Locale, rpc_batch_request
from .parser import ScriptDataParser, parse_rpc_batch
from .permissions import read_permissions
from .signing import read_signing_certificates
from ..constants import Availability
from ..exceptions import AppNotFound, GooglePlayError, ParsingError, RpcError
from ..models import AppDetails, DescriptionTranslation, DeveloperLegalInfo


def read_histogram(data: Any) -> Optional[Dict[str, int]]:
    # Google sends a zero for stars that nobody gave.
    counts = {str(stars): integer(at(data, stars, 1)) for stars in range(1, 6)}
    return {stars: count for stars, count in counts.items() if count is not None} or None


def read_legal_info(legal: Any) -> Optional[DeveloperLegalInfo]:
    name = nonempty(at(legal, 0))
    if name is None:
        return None
    return DeveloperLegalInfo(
        name=name,
        email=nonempty(at(legal, 1, 0)),
        address=nonempty(at(legal, 2, 0)),
        phone=nonempty(at(legal, 3)),
    )


def read_availability(status: Any) -> Optional[Availability]:
    if status == []:
        return Availability.UNAVAILABLE
    codes = {1: Availability.PRE_REGISTRATION, 2: Availability.AVAILABLE}
    code = integer(at(status, 0))
    return None if code is None else codes.get(code)


DETAIL_SPECS = {
    "min_installs": ElementSpec([13, 1], integer),
    "max_installs": ElementSpec([13, 2], integer),
    "ratings": ElementSpec([51, 2, 1], integer),
    "reviews": ElementSpec([51, 3, 1], integer),
    "histogram": ElementSpec([51, 1], read_histogram),
    "availability": ElementSpec([18], read_availability),
    "target_sdk": ElementSpec([140, 1, 0, 0, 0], integer),
    "min_sdk": ElementSpec([140, 1, 1, 0, 0, 0], integer),
    "countries": ElementSpec([84, 4], read_countries),
    "wear_os": ElementSpec([93], read_wear_os),
    "chart_rank": ElementSpec([58], read_chart_rank),
    # These two are HTML, unlike the rating itself.
    "content_descriptors": ElementSpec([9, 2, 1], lambda value: plain_text(nonempty(value))),
    "interactive_elements": ElementSpec([9, 3, 1], lambda value: plain_text(nonempty(value))),
    "android_version": ElementSpec([140, 1, 1, 0, 0, 1], nonempty),
    "developer_url": ElementSpec([68, 1, 4, 2], store_link),
    "developer_email": ElementSpec([69, 1, 0], text),
    "developer_website": ElementSpec([69, 0, 5, 2], url),
    # The second place holds the address of the legal entity.
    "developer_address": ElementSpec([69, 2, 0], nonempty, fallback_path=[69, 4, 2, 0]),
    "developer_phone": ElementSpec([69, 3], nonempty),
    "developer_legal": ElementSpec([69, 4], read_legal_info),
    "privacy_policy": ElementSpec([99, 0, 5, 2], url),
    "genre_id": ElementSpec([79, 0, 0, 2], text),
    "released": ElementSpec([10, 0], text),
    "released_at": ElementSpec([10, 1, 0], timestamp),
    "updated": ElementSpec([145, 0, 1, 0], timestamp),
    "version": ElementSpec([140, 0, 0, 0], text),
    "recent_changes": ElementSpec([144, 1, 1], plain_text),
}


# Numbers of the record fields that are read here. A number is one higher than the
# index of the field. An unknown number makes Google refuse the whole call.
RECORD_FIELDS = [
    1, 10, 11, 13, 14, 19, 20, 49, 52, 58, 59, 69, 70, 72, 73, 74, 75, 79, 80, 85, 94, 95, 96,
    97, 100, 101, 112, 117, 119, 141, 145, 146, 155, 161, 169, 187,
]

# Without the option at index 22, Google rejects the whole call for field 145, the
# recent changes. Without the one at index 7, it leaves out field 75, the permissions,
# and reports no error.
RECORD_OPTIONS = [[None] * 7 + [[None, 2]] + [None] * 14 + [[1]]]


def apps_request(app_ids: List[str], locale: Locale) -> HttpRequest:
    # An item is an ID with its type; 7 is an Android application.
    calls = [
        [None, None, [RECORD_FIELDS], RECORD_OPTIONS, None, [[app_id, 7]]]
        for app_id in app_ids
    ]
    return rpc_batch_request("Ws7gDc", calls, locale)


def app_page_request(app_id: str, locale: Locale) -> HttpRequest:
    return HttpRequest("GET", "/store/apps/details", {"id": app_id, **locale})


def parse_apps(body: str, app_ids: List[str]) -> List[Union[AppDetails, GooglePlayError]]:
    """Reads the details or the error of each application of a request."""
    answers = parse_rpc_batch(body, "Ws7gDc", len(app_ids), "app")
    return [_read_answer(answer, app_id) for answer, app_id in zip(answers, app_ids)]


def _read_answer(answer: Any, app_id: str) -> Union[AppDetails, GooglePlayError]:
    if isinstance(answer, RpcError) and answer.code == NOT_FOUND:
        return AppNotFound(f"App not found: {app_id}")
    if isinstance(answer, GooglePlayError):
        return answer
    try:
        return parse_record(at(answer, 1, 2), app_id)
    except ParsingError as error:
        return error


def parse_app_page(html: str, app_id: str) -> AppDetails:
    """Parses the page of the website, which embeds the same answer."""
    payload = ScriptDataParser.parse(html).get("ds:5")
    if payload is None:
        # The texts of the error page are localized, its markup is not.
        if 'id="error-section"' in html:
            raise AppNotFound(f"App not found: {app_id}")
        raise ParsingError(f"Unexpected app response: no data for {app_id}")
    app = parse_record(at(payload, 1, 2), app_id)
    app.from_web_page = True
    return app


def parse_record(record: Any, app_id: str) -> AppDetails:
    try:
        return _read_record(record, app_id)
    except GooglePlayError:
        raise
    except Exception as error:
        raise ParsingError(
            f"Unexpected app response: cannot read {app_id}: {error!r:.200}"
        ) from error


def _read_record(record: Any, app_id: str) -> AppDetails:
    fields = read_fields(record, {**RECORD_SPECS, **DETAIL_SPECS})
    if fields["title"] is None:
        raise ParsingError(f"Unexpected app response: no title for {app_id}")
    fields["countries"] = fields["countries"] or []
    availability = fields["availability"]
    return AppDetails(
        app_id=app_id,
        available=None if availability is None else availability == Availability.AVAILABLE,
        description_translation=read_translation(record),
        # Google leaves out the fields of these two when they do not apply.
        contains_ads=at(record, 48) is not None,
        is_government=at(record, 168) is not None,
        offers_iap=offers_iap(at(record, 19)),
        data_safety=read_data_safety(record),
        permissions=read_permissions(record),
        signing_certificates=read_signing_certificates(record),
        pc_version=read_pc_version(record),
        tags=read_tags(at(record, 118)),
        children=read_children(record),
        **fields,
    )


def read_translation(record: Any) -> Optional[DescriptionTranslation]:
    if nonempty(at(record, 12, 0, 0, 1)) is None:
        return None
    original = text(at(record, 72, 0, 1))
    return DescriptionTranslation(
        source_language=nonempty(at(record, 12, 1)),
        target_language=nonempty(at(record, 12, 2)),
        original_description=plain_text(original),
        original_description_html=original,
    )


def offers_iap(slot: Any) -> bool:
    """Reads the field for in-app purchases, which is missing when there are none.

    It holds a price range. It held a number before, with zero for none.
    """
    first: Optional[Any] = at(slot, 0)
    if isinstance(first, (int, str)):
        return bool(first.strip() if isinstance(first, str) else first)
    return bool(slot)
