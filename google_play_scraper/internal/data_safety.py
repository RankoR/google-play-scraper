"""The data-safety declaration in the record of an application."""

from typing import Any, List, Optional, Tuple

from .extractor import at, boolean, fields, integer, items, url
from ..constants import DataCategory, DataPurpose, DataType
from ..models import DataSafety, DeclaredData

# The codes of Google. A category is also the number of the field with its entries.
CATEGORIES = {
    1: DataCategory.PERSONAL_INFO,
    2: DataCategory.FINANCIAL_INFO,
    3: DataCategory.LOCATION,
    4: DataCategory.MESSAGES,
    5: DataCategory.PHOTOS_AND_VIDEOS,
    6: DataCategory.AUDIO,
    7: DataCategory.FILES_AND_DOCS,
    8: DataCategory.HEALTH_AND_FITNESS,
    9: DataCategory.CONTACTS,
    10: DataCategory.CALENDAR,
    12: DataCategory.DEVICE_OR_OTHER_IDS,
    13: DataCategory.APP_INFO_AND_PERFORMANCE,
    14: DataCategory.APP_ACTIVITY,
    15: DataCategory.WEB_BROWSING,
}

# Every category numbers its types on its own.
TYPES = {
    (1, 1): DataType.NAME,
    (1, 2): DataType.EMAIL_ADDRESS,
    (1, 3): DataType.ADDRESS,
    (1, 4): DataType.PHONE_NUMBER,
    (1, 7): DataType.RACE_AND_ETHNICITY,
    (1, 9): DataType.POLITICAL_OR_RELIGIOUS_BELIEFS,
    (1, 10): DataType.SEXUAL_ORIENTATION,
    (1, 11): DataType.OTHER_PERSONAL_INFO,
    (1, 12): DataType.USER_IDS,
    (2, 1): DataType.PAYMENT_INFO,
    (2, 2): DataType.PURCHASE_HISTORY,
    (2, 4): DataType.CREDIT_SCORE,
    (2, 5): DataType.OTHER_FINANCIAL_INFO,
    (3, 1): DataType.APPROXIMATE_LOCATION,
    (3, 2): DataType.PRECISE_LOCATION,
    (4, 1): DataType.EMAILS,
    (4, 2): DataType.SMS_OR_MMS,
    (4, 3): DataType.OTHER_IN_APP_MESSAGES,
    (5, 1): DataType.PHOTOS,
    (5, 2): DataType.VIDEOS,
    (6, 1): DataType.VOICE_OR_SOUND_RECORDINGS,
    (6, 2): DataType.MUSIC_FILES,
    (6, 3): DataType.OTHER_AUDIO_FILES,
    (7, 1): DataType.FILES_AND_DOCS,
    (8, 1): DataType.HEALTH_INFO,
    (8, 2): DataType.FITNESS_INFO,
    (9, 1): DataType.CONTACTS,
    (10, 1): DataType.CALENDAR_EVENTS,
    (12, 3): DataType.DEVICE_OR_OTHER_IDS,
    (13, 1): DataType.CRASH_LOGS,
    (13, 2): DataType.DIAGNOSTICS,
    (13, 3): DataType.OTHER_PERFORMANCE_DATA,
    (14, 4): DataType.OTHER_USER_CONTENT,
    (14, 5): DataType.OTHER_ACTIONS,
    (14, 6): DataType.APP_INTERACTIONS,
    (14, 7): DataType.IN_APP_SEARCH_HISTORY,
    (14, 8): DataType.INSTALLED_APPS,
    (15, 1): DataType.WEB_BROWSING_HISTORY,
}

PURPOSES = {
    1: DataPurpose.APP_FUNCTIONALITY,
    2: DataPurpose.ANALYTICS,
    3: DataPurpose.DEVELOPER_COMMUNICATIONS,
    4: DataPurpose.FRAUD_PREVENTION_SECURITY_AND_COMPLIANCE,
    5: DataPurpose.ADVERTISING_OR_MARKETING,
    6: DataPurpose.PERSONALIZATION,
    7: DataPurpose.ACCOUNT_MANAGEMENT,
}


def read_data_safety(record: Any) -> Optional[DataSafety]:
    declaration = at(record, 160, 0)
    if declaration is None:
        return None
    links = at(declaration, 2, 2)
    # Google also sends `false` where the developer was not asked: about both
    # practices when the application handles no data, and about the deletion when the
    # list for its links is missing.
    declares_data = boolean(at(declaration, 0)) is not False
    encrypted = boolean(at(declaration, 2, 0))
    deletable = boolean(at(declaration, 2, 1))
    shared, collected = _read_entries(declaration)
    return DataSafety(
        shared=shared,
        collected=collected,
        encrypted_in_transit=encrypted if encrypted or declares_data else None,
        deletion_on_request=(
            deletable if deletable or (declares_data and links is not None) else None
        ),
        # Two links and two flags. An unused link is an empty text.
        deletion_urls=[link for _, entry in fields(links) if (link := url(at(entry, 2)))],
        independent_security_review=boolean(at(declaration, 3, 0)) is True,
    )


def _read_entries(declaration: Any) -> Tuple[List[DeclaredData], List[DeclaredData]]:
    """Returns the shared and the collected data."""
    shared, collected = [], []
    for section in items(declaration, 1):
        for category, content in fields(section):
            for entry in items(content, 0):
                code = integer(at(entry, 0))
                if code is None:
                    continue
                data = DeclaredData(
                    category=CATEGORIES.get(category, DataCategory.UNKNOWN),
                    data_type=TYPES.get((category, code), DataType.UNKNOWN),
                    purposes=[
                        PURPOSES.get(purpose, DataPurpose.UNKNOWN)
                        for purpose in items(entry, 1, 0) if isinstance(purpose, int)
                    ],
                )
                if at(entry, 1, 5) is not None:
                    shared.append(data)
                if at(entry, 1, 3) is not None:
                    optional = {1: True, 2: False}.get(integer(at(entry, 1, 3, 3)) or 0)
                    collected.append(data.model_copy(update={"optional": optional}))
    return shared, collected
