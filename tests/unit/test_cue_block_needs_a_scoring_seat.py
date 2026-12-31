"""A `cues` block on a relationship that arms no scoring seat is refused by the linter and the compiler.

kgspin-core scores a cue block only on a relationship that sets `formation.type_signature: true`,
`formation.list_unit_claim: true` or `formation.object_seat: typed_offerings_in_span`, and refuses to load a compiled bundle with any other cue block
(`cue_block_unread_by_any_flow`). The case here is the exact edit a reader made from the README walkthrough: a
`married` cue under `spouse_of` in the self-reference example.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, cue_reach  # noqa: E402

EXAMPLE = ROOT / "examples" / "twowiki.yaml"
SHIPPED = ("twowiki.yaml", "financial.yaml")

#: The walkthrough edit, verbatim: one `married` cue, weight 1.0, threshold 1.0, under `relationships.spouse_of`.
MARRIED = "\n  spouse_of:\n    cues:\n      threshold: 1.0\n      tokens:\n      - token: married\n        weight: 1.0\n"


def _married(tmp_path: Path) -> Path:
    text = EXAMPLE.read_text(encoding="utf-8")
    assert text.count("\n  spouse_of:\n") == 1
    out = tmp_path / "married.yaml"
    out.write_text(text.replace("\n  spouse_of:\n", MARRIED, 1), encoding="utf-8")
    return out


def _married_with(tmp_path: Path, formation: str) -> dict:
    """The edited bundle, with one key of the relationship's `formation` set."""
    doc = yaml.safe_load(_married(tmp_path).read_text(encoding="utf-8"))
    doc["relationships"]["spouse_of"]["formation"].update(yaml.safe_load(formation))
    return doc


def test_MUST_FAIL_the_married_edit_is_a_linter_error(tmp_path, capsys):
    assert conformance.main([str(_married(tmp_path))]) == 1
    out = capsys.readouterr().out
    assert "reason_code=cue_block_unread_by_any_flow: relationships.spouse_of.cues (tokens ['married'])" in out
    assert "1 error(s), 1 finding(s)" in out


def test_MUST_FAIL_the_married_edit_is_refused_by_the_compiler_and_nothing_is_written(tmp_path, capsys):
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_married(tmp_path)), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0
    assert "REFUSING to compile" in out and "cue_block_unread_by_any_flow" in out
    assert not target.exists()


@pytest.mark.parametrize("formation", ["type_signature: true", "list_unit_claim: true", "object_seat: typed_offerings_in_span",
                                       "type_signature:\n  enabled: true"])
def test_the_same_edit_with_a_scoring_seat_armed_is_not_flagged(tmp_path, formation):
    doc = _married_with(tmp_path, formation)
    assert cue_reach.unscored_cue_blocks(doc) == []
    assert cue_reach.messages(doc) == []


@pytest.mark.parametrize("formation", ["type_signature: false", "list_unit_claim: false", "object_seat: first_typed_after_trigger",
                                       "enumeration: enabled"])
def test_MUST_FAIL_a_switch_that_arms_no_scoring_seat_does_not_count(tmp_path, formation):
    doc = _married_with(tmp_path, formation)
    assert cue_reach.unscored_cue_blocks(doc) == [("spouse_of", ["married"])]



@pytest.mark.parametrize("name", SHIPPED)
def test_the_three_shipped_bundles_have_no_unscored_cue_block(name):
    doc = yaml.safe_load((ROOT / "examples" / name).read_text(encoding="utf-8"))
    assert cue_reach.messages(doc) == []


@pytest.mark.parametrize("name", SHIPPED)
def test_the_three_shipped_bundles_still_lint_clean(name, capsys):
    assert conformance.main([str(ROOT / "examples" / name)]) == 0
    assert "0 error(s)" in capsys.readouterr().out
