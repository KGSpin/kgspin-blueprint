"""Every setting a bundle must write states the value the bootstrap writes, the compiler and the engine refuse a bundle
that leaves one out, and the fill step writes the missing ones without touching what is there."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from scripts.compiler import compile, conformance, declared, fill, rel_floors, required

ROOT = Path(__file__).resolve().parents[1]
VERSION = "6.3.57"
SCHEMA = yaml.safe_load((ROOT / f"references/schemas/v{VERSION}.yaml").read_text(encoding="utf-8"))
TYPE, REL = "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/", "relationships/<REL_NAME>/"
SHIPPED = [ROOT / "examples" / name for name in ("financial.yaml", "twowiki.yaml")] + [
    ROOT / "references/beds/lorem/bundle/lorem.yaml"]
FLOWS = sorted([*(ROOT / "references/flows").glob("*.FLOW.yaml"), *(ROOT / "references/beds/lorem/flow").rglob("*.FLOW.yaml")])

#: The rows whose starting value is worked out from the rest of the bundle, by the function named.
WORKED_OUT = {
    REL + "confidence_floor": rel_floors.starting,
    TYPE + "evidence_weights": None,          # each family's cell is `evidence_family_defaults`' own
    # a fact of the document's language, taken from its pack: no value of it is every language's
    **{f"vocabulary/{name}": None for name in (
        "clause_punctuation", "corporate_legal_forms_position", "family_name_position", "office_titles_adjacency_requires",
        "past_participle", "relative_pronoun", "word_order")},
}


def _at(path: str) -> dict:
    node = SCHEMA
    for key in path.split("/"):
        node = node[key]
    return node


def _written(row: dict) -> bool:
    """Does the row, or for a block every row the bundle must write inside it, state a starting value?"""
    return "bootstrap" in row or any(isinstance(child, dict) and "required" in child for child in row.values())


def test_every_required_row_states_what_the_bootstrap_writes():
    rows = dict(required.rows(VERSION))
    assert len(rows) > 80
    silent = {path for path in rows if not _written(_at(path)) and path not in WORKED_OUT}
    # a relationship with no seat choice of its own, where the bundle states one for all of them
    assert silent == set()
    families = {f.split(".")[0] for f in rows[TYPE + "evidence_weights"]["keys"]}
    assert all("value" in SCHEMA["evidence_family_defaults"][family] for family in families)


def test_a_required_row_says_it_is_refused_when_missing():
    for path, _condition in required.rows(VERSION):
        assert "REQUIRED" in str(_at(path).get("description", "")) or not _at(path).get("description"), path


def test_the_engine_holds_the_schemas_rows():
    settings = pytest.importorskip("kgspin_core.capabilities.required_settings",
                                   reason="kgspin-core is not installed, or is a release before the table")
    assert settings.ROWS == required.engine_rows(VERSION)


def test_the_engine_holds_the_schemas_lists():
    """The vocabulary's required rows are not in the engine's table: they are the fields of its list table."""
    fields = pytest.importorskip("kgspin_core.flow.list_fields")
    assert {f.path.replace(".", "/") for f in fields.LIST_FIELDS.values()} - {"ner_models/dependency_roles"} == {
        path for path, _ in required.rows(VERSION) if path.startswith(required.VOCABULARY)}


def test_the_engine_holds_the_schemas_keys():
    keys = pytest.importorskip("kgspin_core.capabilities.declared_keys")
    assert keys.KEYS == declared.tree(VERSION)


def test_the_schema_states_one_floor_per_source_and_no_exception_for_a_relationship():
    declared = rel_floors.defaults_for(VERSION)
    assert declared.per_predicate == {} and "per_predicate" not in SCHEMA["relationship_floor_defaults"]
    assert declared.by_source["model_proposal"]["value"] == 0.4 and declared.summed["value"] == 0.2


def test_the_schema_says_everywhere_that_a_summed_floor_passes_only_what_is_above_it():
    said = " ".join((ROOT / f"references/schemas/v{VERSION}{end}").read_text(encoding="utf-8")
                    for end in (".yaml", ".entry-grammar.json"))
    assert not re.search(r"mass\s*>=\s*confidence_floor\.mass", said)
    assert len(re.findall(r"mass\s*>\s*confidence_floor\.mass", said)) == 2


def test_one_anchor_at_the_starting_strength_clears_the_starting_summed_floor():
    weight = _at(REL + "evidence_weights")["bootstrap"]["anchor"]["value"]
    assert _at(REL + "signal_strength")["bootstrap"] * weight > _at("relationship_floor_defaults/mass")["value"]


# ------------------------------------------------------------------ what the shipped files write


@pytest.mark.parametrize("path", SHIPPED + FLOWS, ids=lambda p: p.name)
def test_every_shipped_bundle_and_flow_writes_every_setting(path):
    pytest.importorskip("kgspin_core.capabilities.required_settings")
    text = path.read_text(encoding="utf-8")
    assert fill.fill(text) == (text, [])


# ------------------------------------------------------------------ a missing one is refused


def _bundle() -> dict:
    return yaml.safe_load((ROOT / "examples" / "twowiki.yaml").read_text(encoding="utf-8"))


def _write(tmp_path: Path, doc: dict) -> Path:
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


#: One setting of each kind: numbers, a relationship's own, a type's own, whole blocks.
CASES = ("list_vote.min_margin", "relation_model.entity_threshold", "relation_model.relation_threshold",
         "protagonist.declared_name_min_chars", "relationships.child_of.signal_strength",
         "relationships.child_of.direction", "relationships.child_of.reading_order_first_seat",
         "relationships.child_of.formation.possessor_seat",
         "ontology.PERSON.INDIVIDUAL_PERSON.confidence_floor",
         "ontology.PERSON.INDIVIDUAL_PERSON.evidence_weights.sibling",
         "ontology.PERSON.INDIVIDUAL_PERSON.span_completion", "ontology.PERSON.INDIVIDUAL_PERSON.surface_policy",
         "ontology.PERSON.INDIVIDUAL_PERSON.span_completion_max_extension_tokens", "ontology.suppress",
         "ontology.PERSON.keywords", "ontology.PERSON.INDIVIDUAL_PERSON.negation", "relationships.child_of.excludes",
         "relationships.child_of.contradictors", "protagonist.self_reference")


def _without(doc: dict, path: str) -> dict:
    *into, last = path.split(".")
    node = doc
    for key in into:
        node = node[key]
    del node[last]
    return doc


@pytest.mark.parametrize("path", CASES)
def test_MUST_FAIL_a_bundle_that_leaves_a_setting_out_is_refused_by_name(tmp_path, path):
    source = _write(tmp_path, _without(_bundle(), path))
    said = f"{required.MISSING} {path}"
    with pytest.raises(compile.CompileError, match=re.escape(said)):
        compile.compile_instance(source)
    findings = conformance.Conformance(ROOT / f"references/schemas/v{VERSION}.yaml").check_instance(source)
    assert any(said in f.message for f in findings if f.level == conformance.ERROR)


def test_the_compiler_writes_no_value_of_its_own():
    """Each number of the compiled bundle that a schema row could have supplied is the source's."""
    doc, built = _bundle(), compile.compile_instance(ROOT / "examples" / "twowiki.yaml").artifact
    for block in ("list_vote", "relation_model", "mentions_record", "identity_resolution"):
        assert built[block] == doc[block], block
    for name, spec in doc["relationships"].items():
        for key in ("signal_strength", "direction", "reading_order_first_seat", "confidence_floor", "evidence_weights"):
            assert built["relationships"][name].get(key) == spec.get(key), (name, key)


