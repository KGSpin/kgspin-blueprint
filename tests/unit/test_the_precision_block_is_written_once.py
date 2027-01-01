"""The precision settings stand once for the bundle, in `relationship_defaults.precision`; a relationship writes only
what differs, of the settings whose value depends on what it means. The lists take a language pack's list by reference,
and `{not}` switches one entry of it off. No lever has a switch: an empty list, or a cost of 0, does nothing."""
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
#: what a relationship may write itself; every other key stands in `relationship_defaults.precision` alone
OWN = [("generic_endpoint_sieve", "generic_noun_lexicon"), ("licensing_cue", "weight"),
       ("licensing_cue", "refuse_cross_clause"), ("licensing_cue", "require_cue_in_clause"),
       ("licensing_cue", "bare_and_is_a_boundary")]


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
    nouns = {"ref": "domain/computing@1.0.0#generic_nouns"}

    def edit(doc):
        _shared(doc)["citation_shape_sieve"]["reject_pattern"] = [CITATIONS, {"not": "et_al"}]
        _shared(doc)["licensing_cue"]["inversion_cues"] = [CUES, {"not": "without"}]
        doc["relationships"]["offers"]["precision"] = {"generic_endpoint_sieve": {
            "generic_noun_lexicon": [nouns, {"not": "memory"}]}}
    compiled = _compiled(tmp_path, edit)
    shared = compiled["relationship_defaults"]["precision"]
    own = compiled["relationships"]["offers"]["precision"]["generic_endpoint_sieve"]
    everywhere = shared["generic_endpoint_sieve"]["generic_noun_lexicon"]
    assert "memory" in everywhere and own["generic_noun_lexicon"] == [w for w in everywhere if w != "memory"]
    assert [r["value"] for r in own["generic_noun_lexicon__removed"]] == ["memory"]
    assert shared["licensing_cue"]["inversion_cues"] == ["rather than", "instead of"]
    assert shared["citation_shape_sieve"]["reject_pattern"] == []
    assert "precision" not in compiled["relationships"]["acquired"]


def _refused(tmp_path: Path, doc: dict) -> tuple[str, str]:
    """What the compiler and the linter say of a bundle both refuse."""
    path = _write(tmp_path, doc)
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(path)
    findings = conformance.Conformance(ROOT / "references/schemas/v6.3.57.yaml").check_instance(path)
    return str(refused.value), " ".join(f.message for f in findings if f.level == conformance.ERROR)


@pytest.mark.parametrize("level", ["relationship_defaults", "relationships.offers"])
@pytest.mark.parametrize("lever, key, value", [
    *((lever, "enabled", "enabled") for lever in ("generic_endpoint_sieve", "licensing_cue", "assertion", "citation_shape_sieve")),
    ("licensing_cue", "cue_window_tokens", 4)])
def test_MUST_FAIL_a_removed_key_is_refused_by_name_at_both_levels(tmp_path, level, lever, key, value):
    doc = _load(FINANCIAL)
    block = doc
    for name in (*level.split("."), "precision", lever):
        block = block.setdefault(name, {})
    block[key] = value
    # a relationship has no `assertion` and no `citation_shape_sieve` block at all: the block is what is named there
    inside = level == "relationship_defaults" or lever in dict(OWN)
    dotted = f"{level}.precision.{lever}" + (f".{key}" if inside else "")
    for said in _refused(tmp_path, doc):
        assert f"{conformance.UNDECLARED}: `{dotted}` is not declared in schema 6.3.57" in said


@pytest.mark.parametrize("lever", ["generic_endpoint_sieve", "citation_shape_sieve"])
def test_MUST_FAIL_a_word_in_place_of_a_sieves_block_is_refused(tmp_path, lever):
    doc = _load(FINANCIAL)
    _shared(doc)[lever] = "disabled"
    for said in _refused(tmp_path, doc):
        assert f"relationship_defaults.precision.{lever}" in said


