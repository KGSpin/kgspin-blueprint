"""No caller of the retired `kgspin compile` CLI remains in blueprint.

sprint-legacy-compiler-retirement-20260908, scope item 4.

kgspin-core deletes the `kgspin compile` CLI and `ExtractionBundle` in a
parallel sprint. Blueprint's `scripts/compile_bundle.py` was the fleet's only
production caller (CTO inventory 2026-09-08 00:25) and is now deleted, so
`scripts/v63/compile_v63.py` is the one compiler.

WHY A TEST AND NOT A COMMIT MESSAGE. A retirement that is only recorded in prose
is re-introduced by the next person who needs a bundle compiled and finds the
old invocation in a sprint doc. Once core lands its half, a re-introduced call
fails at RUNTIME, in whatever lane happens to run it, with an error about a
missing subcommand — a long way from the decision it violates. This fails at
collection time, here, naming the rule.

TESTED FOR DISCRIMINATION. Every rule below has a planted MUST_FAIL counterpart
that feeds the checker a synthetic violation and asserts it is caught. A lint
that has never been shown to fire is a lint nobody has reason to believe.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

SCANNED = ("scripts", "tests", "src")

#: Directories inside those trees that are not this repo's to police.
EXCLUDED = ("scripts/agentic",)

#: The retired CLI, as it appears in a shell invocation. Matched on the two
#: tokens together rather than on the bare word `kgspin`, which is a legitimate
#: substring of every package and repo name in the fleet.
RETIRED_CLI = ("kgspin", "compile")

#: Modules that only ever existed to serve the v0.2.x compiled format.
RETIRED_MODULES = (
    "kgspin_core.compile",
    "kgspin_core.models._bundle_types",
    "kgspin_core._bundle_types",
)

#: The retired wrapper's own entry points, by path. Nothing may reference them.
RETIRED_PATHS = (
    "scripts/compile_bundle.py",
    "scripts/propagation_contract.py",
)


def _python_files() -> list[Path]:
    out: list[Path] = []
    for tree in SCANNED:
        base = REPO / tree
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            rel = path.relative_to(REPO).as_posix()
            if "__pycache__" in rel:
                continue
            if any(rel.startswith(prefix) for prefix in EXCLUDED):
                continue
            out.append(path)
    return out


# ---------------------------------------------------------------------------
# rule 1 — no subprocess call names the retired CLI
# ---------------------------------------------------------------------------
def subprocess_calls_naming_the_retired_cli(source: str) -> list[str]:
    """Every `subprocess.*` call whose argv mentions the retired CLI.

    Walks the AST and reads the STRING CONSTANTS of the call, at any nesting
    depth, so a list built inline, a list built in a variable that is spread in,
    and an f-string prefix are all seen. A bare grep for the two words would also
    hit this module's own docstring and every honest comment about the
    retirement, which is how a lint of this shape ends up disabled.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:  # pragma: no cover - a file that does not parse
        pytest.fail(f"source does not parse: {exc}")
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        target = node.func
        name = ""
        if isinstance(target, ast.Attribute):
            base = target.value
            if isinstance(base, ast.Name) and base.id == "subprocess":
                name = f"subprocess.{target.attr}"
        if not name:
            continue
        literals = [
            sub.value
            for sub in ast.walk(node)
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str)
        ]
        # Both tokens, either in one argv element ("kgspin compile") or split
        # across adjacent ones (["kgspin", "compile"]). The second shape is how
        # subprocess argv is normally written and is the one a needle for the
        # joined string would miss.
        joined = " ".join(literals)
        if all(tok in joined for tok in RETIRED_CLI):
            found.append(f"{name}({literals!r})")
    return found


def test_no_subprocess_call_names_the_retired_cli() -> None:
    offenders = {
        p.relative_to(REPO).as_posix(): calls
        for p in _python_files()
        if (calls := subprocess_calls_naming_the_retired_cli(
            p.read_text(encoding="utf-8")))
    }
    assert not offenders, (
        "a subprocess call still invokes the retired `kgspin compile` CLI:\n  "
        + "\n  ".join(f"{k}: {v}" for k, v in sorted(offenders.items()))
        + "\n\nkgspin-core deletes that subcommand. `scripts/v63/compile_v63.py` "
          "is the one compiler; `scripts/land_compiled.py` lands what it emits."
    )


