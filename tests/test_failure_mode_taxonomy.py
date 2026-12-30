"""The failure codes the schema cites are the ones `references/common/failure-mode-taxonomy-v3.yaml` defines.

The schema's `failure_modes` name, per tunable field, the failure codes the field is a remedy for. The codes are
defined in the taxonomy file; these tests hold the two together and check the file's own shape.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "references" / "common" / "failure-mode-taxonomy-v3.yaml"
CITING = (ROOT / "references" / "schemas" / "v6.3.55.yaml", ROOT / "references" / "schemas" / "v6.3.55.surface.json")
#: a failure code: direction, stage, name (`FN-MEN-MISSED`)
CODE = re.compile(r"\bF[NP]-[A-Z]{3}-[A-Z]+\b")
REQUIRED = {"id", "stage", "direction", "definition", "not"}


def _doc() -> dict:
    return yaml.safe_load(TAXONOMY.read_text(encoding="utf-8"))


def _cited() -> set[str]:
    return {c for path in CITING for c in CODE.findall(path.read_text(encoding="utf-8"))}


def test_every_cited_failure_code_is_defined():
    defined = {m["id"] for m in _doc()["modes"]}
    cited = _cited()
    assert cited, "the code pattern found no failure code in the schema"
    assert not cited - defined, f"cited but not defined: {sorted(cited - defined)}"


def test_the_taxonomy_parses_and_every_mode_is_well_formed():
    doc = _doc()
    assert doc["name"] == "failure-mode-taxonomy" and doc["version"] == 3 and doc["schema_version"] == 1
    stages = set(doc["stages"])
    ids = [m["id"] for m in doc["modes"]]
    assert len(ids) == len(set(ids)), "a failure code is defined twice"
    for mode in doc["modes"]:
        assert REQUIRED <= set(mode), f"{mode.get('id')}: missing {sorted(REQUIRED - set(mode))}"
        assert mode["stage"] in stages, f"{mode['id']}: unknown stage {mode['stage']!r}"
        assert mode["direction"] in ("FN", "FP"), f"{mode['id']}: direction {mode['direction']!r}"
        assert mode["id"] == f"{mode['direction']}-{mode['stage']}-{mode['id'].split('-', 2)[2]}"
        assert CODE.fullmatch(mode["id"]), mode["id"]
        assert isinstance(mode.get("fixable_in_bundle", True), bool)
        assert isinstance(mode.get("phenomena", []), list)
        assert str(mode["definition"]).strip()
        assert mode["phenomena"], f"{mode['id']}: no phenomena"


def test_every_code_a_not_pointer_names_is_defined():
    defined = {m["id"] for m in _doc()["modes"]}
    for mode in _doc()["modes"]:
        named = set(CODE.findall(str(mode["not"])))
        assert named <= defined, f"{mode['id']}: `not:` names undefined {sorted(named - defined)}"


#: The settings whose raise, added entry or switched-on check HOLDS MORE BACK, so that it cures a false fact and the
#: opposite edit a missing one. Every other setting lets more through when it is raised, added to or switched on.
#: ``slot`` or ``slot:cell``. ``tail_common_penalty`` is not one: it multiplies the vote, so raised it takes less off.
_REL = "relationships/<REL_NAME>"
_TYPE = "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>"
_PRECISION = (f"{_REL}/precision", "relationship_defaults/precision")
HOLDS_BACK = {
    "identity_resolution/null_prior/arm",
    "identity_resolution/null_prior/weight:value",
    "identity_resolution/null_prior_by_genre/<GENRE_ID>/weight:value",
    "list_vote/min_margin:value",
    f"{_TYPE}/confidence_floor",
    f"{_TYPE}/evidence_weights/model_label_drop/<LABEL>",
    f"{_TYPE}/negation",
    f"{_TYPE}/negation/window",
    *(f"{tier}/stoplist/{group}" for tier in ("ontology/<SPACY_TYPE>", _TYPE)
      for group in ("whole_surface", "compositional", "last_word")),
    f"{_TYPE}/every_negation/window", "ontology/<SPACY_TYPE>/every_negation/window",
    "ontology/<SPACY_TYPE>/negation",
    "ontology/<SPACY_TYPE>/negation/window",
    "ontology/suppress",
    "relation_model/entity_threshold:value",
    "relation_model/relation_threshold:value",
    *{f"{_REL}/confidence_floor:{s}"
      for s in ("agentic_proposal", "anchor", "construction", "cue_claim", "mass", "model_proposal")},
    f"{_REL}/contradictors",
    f"{_REL}/cues/threshold",
    f"{_REL}/excludes",
    f"{_REL}/formation/clause_licence_weight",
    f"{_REL}/formation/subject_gate",
    *{f"{p}/{s}" for p in _PRECISION
      for s in ("citation_shape_sieve/enabled", "generic_endpoint_sieve/enabled",
                "generic_endpoint_sieve/generic_noun_lexicon")},
    *{f"{p}/licensing_cue/{s}" for p in _PRECISION
      for s in ("bare_and_is_a_boundary", "clause_separators", "cue_window_tokens", "contrast_weight", "enabled",
                "inversion_cues", "refuse_cross_clause", "require_cue_in_clause", "weight")},
    *{f"{p}/assertion/{s}" for p in _PRECISION
      for s in ("denial_weight", "denial_words", "enabled", "marker_links", "speculation_weight", "speculation_words",
                "statement_links")},
    *{f"{_REL}/seat_prior_seeding_floor/{s}" for s in ("object", "subject")},
    *{f"{_REL}/seats/{s}/confidence_floor:<DOMAIN_TYPE>" for s in ("object", "subject")},
    *{f"{_REL}/seats/{s}/dominance_ratio" for s in ("object", "subject")},
}
#: Settings that choose between two readings: the right one winning also removes the wrong one.
CHOOSES = {f"{_TYPE}/evidence_weights:role.value", f"{_TYPE}/evidence_weights:type_signature.value",
           f"{_REL}/formation/object_typing_by_role", f"{_REL}/formation/possessive_is_rel_marker"}
#: Two mentions of one referent left apart: a link that is missing, though the output has one referent too many.
MISSING_LINK = "FP-REF-SPLIT"
UP, DOWN = ("raise", "add", "enable"), ("lower", "remove", "disable")


def _edits():
    """``(setting, edit, codes)`` for every edit with a direction; ``set`` has none."""
    import json

    for slot, rec in json.loads(CITING[1].read_text(encoding="utf-8"))["slots"].items():
        modes = dict(rec.get("failure_modes") or {})
        cells = modes.pop("cells", {})
        for name, by_edit in [(slot, modes), *((f"{slot}:{c}", m) for c, m in cells.items())]:
            yield from ((name, edit, codes) for edit, codes in by_edit.items() if edit != "set")


def test_an_edit_that_lets_more_through_cures_a_missing_fact_and_one_that_holds_back_a_false_one():
    seen, wrong = set(), []
    for name, edit, codes in _edits():
        assert edit in UP + DOWN, f"{name}: unknown edit {edit!r}"
        seen.add(name)
        cures = "FP" if (name in HOLDS_BACK) == (edit in UP) else "FN"
        if name not in CHOOSES and {"FN" if c == MISSING_LINK else c[:2] for c in codes} != {cures}:
            wrong.append(f"{name}.{edit}: {codes}, should name {cures} codes")
    assert not wrong, "\n".join(wrong)
    assert not (HOLDS_BACK | CHOOSES) - seen, "a setting listed here has no failure code with a direction"


def test_the_schema_and_its_surface_file_state_the_same_failure_codes():
    """Per field path: the YAML nests a field under its path, the surface file lists it by path."""
    import json

    def walk(node, path):
        if isinstance(node, dict):
            if path and "surface" in node and node.get("failure_modes"):
                yield "/".join(path), node["failure_modes"]
            for key, value in node.items():
                yield from walk(value, [*path, str(key)])

    schema = dict(walk(yaml.safe_load(CITING[0].read_text(encoding="utf-8")), []))
    slots = json.loads(CITING[1].read_text(encoding="utf-8"))["slots"]
    listed = {k: v["failure_modes"] for k, v in slots.items() if v.get("failure_modes")}
    assert schema == listed


#: sha256 of the modes as data (canonical JSON: sorted keys, no spaces, UTF-8). Every edit to a mode's id, order,
#: stage, direction, phenomena, definition, `not`, `note` or `fixable_in_bundle` moves it; comments do not.
MODES_SHA256 = "1d536698e5d1f38567d81bd0184f4ad8f600571378d8a61ebc6d6680ef13004d"


def test_the_modes_are_pinned_as_data():
    import hashlib
    import json

    modes = json.dumps(_doc()["modes"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert len(_doc()["modes"]) == 44
    assert hashlib.sha256(modes.encode("utf-8")).hexdigest() == MODES_SHA256, (
        "a mode changed: a changed definition is a new taxonomy version, and the pin moves with it")
