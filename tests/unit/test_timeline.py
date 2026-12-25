"""Schema 6.3.51's `relationships.<REL>.timeline` (EXPERIMENTAL): the refusals and the warning, the same at both gates,
and the block carried into the compiled bundle unchanged, or absent."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, timeline

EXAMPLE = ROOT / "examples" / "financial.yaml"
SCHEMA = ROOT / "references" / "schemas" / "v6.3.52.yaml"
BUNDLES = {
    "financial": "examples/financial",
    "twowiki": "examples/twowiki",
    "twowiki-sr": "examples/twowiki-sr",
    "lorem": "references/beds/lorem/bundle/lorem",
}


def _rel(marks=None, family="position", *, subject=("PERSON",), object_=("COMPANY",), direction="directed",
         parent=None):
    spec = {"subject_types": list(subject), "object_types": list(object_), "direction": direction}
    if marks is not None:
        spec["timeline"] = {"family": family, "marks": marks}
    if parent is not None:
        spec["hierarchy"] = {"parent_seat": parent}
    return spec


def _codes(messages: list[str]) -> list[str]:
    return [m.split(" ", 1)[0] for m in messages]


def _problems(**rels) -> list[str]:
    return _codes(timeline.problems({"relationships": rels}))


def test_a_family_of_a_state_a_start_and_an_end_is_accepted():
    rels = {"holds_position_at": _rel("state"), "appointed_to": _rel("start"), "resigned_from": _rel("end"),
            "advises": _rel()}
    assert _problems(**rels) == []
    assert timeline.notes({"relationships": rels}) == []


@pytest.mark.parametrize("alone", ["state", "start"])
def test_a_relationship_alone_in_its_family_is_accepted(alone):
    assert _problems(holds_position_at=_rel(alone)) == []


@pytest.mark.parametrize("block, code", [
    ({"family": "position"}, timeline.BAD_SHAPE),
    ({"marks": "state"}, timeline.BAD_SHAPE),
    ({}, timeline.BAD_SHAPE),
    ("state", timeline.BAD_SHAPE),
    ({"family": "position", "marks": "state", "note": "x"}, timeline.BAD_SHAPE),
    ({"family": "position", "marks": "ongoing"}, timeline.BAD_MARKS),
    ({"family": "position", "marks": ["state"]}, timeline.BAD_MARKS),
    ({"family": "Position", "marks": "state"}, timeline.BAD_FAMILY),
    ({"family": "", "marks": "state"}, timeline.BAD_FAMILY),
    ({"family": 3, "marks": "state"}, timeline.BAD_FAMILY),
])
def test_MUST_FAIL_a_malformed_block(block, code):
    assert _problems(holds_position_at={**_rel(), "timeline": block}) == [code]


def test_MUST_FAIL_a_family_with_only_an_end():
    assert _problems(resigned_from=_rel("end")) == [timeline.ONLY_END]
    # a misspelt family leaves the end alone
    assert _problems(appointed_to=_rel("start"), resigned_from=_rel("end", "positon")) == [timeline.ONLY_END]


def test_MUST_FAIL_a_family_with_the_name_of_a_relationship_outside_it():
    assert _problems(appointed_to=_rel("start", "holds_position_at"), holds_position_at=_rel()) == [timeline.TAKEN_NAME]
    assert _problems(appointed_to=_rel("start", "holds_position_at"),
                     holds_position_at=_rel("state", "holds_position_at")) == []


def test_MUST_FAIL_directed_and_undirected_members_together():
    company = {"subject": ("COMPANY",), "object_": ("COMPANY",), "family": "market"}
    assert _problems(a=_rel("state", **company), b=_rel("start", direction="undirected", **company)) == [
        timeline.MIXED_DIRECTION]


def test_MUST_FAIL_members_whose_parents_sit_on_different_seats():
    company = {"subject": ("COMPANY",), "object_": ("COMPANY",), "family": "subsidiary"}
    assert _problems(is_subsidiary_of=_rel("state", parent="object", **company),
                     is_parent_of=_rel("state", parent="subject", **company)) == [timeline.OPPOSITE]


def test_MUST_FAIL_members_that_share_no_pair_of_types():
    # "a person holds a position at a company" and "a company appointed a person" run opposite ways
    found = _problems(holds_position_at=_rel("state"),
                      appointed=_rel("start", subject=("COMPANY",), object_=("PERSON",)))
    assert found == [timeline.NO_SHARED_PAIR, timeline.NO_SHARED_PAIR]


def test_a_hierarchy_joined_to_a_plain_relationship_is_a_warning():
    """`acquired` puts the buyer on the subject, `is_subsidiary_of` the parent on the object: the same types on both
    seats, so only the hierarchy shows that they may not run the same way."""
    company = {"subject": ("COMPANY",), "object_": ("COMPANY",), "family": "ownership"}
    doc = {"relationships": {"acquired": _rel("start", **company),
                             "is_subsidiary_of": _rel("state", parent="object", **company)}}
    assert timeline.problems(doc) == []
    assert _codes(timeline.notes(doc)) == [timeline.CHECK_DIRECTION]


# -- both gates ------------------------------------------------------------------------------------------------------

def _instance(tmp_path: Path, edit) -> Path:
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    edit(doc["relationships"])
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


@pytest.mark.parametrize("edit, text", [
    (lambda r: r["divested"]["timeline"].update(marks="ended"), "ended"),
    (lambda r: r["divested"]["timeline"].pop("marks"), timeline.BAD_SHAPE),
    (lambda r: r["divested"]["timeline"].update(kind="end"), "kind"),
    (lambda r: r["acquired"].pop("timeline"), timeline.ONLY_END),
])
def test_MUST_FAIL_both_gates_refuse(tmp_path, edit, text):
    path = _instance(tmp_path, edit)
    errors = [f.message for f in conformance.Conformance(SCHEMA).check_instance(path) if f.level == conformance.ERROR]
    assert any(text in m for m in errors), errors
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(path)
    assert text in str(refused.value)


def test_both_gates_warn_and_compile(tmp_path):
    joined = {"family": "acquisition", "marks": "state"}
    path = _instance(tmp_path, lambda r: r["is_subsidiary_of"].update(timeline=joined))
    found = conformance.Conformance(SCHEMA).check_instance(path)
    assert not [f for f in found if f.level == conformance.ERROR]
    assert [f for f in found if f.level == conformance.WARN and timeline.CHECK_DIRECTION in f.message]
    assert any(timeline.CHECK_DIRECTION in w for w in compile.compile_instance(path).warnings)


@pytest.mark.parametrize("name", sorted(BUNDLES))
def test_the_shipped_bundles_carry_it_unchanged_and_without_a_warning(name):
    source = yaml.safe_load((ROOT / f"{BUNDLES[name]}.yaml").read_text(encoding="utf-8"))
    compiled = json.loads((ROOT / f"{BUNDLES[name]}.compiled.json").read_text(encoding="utf-8"))
    declared = {rel: spec["timeline"] for rel, spec in source["relationships"].items() if "timeline" in spec}
    assert declared
    assert {rel: spec["timeline"] for rel, spec in compiled["relationships"].items() if "timeline" in spec} == declared
    assert timeline.notes(source) == []


def test_a_carry_check_sees_a_dropped_and_an_invented_block():
    source = {"relationships": {"a": _rel("state"), "b": _rel()}}
    assert compile._timeline_carry_problems(source, source) == []
    assert len(compile._timeline_carry_problems({"relationships": {"a": _rel(), "b": _rel("state")}}, source)) == 2
