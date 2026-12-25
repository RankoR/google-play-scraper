import pytest

from google_play_scraper import PermissionGroup
from google_play_scraper.internal.permissions import read_permissions
from tests.fixtures import permission_groups, put


def read(groups):
    record = []
    put(record, [74, 2], groups)
    return read_permissions(record)


def test_reads_named_groups_and_permissions_without_a_group():
    assert read(permission_groups()) == [
        PermissionGroup(
            name="Location",
            key="location_on",
            permissions=["approximate location", "precise location"],
        ),
        PermissionGroup(name="Other", key="quiz", permissions=["full network access"]),
        PermissionGroup(permissions=["receive data from Internet"]),
    ]


def test_leaves_out_unreadable_parts():
    other = ["Other", None, [[None, "run at startup"], "broken", [None], [None, ""]]]
    assert read([None, [other]]) == [PermissionGroup(name="Other", permissions=["run at startup"])]


@pytest.mark.parametrize("groups", [None, [], [[["Empty", None, []]], "broken"]])
def test_an_application_without_permissions(groups):
    assert read(groups) == []
