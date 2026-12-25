"""Rules that every method and every exported name follows."""

import inspect

import pytest

import google_play_scraper
from google_play_scraper import GooglePlayClient, constants, exceptions, models
from tests.client.test_client_errors import RPC_METHODS

METHODS = {
    name: method
    for name, method in inspect.getmembers(GooglePlayClient, inspect.isfunction)
    if not name.startswith("_")
}
SYNC = [name for name, method in METHODS.items() if not inspect.iscoroutinefunction(method)]

# These have a fallback, several requests or another protocol, and their own tests of failures.
OWN_FAILURE_TESTS = {
    "app", "apps", "device_details", "review_history", "search", "sitemap", "sitemap_index",
}


def test_every_method_has_an_asynchronous_twin():
    assert {f"a{name}" for name in SYNC} == set(METHODS) - set(SYNC)


@pytest.mark.parametrize("name", SYNC)
def test_the_twins_have_the_same_signature(name):
    assert inspect.signature(METHODS[name]) == inspect.signature(METHODS[f"a{name}"])


@pytest.mark.parametrize("name", [name for name in SYNC if name != "suggest"])
def test_every_method_is_documented(name):
    assert METHODS[name].__doc__


def test_the_failures_of_every_method_are_tested():
    assert set(RPC_METHODS) | OWN_FAILURE_TESTS == set(SYNC)


@pytest.mark.parametrize("module", [constants, exceptions, models])
def test_every_public_class_is_exported(module):
    classes = {
        name for name, value in inspect.getmembers(module, inspect.isclass)
        if value.__module__ == module.__name__ and not name.startswith("_")
    }
    assert classes <= set(google_play_scraper.__all__)


def test_every_exported_name_exists():
    names = google_play_scraper.__all__
    assert len(set(names)) == len(names)
    assert all(hasattr(google_play_scraper, name) for name in names)
