"""An armed `formation.possessive_is_rel_marker` needs the seat its possessor takes, `formation.possessor_seat`.

The marker says a possessor takes a seat of the relationship; `possessor_seat`, beside it, says which (`subject` or
`object`), and `none` that it takes none. The compiler and the linter refuse an armed marker beside `none`, naming both
fields, a seat that is not written, and any other value. Declaring the seat arms no weighted seat choice. The old spelling,
`seat_choice.possessive_seat`, is refused as retired. kgspin-core refuses the same bundles when it loads them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, cues

EXAMPLE = ROOT / "examples" / "financial.yaml"
#: the example relationship that arms the marker
REL = "offers"


def _doc(seat=...):
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    formation = doc["relationships"][REL]["formation"]
    assert formation["possessive_is_rel_marker"] is True
    if seat is ...:
        formation.pop("possessor_seat", None)
    else:
        formation["possessor_seat"] = seat
    return doc


def _write(tmp_path: Path, doc: dict) -> Path:
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def test_the_shipped_example_declares_a_seat():
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    assert doc["relationships"][REL]["formation"]["possessor_seat"] == "subject"
    assert cues.possessor_seat_problems(doc) == []


@pytest.mark.parametrize("seat", ["subject", "object"])
def test_a_declared_seat_is_not_flagged(seat):
    assert cues.possessor_seat_problems(_doc(seat)) == []


@pytest.mark.parametrize("seat", ["none", ...], ids=["none", "not written"])
def test_MUST_FAIL_an_armed_marker_with_no_seat_is_an_error_naming_both_fields(seat):
    problems = cues.possessor_seat_problems(_doc(seat))
    assert [p.level for p in problems] == [cues.ERROR]
    msg = problems[0].message
    assert f"relationships.{REL}.formation.possessive_is_rel_marker" in msg
    assert f"relationships.{REL}.formation.possessor_seat names no seat" in msg


@pytest.mark.parametrize("where", ["defaults", "relationship"])
def test_MUST_FAIL_the_seat_choice_spelling_is_retired(tmp_path, capsys, where):
    doc = _doc("subject")
    if where == "defaults":
        doc["relationship_defaults"]["seat_choice"]["possessive_seat"] = "subject"
    else:
        doc["relationships"][REL]["seat_choice"]["possessive_seat"] = "subject"
    assert any("seat_choice.possessive_seat is retired" in p.message for p in cues.possessor_seat_problems(doc))
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_write(tmp_path, doc)), "--output", str(target)])
    capsys.readouterr()
    assert rc != 0 and not target.exists()


@pytest.mark.parametrize("seat, said", [("none", "formation.possessor_seat names no seat"),
                                        (..., "formation.possessor_seat is not written")], ids=["none", "not written"])
def test_MUST_FAIL_the_compiler_refuses_it_and_writes_nothing(tmp_path, capsys, seat, said):
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_write(tmp_path, _doc(seat))), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0
    assert "REFUSING to compile" in out and said in out
    assert not target.exists()


@pytest.mark.parametrize("seat, said", [("none", "formation.possessor_seat names no seat"),
                                        (..., "formation.possessor_seat is not written")], ids=["none", "not written"])
def test_MUST_FAIL_the_linter_refuses_it(tmp_path, capsys, seat, said):
    assert conformance.main([str(_write(tmp_path, _doc(seat)))]) == 1
    assert said in capsys.readouterr().out


@pytest.mark.parametrize("seat", ["subject", "object"])
def test_a_declared_seat_needs_no_coreference_list_and_draws_no_warning(seat):
    # the example arms the marker with no `subject_coreference` list: the declared seat is the whole requirement
    doc = _doc(seat)
    assert doc["relationships"][REL]["formation"]["subject_coreference"] == "disabled"
    assert [p for p in cues.formation_warnings(doc) if f"relationships.{REL}." in p.message] == []


@pytest.mark.parametrize("seat", ["subject", "object"])
def test_the_compiler_carries_the_declared_seat_and_the_seat_choice_stays_as_written(tmp_path, capsys, seat):
    target = tmp_path / "out" / "bundle.json"
    doc = _doc(seat)
    rc = compile.main(["--instance", str(_write(tmp_path, doc)), "--output", str(target)])
    capsys.readouterr()
    assert rc == 0
    compiled = json.loads(target.read_text(encoding="utf-8"))
    assert compiled["relationships"][REL]["formation"]["possessor_seat"] == seat
    assert compiled["relationships"][REL]["seat_choice"] == doc["relationships"][REL]["seat_choice"]


@pytest.mark.parametrize("value", ["either", "both"])
def test_MUST_FAIL_a_value_outside_the_legal_values_is_refused_naming_them(tmp_path, capsys, value):
    assert any(f"formation.possessor_seat is {value!r}, not a legal value" in p.message
               for p in cues.possessor_seat_problems(_doc(value)))
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_write(tmp_path, _doc(value))), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0 and not target.exists()
    assert "possessor_seat" in out and value in out


# -- who may possess: the list limits the POSSESSOR, so it lives inside the possessor seat's types --------------------

def _listed(seat, listed):
    doc = _doc(seat)
    doc["relationships"][REL]["formation"]["subject_coreference"] = list(listed)
    return doc


def _seat_types(seat):
    return [str(t) for t in _doc(seat)["relationships"][REL][f"{seat}_types"]]


@pytest.mark.parametrize("seat", ["subject", "object"])
def test_a_list_inside_the_possessor_seat_types_is_admitted(seat):
    doc = _listed(seat, _seat_types(seat))
    assert cues.subject_coreference_problems(doc) == [] and cues.possessor_seat_problems(doc) == []


@pytest.mark.parametrize("seat, other", [("subject", "object"), ("object", "subject")])
def test_MUST_FAIL_a_list_outside_the_possessor_seat_types_is_refused_naming_the_fields(seat, other):
    outside = [t for t in _seat_types(other) if t not in _seat_types(seat)]
    assert outside
    problems = cues.subject_coreference_problems(_listed(seat, outside))
    assert [p.level for p in problems] == [cues.ERROR]
    msg = problems[0].message
    assert f"relationships.{REL}.formation.subject_coreference" in msg
    assert f"relationships.{REL}.{seat}_types" in msg
    assert f"relationships.{REL}.formation.possessor_seat is {seat}" in msg


def test_MUST_FAIL_an_armed_marker_whose_possessor_set_is_empty_is_refused(tmp_path, capsys):
    doc = _doc("object")
    doc["relationships"][REL]["object_types"] = []
    problems = cues.possessor_seat_problems(doc)
    assert [p.level for p in problems] == [cues.ERROR]
    msg = problems[0].message
    assert "no type may possess" in msg
    for field in ("formation.possessive_is_rel_marker", "formation.possessor_seat", "object_types",
                  "formation.subject_coreference"):
        assert f"relationships.{REL}.{field}" in msg
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_write(tmp_path, doc)), "--output", str(target)])
    capsys.readouterr()
    assert rc != 0 and not target.exists()


def test_MUST_FAIL_the_compiler_refuses_a_list_outside_the_object_seat(tmp_path, capsys):
    # a person-to-organisation relation on the object seat with a person-type list: no type could possess
    target = tmp_path / "out" / "bundle.json"
    doc = _listed("object", [t for t in _seat_types("subject") if t not in _seat_types("object")])
    rc = compile.main(["--instance", str(_write(tmp_path, doc)), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0 and not target.exists()
    assert f"relationships.{REL}.object_types" in out