@pytest.mark.parametrize("lever, key", [(lever, key) for lever, block in _shared(_load(FINANCIAL)).items() for key in block
                                        if (lever, key) not in OWN])
def test_MUST_FAIL_a_relationship_that_writes_a_bundle_wide_key_is_refused_by_name(tmp_path, lever, key):
    doc = _load(FINANCIAL)
    doc["relationships"]["offers"]["precision"] = {lever: {key: _shared(doc)[lever][key]}}
    dotted = f"relationships.offers.precision.{lever}" + (f".{key}" if lever in dict(OWN) else "")
    for said in _refused(tmp_path, doc):
        assert f"{conformance.UNDECLARED}: `{dotted}` is not declared in schema 6.3.57" in said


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


@pytest.mark.parametrize("lever, key", OWN)
def test_MUST_FAIL_a_key_written_at_neither_level_is_refused_naming_it_and_each_relationship(tmp_path, lever, key):
    doc = _load(FINANCIAL)
    value = _shared(doc)[lever].pop(key)
    doc["relationships"]["offers"]["precision"] = {lever: {key: value}}
    refused, linted = _refused(tmp_path, doc)
    for rel in doc["relationships"]:
        said = f"{required.MISSING} relationships.{rel}.precision.{lever}.{key} "
        assert (said in refused) is (said in linted) is (rel != "offers"), rel


@pytest.mark.parametrize("lever, key", [(lever, key) for lever, block in _shared(_load(FINANCIAL)).items() for key in block
                                        if (lever, key) not in OWN])
def test_MUST_FAIL_a_bundle_wide_key_left_out_is_refused_by_name(tmp_path, lever, key):
    doc = _load(FINANCIAL)
    del _shared(doc)[lever][key]
    for said in _refused(tmp_path, doc):
        assert f"{required.MISSING} relationship_defaults.precision.{lever}.{key} " in said


@pytest.mark.parametrize("gone", ["relationship_defaults", "precision"])
def test_MUST_FAIL_a_bundle_without_the_block_is_refused_naming_every_setting_of_it(tmp_path, gone):
    doc = _load(FINANCIAL)
    settings = [(lever, key) for lever, block in _shared(doc).items() for key in block]
    del (doc if gone == "relationship_defaults" else doc["relationship_defaults"])[gone]
    if gone == "relationship_defaults":
        for spec in doc["relationships"].values():
            spec.pop("seat_choice", None)
    said = " ".join(required.problems(doc))
    for lever, key in settings:
        level = "relationships.offers" if (lever, key) in OWN else "relationship_defaults"
        assert f"{required.MISSING} {level}.precision.{lever}.{key} " in said


def test_the_fill_step_writes_a_missing_key_once_for_the_bundle():
    text = FINANCIAL.read_text(encoding="utf-8")
    line = "      refuse_cross_clause: true\n"
    assert text.count(line) == 1
    filled, done = fill.fill(text.replace(line, "", 1))
    assert done == [(("relationship_defaults", "precision", "licensing_cue", "refuse_cross_clause"), True)]
    assert yaml.safe_load(filled) == yaml.safe_load(text)


def test_the_fill_step_writes_every_setting_of_a_bundle_with_no_precision_block_its_lists_empty():
    doc = _load(ROOT / "examples" / "twowiki.yaml")
    del doc["relationship_defaults"]["precision"]
    filled, _done = fill.fill(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))
    levers = _shared(yaml.safe_load(filled))
    assert levers == {
        "generic_endpoint_sieve": {"generic_noun_lexicon": []},
        "licensing_cue": {"inversion_cues": [], "contrast_weight": 1.0, "weight": "refuse", "refuse_cross_clause": True,
                          "require_cue_in_clause": True, "clause_separators": [], "bare_and_is_a_boundary": False},
        "assertion": {"denial_words": [], "denial_weight": 1.0, "speculation_words": [], "speculation_weight": 1.0,
                      "marker_links": 1, "statement_links": 1},
        "citation_shape_sieve": {"reject_pattern": []}}
