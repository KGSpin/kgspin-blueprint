"""The PR job's test set: `CI_TESTS` marks its tests `ci`; everything else is the conformance suite."""

from __future__ import annotations

from pathlib import Path

import pytest

# One list, one place: an entry is a module, or `module::test` for one test of a module that is otherwise conformance.
# A listed module or test the collection does not find is REFUSED, so the list cannot rot into a silent shrink.
CI_TESTS = (
    "test_anchor_birth.py",
    "test_validator_reader_alignment.py",
    "test_references_pipelines_parse.py",
)


HOST_STATE_TESTS = (
)
SIBLING_READERS = (
)
assert not {e.partition("::")[0] for e in CI_TESTS} & set(HOST_STATE_TESTS), \
    "tests/conftest.py: a host-state / sibling-checkout test is listed in CI_TESTS"


def pytest_configure(config):
    config.addinivalue_line("markers", "ci: the PR job's set (tests/conftest.py CI_TESTS); everything else is the "
                                       "conformance suite")


@pytest.hookimpl(tryfirst=True)   # before pytest's own -m deselection reads the marks
def pytest_collection_modifyitems(config, items):
    seen = set()
    for item in items:
        module = Path(str(item.fspath)).name
        name = item.originalname or item.name
        for entry in CI_TESTS:
            mod, _, test = entry.partition("::")
            if module == mod and (not test or name == test):
                seen.add(entry)
                if f"{module}::{name}" not in SIBLING_READERS:
                    item.add_marker(pytest.mark.ci)
    # a full collection must find every entry (a run narrowed to some paths or a -k expression need not)
    if not config.args or config.args == [str(config.rootpath / "tests")] or config.args == ["tests"]:
        missing = [e for e in CI_TESTS if e not in seen]
        if missing and not config.getoption("keyword"):
            raise pytest.UsageError(f"tests/conftest.py CI_TESTS names what the collection does not find: {missing}")