# ------------------------------------------------------------------ the fill step


def test_the_fill_step_writes_what_was_left_out_and_touches_nothing_else(tmp_path):
    pytest.importorskip("kgspin_core.capabilities.required_settings")
    text = (ROOT / "examples" / "twowiki.yaml").read_text(encoding="utf-8")
    line = next(x for x in text.splitlines(keepends=True) if x.startswith("  relation_threshold:"))
    cut = text.replace(line, "", 1)
    filled, done = fill.fill(cut)
    assert done == [(("relation_model", "relation_threshold"), None)]
    assert yaml.safe_load(filled) == yaml.safe_load(text)
    assert [x for x in filled.splitlines() if x not in cut.splitlines()] == [line.rstrip("\n")]
    path = tmp_path / "b.yaml"
    path.write_text(cut, encoding="utf-8")
    assert fill.main([str(path), "--check"]) == 1 and path.read_text(encoding="utf-8") == cut
    assert fill.main([str(path)]) == 0 and path.read_text(encoding="utf-8") == filled
    assert fill.main([str(path), "--check"]) == 0


def test_the_fill_step_writes_a_types_surface_policy_as_whole():
    pytest.importorskip("kgspin_core.capabilities.required_settings")
    text = (ROOT / "examples" / "twowiki.yaml").read_text(encoding="utf-8")
    at = ("ontology", "PRODUCT", "COMMERCIAL_OFFERING", "surface_policy")
    line = "      surface_policy: maker_retaining\n"
    assert text.count(line) == 1
    filled, done = fill.fill(text.replace(line, "", 1))
    assert [edit[0] for edit in done] == [at]
    doc = yaml.safe_load(filled)
    assert doc["ontology"]["PRODUCT"]["COMMERCIAL_OFFERING"]["surface_policy"] == "whole"


