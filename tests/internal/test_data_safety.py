import pytest

from google_play_scraper import DataCategory, DataPurpose, DataType, DeclaredData
from google_play_scraper.internal.data_safety import CATEGORIES, PURPOSES, TYPES, read_data_safety
from tests.fixtures import data_safety_declaration, fold, put


def read(declaration):
    record = []
    put(record, [160], [declaration])
    return read_data_safety(record)


def test_reads_the_data_and_the_practices():
    safety = read(data_safety_declaration())
    assert safety.collected == [
        DeclaredData(
            category=DataCategory.LOCATION,
            data_type=DataType.APPROXIMATE_LOCATION,
            purposes=[DataPurpose.APP_FUNCTIONALITY, DataPurpose.ADVERTISING_OR_MARKETING],
            optional=True,
        ),
        DeclaredData(
            category=DataCategory.APP_INFO_AND_PERFORMANCE,
            data_type=DataType.DIAGNOSTICS,
            purposes=[DataPurpose.FRAUD_PREVENTION_SECURITY_AND_COMPLIANCE],
            optional=False,
        ),
    ]
    assert safety.shared == [
        DeclaredData(
            category=DataCategory.LOCATION,
            data_type=DataType.APPROXIMATE_LOCATION,
            purposes=[DataPurpose.ANALYTICS],
        )
    ]
    assert (safety.encrypted_in_transit, safety.deletion_on_request) == (True, False)
    assert [str(link) for link in safety.deletion_urls] == ["https://example.test/delete-account"]
    assert safety.independent_security_review is False


@pytest.mark.parametrize("keep", range(4))
def test_folded_links_read_the_same(keep):
    account, data = ([None, None, f"https://example.test/{name}"] for name in ("account", "data"))
    links = [account, data, False, False]
    one, other = (
        read([True, None, [True, True, form]]) for form in (links, fold(links, keep))
    )
    assert one == other
    assert [link.path for link in other.deletion_urls] == ["/account", "/data"]


def test_an_empty_declaration_differs_from_no_declaration():
    safety = read([False, None, [], [True, False]])
    assert (safety.shared, safety.collected) == ([], [])
    assert safety.encrypted_in_transit is safety.deletion_on_request is None
    assert safety.independent_security_review is True
    assert read(None) is None
    assert read_data_safety([]) is None


def test_the_help_link_of_a_system_component_is_no_declaration():
    record = []
    put(record, [160], [None, [[None, None, "https://example.test/help"]]])
    assert read_data_safety(record) is None


@pytest.mark.parametrize(
    "declaration, encrypted, deletable",
    [
        # No data at all.
        ([False, None, [False, False]], None, None),
        # Data, but no list for the links to the deletion pages.
        ([True, None, [False, False]], False, None),
        ([True, None, [True, False, []]], True, False),
        ([False, None, [True, True]], True, True),
    ],
)
def test_a_question_that_was_not_asked_is_no_answer(declaration, encrypted, deletable):
    safety = read(declaration)
    assert (safety.encrypted_in_transit, safety.deletion_on_request) == (encrypted, deletable)


def test_unknown_codes_stay_visible_and_broken_entries_are_skipped():
    used = [[99], None, None, []]
    section = [None, [[[3, used], [2, used], ["broken"], None]]]
    collected = read([True, [section, "broken", None, [{"11": [[[1, used]]]}]]]).collected
    assert [data.data_type for data in collected] == ["unknown", "purchase_history", "unknown"]
    assert [data.category for data in collected] == ["financial_info", "financial_info", "unknown"]
    assert (collected[0].purposes, collected[0].optional) == (["unknown"], None)


def test_every_name_has_a_code():
    for codes, names in [
        (CATEGORIES, DataCategory), (TYPES, DataType), (PURPOSES, DataPurpose),
    ]:
        assert sorted(codes.values()) == sorted(set(names) - {names.UNKNOWN})
    assert {category for category, _ in TYPES} == set(CATEGORIES)
