"""Blueprint production code imports no OTHER LANE's package.

sprint-schema-v632-feature-parity-20260907, item 7 (vp-eng M3, SHOULD).

WHAT THE RULE IS FOR. Three lanes run in parallel on one spec: one lane emits the
domain instance, blueprint LANDS and compiles it, kgspin-core READS the compiled
artifact. That split only buys anything if the lanes are coupled by ARTIFACTS — a
digest, a landed file, a manifest — and not by imports. An import makes
blueprint's compile depend on whichever revision of a sibling happens to be
installed, which is how a compiled artifact starts meaning different things on two
machines with the same inputs; and it makes a sibling's refactor break this
build for no reason a reader of either repo can see.

So: cross-lane data enters through DECLARED paths, enumerated below, and nothing
else.

THE FORBIDDEN SET IS DERIVED, NOT LISTED. Any top-level `kgspin_*` package other
than this repo's own DECLARED DEPENDENCIES is another lane's. Derived rather than
enumerated for two reasons: a list of names goes stale the day the fleet gains a
repo — `kgspin_admin`, `kgspin_api`, `kgspin_mcp` are all lanes a hardcoded pair
would have missed — and an architecture test should express the RULE, not a
snapshot of who exists.

TWO DECLARED EXCEPTIONS, both pre-existing, both named with the reason and the
ticket. The test is a RATCHET on them: a third exception fails, and deleting one
is a shrink. An exception list that nobody has to justify is not an exception
list, it is a disabled test.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

#: This repo's own packages and its DECLARED dependencies — the `kgspin_*` roots
#: production code may import. `kgspin_errors` is in `pyproject.toml`'s
#: `dependencies`; `kgspin_interface` publishes the Bundle model, the schema
#: archive helpers and `SCHEMA_V2`, which this repo's compile pre-gate reads.
OWN_OR_DECLARED = frozenset({
    "kgspin_blueprint", "kgspin_errors", "kgspin_interface",
})


def _is_other_lane(module: str) -> bool:
    root = module.split(".")[0]
    return root.startswith("kgspin_") and root not in OWN_OR_DECLARED

#: Production trees. `tests/` is deliberately NOT here: a test may import core to
#: check a contract against the real thing, and forbidding that would push the
#: check into prose. `scripts/agentic/` is template-owned mechanism, not project
#: code, and is not this repo's to police.

#: file -> why it may import a forbidden root. THE RATCHET.
DECLARED_EXCEPTIONS: dict[str, str] = {}



def _forbidden_imports(path: Path) -> list[str]:
    """Every import of a forbidden root in this file, at any nesting depth.

    Walks the AST rather than grepping: a deferred import inside a function is
    still a dependency. The retired `scripts/compile_bundle.py` had two of
    exactly that shape — a function-local `from kgspin_core.compile...` for the
    quarantine roster and another for core's version — and a grep for a leading
    `import` at column zero would have found neither. The wrapper is gone; the
    walk stays, because the next such import will be written the same way.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except SyntaxError as exc:                       # pragma: no cover
        pytest.fail(f"{path} does not parse: {exc}")
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if _is_other_lane(a.name)]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            if _is_other_lane(node.module):
                found.append(node.module)
    return sorted(set(found))


def test_the_forbidden_set_actually_forbids_and_actually_permits() -> None:
    """Discrimination on the RULE itself, since it is derived rather than listed.

    A predicate that answered `False` to everything would make every test below
    pass while checking nothing."""
    assert _is_other_lane("kgspin_core.flow.native_bundle")
    assert _is_other_lane("kgspin_admin")
    assert not _is_other_lane("kgspin_errors")
    assert not _is_other_lane("kgspin_interface.schema")
    assert not _is_other_lane("yaml")
    assert not _is_other_lane("kgspinney")   # prefix, not package root


def test_the_exception_list_only_ratchets_down() -> None:
    """A declared exception for a file that no longer imports anything is a
    deletion candidate. The prompt is the shrink; without it the list keeps
    entries for couplings removed months ago and quietly excuses a new one."""
    stale = [
        name for name in DECLARED_EXCEPTIONS
        if not _forbidden_imports(REPO / name)
    ]
    assert not stale, (
        f"DECLARED_EXCEPTIONS entr{'y' if len(stale) == 1 else 'ies'} no longer "
        f"needed: {stale}. Delete the line — the ratchet shrinks."
    )


def test_every_declared_exception_names_a_file_that_exists() -> None:
    missing = [name for name in DECLARED_EXCEPTIONS if not (REPO / name).is_file()]
    assert not missing, f"exception for a file that is gone: {missing}"