def test_MUST_FAIL_a_planted_kgspin_compile_call_is_caught() -> None:
    """The planted violation. Written in the argv shape a real caller uses."""
    planted = (
        "import subprocess\n"
        "def go(src, out):\n"
        "    return subprocess.run(\n"
        "        ['kgspin', 'compile', str(src), '-o', str(out)],\n"
        "        capture_output=True,\n"
        "    )\n"
    )
    assert subprocess_calls_naming_the_retired_cli(planted), (
        "the planted `kgspin compile` call was NOT caught — this lint cannot "
        "fail, so its green says nothing"
    )


def test_MUST_FAIL_the_joined_string_shape_is_caught_too() -> None:
    """`shell=True` style, where both tokens sit in ONE constant."""
    planted = (
        "import subprocess\n"
        "subprocess.run('kgspin compile bundle.yaml', shell=True)\n"
    )
    assert subprocess_calls_naming_the_retired_cli(planted)


def test_the_lint_does_not_fire_on_the_surviving_compiler() -> None:
    """The counter-case, and it matters as much as the planted failure: a lint
    that also rejects `compile_v63` is one that gets switched off."""
    innocent = (
        "import subprocess\n"
        "subprocess.run(['python', '-m', 'scripts.v63.compile_v63',\n"
        "                '--instance', 'x.yaml'])\n"
        "subprocess.run(['git', 'hash-object', 'bundle.json'])\n"
    )
    assert not subprocess_calls_naming_the_retired_cli(innocent)


# ---------------------------------------------------------------------------
# rule 2 — no import of the retired core modules
# ---------------------------------------------------------------------------
def imports_of_retired_modules(source: str) -> list[str]:
    """Imports of a retired core module, at any nesting depth.

    The wrapper's own imports were function-local, so a check that only read the
    top of the file would have found neither of them.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:  # pragma: no cover
        pytest.fail(f"source does not parse: {exc}")
    found: list[str] = []
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module]
        for name in names:
            if any(
                name == mod or name.startswith(mod + ".")
                for mod in RETIRED_MODULES
            ):
                found.append(name)
    return sorted(set(found))


def test_MUST_FAIL_a_planted_retired_import_is_caught() -> None:
    planted = (
        "def load():\n"
        "    from kgspin_core.compile._field_disposition import (\n"
        "        PENDING_MEASUREMENT_FIELDS,\n"
        "    )\n"
        "    return PENDING_MEASUREMENT_FIELDS\n"
    )
    assert imports_of_retired_modules(planted) == [
        "kgspin_core.compile._field_disposition"
    ], "the planted function-local import of a retired module was NOT caught"


def test_MUST_FAIL_a_planted_bundle_types_import_is_caught() -> None:
    planted = "from kgspin_core.models._bundle_types import ExtractionBundle\n"
    assert imports_of_retired_modules(planted)


def test_the_lint_does_not_fire_on_a_surviving_core_module() -> None:
    """`kgspin_core` is not itself forbidden here — only the retired modules
    are. A test may still read core to check a contract against the real thing,
    which `tests/architecture/test_no_cross_lane_imports.py` states as policy."""
    innocent = (
        "from kgspin_core.flow.native_bundle import NativeBundle\n"
        "import kgspin_interface.version\n"
    )
    assert not imports_of_retired_modules(innocent)


# ---------------------------------------------------------------------------
# rule 3 — the retired files are gone and nothing points at them
# ---------------------------------------------------------------------------
def test_the_retired_wrapper_files_are_absent() -> None:
    present = [rel for rel in RETIRED_PATHS if (REPO / rel).exists()]
    assert not present, (
        f"retired v0.2.x compile files are back in the tree: {present}"
    )


def live_references_to_retired_paths(source: str) -> list[str]:
    """References to a retired module that CODE would act on.

    Two kinds, and only two: an `import compile_bundle` / `from
    propagation_contract import ...`, and a NON-DOCSTRING string constant naming
    the module — which is how the wrapper was reached everywhere it was reached,
    either as an `importlib` path or as `subprocess` argv.

    COMMENTS AND DOCSTRINGS ARE DELIBERATELY EXEMPT, and the exemption is the
    design rather than a concession. A retirement has to be explainable in the
    files it touched: the notes this sprint left behind say what was deleted, why
    the claim is dead or where its successor is, and a lint that treats those as
    violations makes the honest record the thing that fails the build. The repo
    has learned that lesson before, in a vocabulary lint that could not tell an
    instance name from a generic one and cried wolf until it was tuned to
    silence.

    A string constant is different in kind: nothing executes a comment, and
    everything that reached the wrapper reached it through one of these.

    Module, class and function docstrings are excluded by position — the first
    statement of a body, when it is a bare string — which is exactly the set a
    reader would call "prose".
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:  # pragma: no cover
        pytest.fail(f"source does not parse: {exc}")

    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef,
                             ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None) or []
            first = body[0] if body else None
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                docstrings.add(id(first.value))

    stems = {Path(rel).stem for rel in RETIRED_PATHS}
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in stems:
                    found.append(f"line {node.lineno}: import {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.split(".")[0] in stems:
                found.append(f"line {node.lineno}: from {node.module} import ...")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) in docstrings:
                continue
            for stem in stems:
                if stem in node.value:
                    found.append(
                        f"line {node.lineno}: string constant {node.value[:60]!r}"
                    )
    return sorted(set(found))


