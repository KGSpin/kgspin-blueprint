"""Keys from a named list: `map <KEY> in key_lists.<list> -> <VALUE>`.

Two maps take their keys from a roster kgspin-core owns: `seat_choice.weights` (the seat signals, under
`relationship_defaults.seat_choice` and `relationships.<REL_NAME>.seat_choice`) and
`ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.evidence_weights` (the evidence families). The schema holds each roster as data in
its `key_lists:` header; the linter (exit 1) and the compiler (exit 2) refuse any other key. Each roster must equal
the installed kgspin-core's, so the two cannot drift apart silently. An evidence-weight cell holds the keys of one
of the records its type lists: `{value, lineage?, normalization?, subtype_prior?}` or `{table}`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, dictionary, shapes

SCHEMA = ROOT / "references" / "schemas" / "v6.3.48.yaml"
FINANCIAL = ROOT / "examples" / "financial.yaml"
TWOWIKI = ROOT / "examples" / "twowiki.yaml"

seat_choice = pytest.importorskip(
    "kgspin_core.execution._seat_choice",
    reason="kgspin-core is not installed; the schema's rosters are checked against an installed engine")
evidence_families = pytest.importorskip(
    "kgspin_core.capabilities.evidence_families",
    reason="kgspin-core is not installed; the schema's rosters are checked against an installed engine")


def _lists() -> dict:
    return dictionary.load(SCHEMA).key_lists


def test_the_seat_signal_list_is_the_engines():
    assert _lists()["seat_signals"] == tuple(seat_choice.SIGNALS)


def test_the_evidence_family_list_is_the_engines():
    assert _lists()["evidence_families"] == tuple(sorted(evidence_families.family_ids()))


def test_the_evidence_family_list_is_the_receipts():
    import json
    receipt = json.loads((ROOT / "references" / "contracts" / "core-evidence-families.json").read_text())
    assert _lists()["evidence_families"] == tuple(f["name"] for f in receipt["families"])


def test_both_seat_choice_blocks_and_evidence_weights_name_their_list():
    root = dictionary.load(SCHEMA)
    rel = root.children["relationships"].wildcard_child()
    weights = (rel.children["seat_choice"].children["weights"],
               root.children["relationship_defaults"].children["seat_choice"].children["weights"])
    assert [shapes.map_key_list(w.value) for w in weights] == ["seat_signals", "seat_signals"]
    cell = root.children["ontology"].wildcard_child().wildcard_child().children["evidence_weights"]
    assert shapes.map_key_list(cell.value) == "evidence_families"
    assert shapes.map_value_records(cell.value) == (
        frozenset({"value", "lineage", "normalization", "subtype_prior"}), frozenset({"table"}))


def test_the_notation():
    assert shapes.map_key_list("map SIGNAL in key_lists.seat_signals -> float >= 0") == "seat_signals"
    assert shapes.map_key_list("map LABEL -> float") is None
    assert shapes.is_open_map("map SIGNAL in key_lists.seat_signals -> float >= 0")
    records = (frozenset({"value", "lineage"}), frozenset({"table"}))
    assert shapes.record_fit(records, {"value": 1}) == []
    assert shapes.record_fit(records, {"table": "x"}) == []
    assert shapes.record_fit(records, {"table": "x", "value": 1}) == ["table"]
    assert shapes.record_fit(records, {"table": "x", "note": 1}) == ["note"]


def _write(tmp_path: Path, source: Path, edit) -> Path:
    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    edit(doc)
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def _company(doc):
    return doc["ontology"]["ORG"]["COMPANY"]["evidence_weights"]


REFUSED = {
    "an unknown seat signal in relationship_defaults": (
        FINANCIAL, lambda d: d["relationship_defaults"]["seat_choice"]["weights"].update(not_a_signal={"value": 1.0}),
        "relationship_defaults.seat_choice.weights.not_a_signal"),
    "an unknown seat signal on a relationship": (
        FINANCIAL, lambda d: d["relationships"]["offers"]["seat_choice"]["weights"].update(not_a_signal=1.0),
        "relationships.offers.seat_choice.weights.not_a_signal"),
    "an unknown evidence family": (
        FINANCIAL, lambda d: _company(d).update(not_a_family={"value": 0.5, "lineage": "bootstrap"}),
        "ontology.ORG.COMPANY.evidence_weights.not_a_family"),
    "the retired family span_claim": (
        FINANCIAL, lambda d: _company(d).update(span_claim={"value": 0.5, "lineage": "bootstrap"}),
        "ontology.ORG.COMPANY.evidence_weights.span_claim"),
    "an unread key in a cell": (
        FINANCIAL, lambda d: _company(d)["anchor"].update(note="hand note"),
        "ontology.ORG.COMPANY.evidence_weights.anchor.note"),
    "a table beside a value": (
        FINANCIAL, lambda d: _company(d)["anchor"].update(table="calib/x@1"),
        "ontology.ORG.COMPANY.evidence_weights.anchor.table"),
}


@pytest.mark.parametrize("case", sorted(REFUSED))
def test_MUST_FAIL_refused_by_lint_and_compile(tmp_path, capsys, case):
    source, edit, dotted = REFUSED[case]
    instance = _write(tmp_path, source, edit)
    text = f"{conformance.UNDECLARED}: `{dotted}` is not declared in schema 6.3.48"
    assert conformance.main([str(instance)]) == 1
    assert text in capsys.readouterr().out
    assert compile.main(["--instance", str(instance), "--output", str(tmp_path / "bundle.json")]) == 2
    assert text in capsys.readouterr().out
    assert not (tmp_path / "bundle.json").exists()


def _every_signal(doc):
    weights = doc["relationship_defaults"]["seat_choice"]["weights"]
    for signal in dictionary.load(SCHEMA).key_lists["seat_signals"]:
        weights.setdefault(signal, {"value": 0.0})


ACCEPTED = {
    "every seat signal": (FINANCIAL, _every_signal),
    "a bare-number signal weight on a relationship": (
        FINANCIAL, lambda d: d["relationships"]["offers"]["seat_choice"]["weights"].update(cue=0.5)),
    "a cell without lineage": (FINANCIAL, lambda d: _company(d)["anchor"].pop("lineage")),
    "a spaCy cell with a subtype prior": (TWOWIKI, lambda d: None),
}


@pytest.mark.parametrize("case", sorted(ACCEPTED))
def test_accepted_by_lint_and_compile(tmp_path, capsys, case):
    source, edit = ACCEPTED[case]
    instance = _write(tmp_path, source, edit)
    assert conformance.main([str(instance)]) == 0, capsys.readouterr().out
    assert compile.main(["--instance", str(instance), "--output", str(tmp_path / "bundle.json")]) == 0, \
        capsys.readouterr().out
