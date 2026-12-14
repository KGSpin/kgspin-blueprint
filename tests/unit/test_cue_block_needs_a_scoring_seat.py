"""A `cues` block on a relationship that arms no scoring seat is refused by the linter and the compiler.

kgspin-core scores a cue block only on a relationship that sets `formation.type_signature: true` or
`formation.object_seat: typed_offerings_in_span`, and refuses to load a compiled bundle with any other cue block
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
from scripts.v63 import compile_v63, conformance, cue_reach  # noqa: E402

EXAMPLE = ROOT / "examples" / "twowiki-sr.v6.3.48.yaml"
SHIPPED = ("twowiki.v6.3.48.yaml", "twowiki-sr.v6.3.48.yaml", "financial.v6.3.48.yaml")

#: The walkthrough edit, verbatim: one `married` cue, weight 1.0, threshold 1.0, under `relationships.spouse_of`.
MARRIED = "\n  spouse_of:\n    cues:\n      threshold: 1.0\n      tokens:\n      - token: married\n        weight: 1.0\n"


def _married(tmp_path: Path, formation: str = "") -> Path:
    text = EXAMPLE.read_text(encoding="utf-8")
    assert text.count("\n  spouse_of:\n") == 1
    out = tmp_path / "married.yaml"
    out.write_text(text.replace("\n  spouse_of:\n", MARRIED + formation, 1), encoding="utf-8")
    return out


def test_MUST_FAIL_the_married_edit_is_a_linter_error(tmp_path, capsys):
    assert conformance.main([str(_married(tmp_path))]) == 1
    out = capsys.readouterr().out
    assert "reason_code=cue_block_unread_by_any_flow: relationships.spouse_of.cues (tokens ['married'])" in out
    assert "1 error(s), 1 finding(s)" in out


def test_MUST_FAIL_the_married_edit_is_refused_by_the_compiler_and_nothing_is_written(tmp_path, capsys):
    target = tmp_path / "out" / "bundle.json"
    rc = compile_v63.main(["--instance", str(_married(tmp_path)), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0
    assert "REFUSING to compile" in out and "cue_block_unread_by_any_flow" in out
    assert not target.exists()


@pytest.mark.parametrize("formation", ["type_signature: true", "object_seat: typed_offerings_in_span",
                                       "type_signature:\n        enabled: true"])
def test_the_same_edit_with_a_scoring_seat_armed_is_not_flagged(tmp_path, formation):
    block = "    formation:\n      " + formation + "\n"
    doc = yaml.safe_load(_married(tmp_path, block).read_text(encoding="utf-8"))
    assert doc["relationships"]["spouse_of"]["formation"]
    assert cue_reach.unscored_cue_blocks(doc) == []
    assert cue_reach.messages(doc) == []


@pytest.mark.parametrize("formation", ["type_signature: false", "object_seat: first_typed_after_trigger",
                                       "enumeration: enabled"])
def test_MUST_FAIL_a_switch_that_arms_no_scoring_seat_does_not_count(tmp_path, formation):
    block = "    formation:\n      " + formation + "\n"
    doc = yaml.safe_load(_married(tmp_path, block).read_text(encoding="utf-8"))
    assert cue_reach.unscored_cue_blocks(doc) == [("spouse_of", ["married"])]


def test_below_6_3_27_the_check_says_nothing(tmp_path):
    """The check applies from 6.3.27; on an older document it reports nothing. The compiler and the linter refuse a
    document below 6.3.48 before this check runs; the version branch stays for other callers of `cue_reach`."""
    doc = yaml.safe_load(_married(tmp_path).read_text(encoding="utf-8"))
    doc["identity"]["bundle_schema_version"] = "6.3.26"
    assert cue_reach.unscored_cue_blocks(doc) == [("spouse_of", ["married"])]
    assert cue_reach.messages(doc) == []


@pytest.mark.parametrize("name", SHIPPED)
def test_the_three_shipped_bundles_have_no_unscored_cue_block(name):
    doc = yaml.safe_load((ROOT / "examples" / name).read_text(encoding="utf-8"))
    assert cue_reach.messages(doc) == []


@pytest.mark.parametrize("name", SHIPPED)
def test_the_three_shipped_bundles_still_lint_clean(name, capsys):
    assert conformance.main([str(ROOT / "examples" / name)]) == 0
    assert "0 error(s)" in capsys.readouterr().out