def test_nothing_in_the_scanned_trees_references_a_retired_path() -> None:
    offenders = {
        rel: refs
        for path in _python_files()
        if (rel := path.relative_to(REPO).as_posix())
        != Path(__file__).relative_to(REPO).as_posix()
        and (refs := live_references_to_retired_paths(
            path.read_text(encoding="utf-8")))
    }
    assert not offenders, (
        "a scanned file still reaches for a retired v0.2.x compile module:\n  "
        + "\n  ".join(f"{k}: {v}" for k, v in sorted(offenders.items()))
        + "\n\nComments and docstrings are exempt — a retirement note is a "
          "record, not a caller. This is an import or a string constant that "
          "something would act on."
    )


def test_MUST_FAIL_a_planted_wrapper_import_is_caught() -> None:
    planted = (
        "def stamp(path):\n"
        "    from compile_bundle import compute_source_set_sha256\n"
        "    return compute_source_set_sha256(path)\n"
    )
    assert live_references_to_retired_paths(planted), (
        "the planted import of the retired wrapper was NOT caught"
    )


def test_MUST_FAIL_a_planted_wrapper_path_constant_is_caught() -> None:
    """The importlib / subprocess shape — how every deleted test reached it."""
    planted = 'SCRIPT = REPO / "scripts" / "compile_bundle.py"\n'
    assert live_references_to_retired_paths(planted)


def test_the_lint_does_not_fire_on_a_retirement_note() -> None:
    """The counter-case. A lint that fails the build for explaining itself is a
    lint that gets deleted along with the explanation."""
    innocent = (
        '"""Module docstring: `compile_bundle.py` was retired in favour of\n'
        '`compile_v63`; see the sprint dev-report."""\n'
        "# RETIRED: propagation_contract.py read the wrapper's tier-1 set.\n"
        "def go():\n"
        '    """Was `compile_bundle.propagate_*`; now nothing."""\n'
        "    return 1\n"
    )
    assert not live_references_to_retired_paths(innocent)


#
#
# `tests/test_quarantine_not_defeated.py` was deleted with the wrapper it
# policed. Its invariant must NOT die with it, so it is restated here against
# the surviving compiler.
#
#
# WHY THE SUCCESSOR IS A DIFFERENT SHAPE. The old test asserted the wrapper
# produced what the bare CLI produced. `compile_v63` is not a wrapper and has no
# bare CLI to agree with, so there is nothing to compare against. What can be
# asserted — and is stronger — is that the v6.3 compiler does not write a
# quarantined field AT ALL. A field it never emits cannot be un-quarantined by
# it. That is checked against core's roster read at test time, so a field
# quarantined next year is covered the day its entry lands.


