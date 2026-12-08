"""The checker reads a bundle the way the compiler does: from schema 6.3.47 an entry reference is
`<file>@<X.Y.Z>#<list>`, resolved against `references/common/`, and the self-reference word check is the list
layer's. Every shipped example instance checks clean; a reference to a list or a file that does not exist is still
an error."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.v63 import uri  # noqa: E402
from scripts.v63.conformance import ERROR, Conformance  # noqa: E402

SCHEMA = ROOT / "references" / "schemas" / "v6.3.48.yaml"
EXAMPLES = ("twowiki", "twowiki-sr", "finance-10k")


def _errors(path: Path) -> list[str]:
    return [f.message for f in Conformance(SCHEMA).check_instance(path) if f.level == ERROR]


@pytest.mark.parametrize("name", EXAMPLES)
def test_every_shipped_example_checks_with_no_error(name):
    assert _errors(ROOT / "examples" / f"{name}.v6.3.48.yaml") == []


def test_an_include_reference_to_a_list_that_exists_resolves():
    assert uri.resolve_include_ref("linguistic/en@7.0.0#negation_markers") == (True, None)
    assert uri.resolve_include_ref("linguistic/global@1.0.0#honorifics.suffixes") == (True, None)


def test_a_string_of_another_shape_is_left_to_the_uri_grammar():
    assert uri.resolve_include_ref("linguistic/vocabulary/office_titles") == (False, None)


def test_MUST_FAIL_a_reference_to_a_missing_list_or_file_is_an_error(tmp_path):
    seen, problem = uri.resolve_include_ref("linguistic/en@7.0.0#no_such_list")
    assert seen and "has no list 'no_such_list'" in problem.reason
    seen, problem = uri.resolve_include_ref("linguistic/en@9.9.9#negation_markers")
    assert seen and "no included file linguistic/en@9.9.9" in problem.reason
    text = (ROOT / "examples" / "finance-10k.v6.3.48.yaml").read_text(encoding="utf-8")
    assert "linguistic/en@7.0.0#negation_markers" in text
    bad = tmp_path / "bad.yaml"
    bad.write_text(text.replace("linguistic/en@7.0.0#negation_markers", "linguistic/en@7.0.0#no_such_list", 1),
                   encoding="utf-8")
    assert any("has no list 'no_such_list'" in m for m in _errors(bad))
