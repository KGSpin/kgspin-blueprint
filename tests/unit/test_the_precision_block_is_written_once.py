"""The precision settings stand once for the bundle, in `relationship_defaults.precision`; a relationship writes only
what differs. Its three lists take a language pack's list by reference, and `{not}` switches one entry of it off."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, fill, required  # noqa: E402

BED = ROOT / "references" / "beds" / "lorem" / "bundle"
SHIPPED = [*sorted((ROOT / "examples").glob("*.yaml")), BED / "lorem.yaml"]
FINANCIAL = ROOT / "examples" / "financial.yaml"
CUES = {"ref": "linguistic/en@7.0.0#contrast_markers"}
CITATIONS = {"ref": "linguistic/global@1.0.0#citation_patterns"}
PHRASES = ["rather than", "instead of", "without"]


def _load(path: Path) -> dict:
    return yaml.load(path.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))


def _write(tmp_path: Path, doc: dict) -> Path:
    out = tmp_path / "bundle.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def _compiled(tmp_path: Path, edit) -> dict:
    doc = _load(FINANCIAL)
    edit(doc)
    return compile.compile_instance(_write(tmp_path, doc)).artifact


def _shared(doc: dict) -> dict:
    return doc["relationship_defaults"]["precision"]


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
def test_no_shipped_relationship_repeats_a_shared_value(path):
    doc = _load(path)
    repeated = [(rel, lever, key) for rel, spec in doc["relationships"].items()
                for lever, block in (spec.get("precision") or {}).items() for key, value in block.items()
                if key in _shared(doc)[lever] and _shared(doc)[lever][key] == value]
    assert not repeated


def test_the_three_phrases_stand_in_the_english_pack_and_the_citation_shape_in_the_global_one():
    english = _load(ROOT / "references/common/linguistic/en@7.0.0.yaml")["lists"]["contrast_markers"]
    shared = _load(ROOT / "references/common/linguistic/global@1.0.0.yaml")["lists"]["citation_patterns"]
    assert english == {"type": "words", "entries": PHRASES}
    assert [(e["key"], e["pattern"]) for e in shared["entries"]] == [("et_al", r"\bet\s+al\b\.?")]


def test_a_reference_in_each_list_is_expanded_and_its_origin_recorded(tmp_path):
    def edit(doc):
        _shared(doc)["generic_endpoint_sieve"]["generic_noun_lexicon"] = ["memory", {
            "ref": "linguistic/en@7.0.0#corporate_industry_nouns"}]
    compiled = _compiled(tmp_path, edit)["relationship_defaults"]["precision"]
    nouns = _load(ROOT / "references/common/linguistic/en@7.0.0.yaml")["lists"]["corporate_industry_nouns"]["entries"]
    assert compiled["generic_endpoint_sieve"]["generic_noun_lexicon"] == ["memory", *nouns]
    assert compiled["licensing_cue"]["inversion_cues"] == PHRASES
    assert {o["source"] for o in compiled["licensing_cue"]["inversion_cues__origins"]} == {CUES["ref"]}
    assert [e["key"] for e in compiled["citation_shape_sieve"]["reject_pattern"]] == ["et_al"]


def test_one_entry_of_a_referenced_list_is_switched_off_at_either_level(tmp_path):
    def edit(doc):
        _shared(doc)["citation_shape_sieve"]["reject_pattern"] = [CITATIONS, {"not": "et_al"}]
        doc["relationships"]["divested"]["precision"] = {"licensing_cue": {"inversion_cues": [CUES, {"not": "without"}]}}
    compiled = _compiled(tmp_path, edit)
    own = compiled["relationships"]["divested"]["precision"]
    assert own["licensing_cue"]["inversion_cues"] == ["rather than", "instead of"]
    assert [r["value"] for r in own["licensing_cue"]["inversion_cues__removed"]] == ["without"]
    assert compiled["relationship_defaults"]["precision"]["licensing_cue"]["inversion_cues"] == PHRASES
    assert compiled["relationship_defaults"]["precision"]["citation_shape_sieve"]["reject_pattern"] == []
    assert "precision" not in compiled["relationships"]["acquired"]


@pytest.mark.parametrize("lever, key, value, said", [
    ("licensing_cue", "inversion_cues", [CUES, {"not": "no such phrase"}], "not_unmatched"),
    ("licensing_cue", "inversion_cues", [CITATIONS], "pattern"),
    ("licensing_cue", "inversion_cues", [{"ref": "linguistic/en@7.0.0#no_such_list"}], "no_such_list"),
    ("citation_shape_sieve", "reject_pattern", [r"\bibid\b"], "reject_pattern"),
    ("citation_shape_sieve", "reject_pattern", [{"key": "x", "pattern": "(", "meaning": "broken"}], "compile"),
    ("licensing_cue", "weight", -1, "relationship_defaults.precision.licensing_cue.weight is -1"),
], ids=["unmatched not", "list of another type", "unknown list", "bare string", "broken pattern", "negative weight"])
def test_MUST_FAIL_a_value_the_engine_could_not_read_is_refused(tmp_path, lever, key, value, said):
    with pytest.raises(compile.CompileError, match=said):
        _compiled(tmp_path, lambda doc: _shared(doc)[lever].__setitem__(key, value))


@pytest.mark.parametrize("lever, key", [(lever, key) for lever, block in _shared(_load(FINANCIAL)).items() for key in block])
def test_MUST_FAIL_a_key_written_at_neither_level_is_refused_naming_it_and_each_relationship(tmp_path, lever, key):
    doc = _load(FINANCIAL)
    value = _shared(doc)[lever].pop(key)
    doc["relationships"]["offers"]["precision"] = {lever: {key: value}}
    path = _write(tmp_path, doc)
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(path)
    findings = conformance.Conformance(ROOT / "references/schemas/v6.3.56.yaml").check_instance(path)
    linted = " ".join(f.message for f in findings if f.level == conformance.ERROR)
    for rel in doc["relationships"]:
        said = f"{required.MISSING} relationships.{rel}.precision.{lever}.{key} "
        assert (said in str(refused.value)) is (said in linted) is (rel != "offers"), rel


def test_the_fill_step_writes_a_missing_key_once_for_the_bundle():
    text = FINANCIAL.read_text(encoding="utf-8")
    line = "      refuse_cross_clause: true\n"
    assert text.count(line) == 1
    filled, done = fill.fill(text.replace(line, "", 1))
    assert done == [(("relationship_defaults", "precision", "licensing_cue", "refuse_cross_clause"), True)]
    assert yaml.safe_load(filled) == yaml.safe_load(text)


def test_the_fill_step_starts_a_bundle_with_no_precision_block_switched_off():
    doc = _load(ROOT / "examples" / "twowiki.yaml")
    del doc["relationship_defaults"]["precision"]
    filled, _done = fill.fill(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))
    levers = _shared(yaml.safe_load(filled))
    assert levers == {lever: {"enabled": "disabled"} for lever in ("generic_endpoint_sieve", "licensing_cue",
                                                                   "citation_shape_sieve", "assertion")}
