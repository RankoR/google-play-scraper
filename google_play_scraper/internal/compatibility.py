"""Where and on what an application runs, from its record."""

from typing import Any, List, Optional

from .extractor import at, boolean, items, nonempty
from ..constants import WearOsSupport
from ..models import PcVersion, SystemRequirement


def read_countries(countries: Any) -> List[str]:
    codes = [at(country, 0) for country in items(countries)]
    return [
        code.lower() for code in codes
        if isinstance(code, str) and len(code) == 2 and code.isascii() and code.isalpha()
    ]


def read_wear_os(support: Any) -> Optional[WearOsSupport]:
    if not isinstance(support, list):
        return None
    return WearOsSupport.WATCH_FACE if boolean(at(support, 1)) else WearOsSupport.APP


def read_pc_version(record: Any) -> Optional[PcVersion]:
    # The field is there for every application. Its first place is set when Google
    # offers a version.
    version = at(record, 154, 0)
    if not isinstance(version, list):
        return None
    requirements = []
    for entry in items(record, 186, 0):
        name, value = nonempty(at(entry, 0)), nonempty(at(entry, 1))
        if value:
            requirements.append(
                SystemRequirement(name=name and _without_colon(name), value=value.strip())
            )
    return PcVersion(native=at(version, 2) is not None, requirements=requirements)


def _without_colon(name: str) -> Optional[str]:
    # Chinese has a wide colon, and French a space in front of it.
    return name.strip().rstrip(":\uff1a").rstrip() or None
