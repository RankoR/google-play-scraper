import pytest

from google_play_scraper import PcVersion, SystemRequirement, WearOsSupport
from google_play_scraper.internal.compatibility import (
    read_countries, read_pc_version, read_wear_os,
)
from tests.fixtures import app_record, put


def test_countries_are_codes():
    assert read_countries([["DE", "Germany"], ["us"]]) == ["de", "us"]
    assert read_countries([["DEU", "Germany"], None, ["ÄÖ"], ["1A"], [5], ["FR"]]) == ["fr"]
    assert read_countries(None) == []


@pytest.mark.parametrize(
    "support, expected",
    [
        ([None, False], WearOsSupport.APP),
        ([True, False], WearOsSupport.APP),
        ([], WearOsSupport.APP),
        ([None, True, [True]], WearOsSupport.WATCH_FACE),
        (None, None),
        (True, None),
    ],
)
def test_watch_faces_differ_from_applications_for_watches(support, expected):
    assert read_wear_os(support) is expected


def test_a_windows_build_has_requirements():
    assert read_pc_version(app_record()) == PcVersion(
        native=True,
        requirements=[
            SystemRequirement(name="Memory", value="8 GB"),
            SystemRequirement(value="Example processor"),
        ],
    )


def test_an_android_version_can_run_on_computers():
    record = []
    put(record, [154], [[None, []]])
    put(record, [186, 0], [["Memory:", " "], "broken"])
    assert read_pc_version(record) == PcVersion(native=False, requirements=[])


@pytest.mark.parametrize("field", [None, [], [None, [[], None, 11]]])
def test_an_application_without_a_version_for_computers(field):
    record = []
    put(record, [154], field)
    assert read_pc_version(record) is None