def test_MUST_FAIL_the_fill_step_refuses_a_bundle_at_an_older_schema(tmp_path, capsys):
    text = (ROOT / "examples" / "twowiki.yaml").read_text(encoding="utf-8").replace("6.3.57", "6.3.54")
    path = tmp_path / "b.yaml"
    path.write_text(text, encoding="utf-8")
    assert fill.main([str(path)]) == 2 and path.read_text(encoding="utf-8") == text
    assert "schema_version.older" in capsys.readouterr().out


def test_the_fill_step_keeps_comments_and_order():
    text = """# a made-up flow
flow:
  # the layout comes first
  - step: preprocess_layout   # reads the document
  - step: extract_relationships_hmodule
    mode: per_typed_pair
"""
    pytest.importorskip("kgspin_core.capabilities.required_settings")
    filled, done = fill.fill(text)
    kept = filled.splitlines()
    assert [x for x in kept if x in text.splitlines()] == text.splitlines()
    doc = yaml.safe_load(filled)
    assert doc["flow"][1]["mode"] == "per_typed_pair" and doc["flow"][1]["pair_threshold"] == 0.3
    assert doc["thresholds"]["threshold_hierarchy"] == ["pair_threshold", "anchor_threshold"]
    assert fill.fill(filled) == (filled, [])


@pytest.mark.parametrize("text, change, want", [
    ("a:\n  b: 1  # one\nc: 2\n", (("a", "d"), False), "a:\n  b: 1  # one\n  d: false\nc: 2\n"),
    ("a: {b: 1}\n", (("a", "d"), "none"), "a: {b: 1, d: none}\n"),
    ("a: {}\n", (("a", "d"), 0.5), "a: {d: 0.5}\n"),
    ("a:\n- b: 1\n- b: 2\n", (("a", 0, "c"), []), "a:\n- b: 1\n  c: []\n- b: 2\n"),
    ("a:\n  b: 1", (("x", "y"), {"v": 1}), "a:\n  b: 1\nx:\n  y: {v: 1}\n"),
])
def test_a_value_goes_to_the_end_of_its_block(text, change, want):
    assert fill.write(text, [change]) == want


def test_MUST_FAIL_a_value_under_a_scalar_is_not_overwritten():
    with pytest.raises(ValueError, match="already written"):
        fill.write("a: 1\n", [(("a", "b"), 2)])
