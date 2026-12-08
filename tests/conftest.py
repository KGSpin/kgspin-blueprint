"""Suite-wide hermeticity guard for governed artifacts the suite must never write.

The guard digests every watched tree before and after EACH test. When one changes, the test that
changed it ERRORS at teardown, BY NAME. A suite-level check could only say "something wrote it".
The cost is a few small files hashed twice per test.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

#: Governed generated trees that tests compare AGAINST and must never regenerate in place.
WATCHED: tuple[Path, ...] = (REPO / "docs" / "architecture" / "flowast",)


def tree_digest(root: Path) -> dict[str, str]:
    """{relative path: sha256} for every file under `root` (empty if absent)."""
    if not root.is_dir():
        return {}
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


@pytest.fixture(autouse=True)
def _governed_trees_are_not_written():
    before = {root: tree_digest(root) for root in WATCHED}
    yield
    moved = {root: changed(before[root], tree_digest(root)) for root in WATCHED}
    moved = {root: paths for root, paths in moved.items() if paths}
    if moved:
        lines = [f"{root.relative_to(REPO)}/{p}" for root, paths in moved.items() for p in paths]
        pytest.fail("this test WROTE a governed generated tree — compare against "
                    "the committed pin, or regenerate into tmp_path:\n  " + "\n  ".join(lines),
                    pytrace=False)


# One list, one place: an entry is a module, or `module::test` for one test of a module that is otherwise conformance.
# A listed module or test the collection does not find is REFUSED, so the list cannot rot into a silent shrink.
CI_TESTS = (
    "test_schema_v6337_anchor_birth.py",
    "test_validator_reader_alignment.py",
    "test_schema_v6343_r1_confirmed.py",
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
