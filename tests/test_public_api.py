"""Rules that every method and every exported name follows."""

import ast
import inspect
import re
from pathlib import Path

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
# These send no request.
WITHOUT_REQUESTS = {"close"}


def test_every_method_has_an_asynchronous_twin():
    assert {f"a{name}" for name in SYNC} == set(METHODS) - set(SYNC)


@pytest.mark.parametrize("name", SYNC)
def test_the_twins_have_the_same_signature(name):
    assert inspect.signature(METHODS[name]) == inspect.signature(METHODS[f"a{name}"])


def keyword_only(function):
    parameters = inspect.signature(function).parameters.values()
    return {item.name for item in parameters if item.kind == inspect.Parameter.KEYWORD_ONLY}


@pytest.mark.parametrize("name", METHODS)
def test_the_language_and_the_country_cannot_be_mixed_up(name):
    names = set(inspect.signature(METHODS[name]).parameters)
    assert names & {"lang", "country"} <= keyword_only(METHODS[name])


def test_the_options_of_the_client_are_named():
    names = set(inspect.signature(GooglePlayClient.__init__).parameters)
    assert keyword_only(GooglePlayClient.__init__) == names - {"self"}


@pytest.mark.parametrize("name", [name for name in SYNC if name != "suggest"])
def test_every_method_is_documented(name):
    assert METHODS[name].__doc__


def test_the_failures_of_every_method_are_tested():
    assert set(RPC_METHODS) | OWN_FAILURE_TESTS | WITHOUT_REQUESTS == set(SYNC)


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


ROOT = Path(__file__).parent.parent
EXAMPLES = {
    f"README {number}": code
    for number, code in enumerate(
        re.findall(r"```python\n(.*?)```", (ROOT / "README.md").read_text("utf-8"), re.DOTALL), 1
    )
} | {
    str(path.relative_to(ROOT)): path.read_text("utf-8")
    for path in sorted((ROOT / "demo").glob("*/demo_*.py"))
}


@pytest.mark.parametrize("example", EXAMPLES)
def test_the_examples_use_only_what_exists(example):
    for node in ast.walk(ast.parse(EXAMPLES[example])):
        if isinstance(node, ast.ImportFrom) and node.module == "google_play_scraper":
            assert {alias.name for alias in node.names} <= set(google_play_scraper.__all__)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "client"
        ):
            keywords = {keyword.arg: None for keyword in node.keywords}
            inspect.signature(METHODS[node.func.attr]).bind(None, *node.args, **keywords)


def test_the_examples_show_every_method():
    code = "\n".join(EXAMPLES.values())
    assert [name for name in METHODS if f"client.{name}(" not in code] == []
