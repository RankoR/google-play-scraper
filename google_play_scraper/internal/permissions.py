"""The permissions in the record of an application."""

from typing import Any, List

from .extractor import at, items, nonempty
from ..models import PermissionGroup


def read_permissions(record: Any) -> List[PermissionGroup]:
    """Reads the permissions in the order of the website."""
    # Known groups, the group for all other permissions, permissions without a group.
    groups = [
        PermissionGroup(
            name=nonempty(at(group, 0)),
            key=nonempty(at(group, 3, 0)),
            permissions=_descriptions(items(group, 2)),
        )
        for group in items(record, 74, 2, 0) + items(record, 74, 2, 1)
    ]
    groups.append(PermissionGroup(permissions=_descriptions(items(record, 74, 2, 2))))
    return [group for group in groups if group.permissions]


def _descriptions(entries: List[Any]) -> List[str]:
    return [description for entry in entries if (description := nonempty(at(entry, 1)))]
