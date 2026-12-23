"""A key the schema does not declare is refused at every depth, by the compiler and the linter alike.

One walk (`Conformance.check_instance`, the check `lint` runs) decides it for both: compile runs it first and refuses
on its errors, so the two name the same keys with the same text. The keys an author chooses are the ones the schema declares open: a
`<WILDCARD>` slot (the name must fit its key domain) or a `map <KEY> -> <VALUE>` slot. A retired key is an
undeclared key, and so is a slot the schema still lists but marks retired in its `legacy_key_index:`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, dictionary, shapes

SCHEMA = ROOT / "references" / "schemas" / "v6.3.51.yaml"
TWOWIKI = ROOT / "examples" / "twowiki.yaml"
FINANCIAL = ROOT / "examples" / "financial.yaml"
SHIPPED = (TWOWIKI, FINANCIAL, ROOT / "examples" / "twowiki-sr.yaml",
           ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml")


def _node(doc: dict, path: str):
    node = doc
    for part in path.split(".") if path else ():
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def _with_key(tmp_path: Path, source: Path, parent: str, key: str, value: object = 1) -> Path:
    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    _node(doc, parent)[key] = value
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


# (source bundle, parent path, key, value, the dotted path the refusal names)
CASES = {
    "top level": (TWOWIKI, "", "zzz_unknown", 1, "zzz_unknown"),
    "under an entity type": (TWOWIKI, "ontology.PERSON.INDIVIDUAL_PERSON", "zzz_unknown", 1,
                             "ontology.PERSON.INDIVIDUAL_PERSON.zzz_unknown"),
    "under a parent type (key domain)": (TWOWIKI, "ontology.PERSON", "zzz_unknown", 1,
                                         "ontology.PERSON.zzz_unknown"),
    "under a relationship": (TWOWIKI, "relationships.directed_by", "zzz_unknown", 1,
                             "relationships.directed_by.zzz_unknown"),
    "under relationship_defaults": (TWOWIKI, "relationship_defaults", "zzz_unknown", 1,
                                    "relationship_defaults.zzz_unknown"),
    "inside seat_choice": (TWOWIKI, "relationship_defaults.seat_choice", "zzz_unknown", 1,
                           "relationship_defaults.seat_choice.zzz_unknown"),
    "inside a map record leaf": (FINANCIAL, "relationship_defaults.seat_choice.sentence_window", "zzz_unknown", 1,
                                 "relationship_defaults.seat_choice.sentence_window.zzz_unknown"),
    "in an anchor entry": (FINANCIAL, "relationships.holds_position_at.anchors.0", "zzz_unknown", 1,
                           "relationships.holds_position_at.anchors[0].zzz_unknown"),
    "under identity": (TWOWIKI, "identity", "zzz_unknown", 1, "identity.zzz_unknown"),
    "a leading underscore": (TWOWIKI, "relationships.directed_by", "_note", "hand note",
                             "relationships.directed_by._note"),
    "a removed key (equivalents)": (TWOWIKI, "relationships.directed_by", "equivalents", ["x"],
                                    "relationships.directed_by.equivalents"),
    "a retired key (symmetric)": (TWOWIKI, "relationships.directed_by", "symmetric", True,
                                  "relationships.directed_by.symmetric"),
    "a retired top-level key (linguistic_pack)": (TWOWIKI, "", "linguistic_pack", "x", "linguistic_pack"),
    "a slot the schema lists as retired (identity.linguistic_pack)": (TWOWIKI, "identity", "linguistic_pack", "x",
                                                                      "identity.linguistic_pack"),
    "a slot the schema lists as retired (identity.linguistic_packs)": (TWOWIKI, "identity", "linguistic_packs",
                                                                       ["x"], "identity.linguistic_packs"),
}


def _expected_text(dotted: str) -> str:
    return f"{conformance.UNDECLARED}: `{dotted}` is not declared in schema 6.3.51"


@pytest.mark.parametrize("case", sorted(CASES))
def test_MUST_FAIL_compile_refuses_an_undeclared_key(tmp_path, case):
    source, parent, key, value, dotted = CASES[case]
    instance = _with_key(tmp_path, source, parent, key, value)
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(instance)
    message = str(refused.value)
    assert message.startswith("compile.check: ")
    assert _expected_text(dotted) in message


@pytest.mark.parametrize("case", sorted(CASES))
def test_MUST_FAIL_lint_reports_the_same_key_as_an_error(tmp_path, case):
    source, parent, key, value, dotted = CASES[case]
    instance = _with_key(tmp_path, source, parent, key, value)
    findings = conformance.Conformance(SCHEMA).check_instance(instance)
    hits = [f for f in findings if f.message.startswith(_expected_text(dotted))]
    assert hits and all(f.level == conformance.ERROR for f in hits)


def test_compile_cli_exits_2_and_names_the_path(tmp_path, capsys):
    instance = _with_key(tmp_path, TWOWIKI, "relationships.directed_by", "zzz_unknown")
    out = tmp_path / "bundle.json"
    assert compile.main(["--instance", str(instance), "--output", str(out)]) == 2
    printed = capsys.readouterr().out
    assert _expected_text("relationships.directed_by.zzz_unknown") in printed
    assert not out.exists()


def test_lint_cli_exits_1_on_a_retired_key(tmp_path, capsys):
    instance = _with_key(tmp_path, TWOWIKI, "relationships.directed_by", "equivalents", ["x"])
    assert conformance.main([str(instance)]) == 1
    printed = capsys.readouterr().out
    assert _expected_text("relationships.directed_by.equivalents") in printed


@pytest.mark.parametrize("bundle", SHIPPED, ids=lambda p: p.name)
def test_every_shipped_bundle_declares_only_declared_keys(bundle):
    findings = conformance.Conformance(SCHEMA).check_instance(bundle)
    assert not [f for f in findings if conformance.UNDECLARED in f.message]


def test_user_named_keys_in_open_maps_still_pass(tmp_path):
    """Entity types, relationship names and evidence-weight families are the author's names: the schema declares
    those positions open, and a NEW name in them is no undeclared key."""
    root = dictionary.load(SCHEMA)
    assert root.children["relationships"].wildcard_child().name == "<REL_NAME>"
    assert root.children["ontology"].wildcard_child().name == "<SPACY_TYPE>"
    weights = root.children["ontology"].wildcard_child().wildcard_child().children["evidence_weights"]
    assert shapes.is_open_map(weights.value) and weights.children

    doc = yaml.safe_load(TWOWIKI.read_text(encoding="utf-8"))
    rels = doc["relationships"]
    rels["a_new_relationship_name"] = rels.pop("directed_by")
    person = doc["ontology"]["PERSON"]
    person["A_NEW_TYPE_NAME"] = person.pop("INDIVIDUAL_PERSON")
    instance = tmp_path / "renamed.yaml"
    instance.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    findings = conformance.Conformance(SCHEMA).check_instance(instance)
    assert not [f for f in findings if conformance.UNDECLARED in f.message]


def test_the_schema_spelling_decides_open_and_closed_maps():
    assert shapes.is_open_map("map family -> calibration")
    assert shapes.is_open_map("map LABEL -> float")
    assert not shapes.is_open_map("map {seat_choice?}")
    assert not shapes.is_open_map("float 0-1")
    assert shapes.record_keys("map {anchor?: integer >= 0, cue_claim?: integer >= 0}") == {"anchor", "cue_claim"}
    assert shapes.record_keys("map {value: float 0-1 (1 excluded), lineage: bootstrap | measured} (a cell record)") \
        == {"value", "lineage"}
    assert shapes.record_keys("map family -> calibration") is None
