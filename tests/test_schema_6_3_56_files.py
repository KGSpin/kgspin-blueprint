"""What schema 6.3.56 moves from 6.3.54, and the two files derived from it."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "references" / "schemas"

#: Every starting number 6.3.56 moves, as (6.3.54, 6.3.56).
MOVED = {
    ("evidence_family_defaults", "gliner", "value"): (0.7, 0.8),
    ("relationship_floor_defaults", "by_source", "model_proposal", "value"): (0.5, 0.4),
}


def _schema(version: str) -> dict:
    return yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8"))


def _json(name: str) -> dict:
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


def test_only_the_named_starting_numbers_of_6_3_54_move():
    old, new = _schema("6.3.54"), _schema("6.3.56")

    def at(node, path):
        for key in path:
            node = node[key]
        return node
    assert {path: (at(old, path), at(new, path)) for path in MOVED} == MOVED

    def starts(node, path=()):
        for key, child in node.items():
            if key == "bootstrap" and not isinstance(child, dict):
                yield path, child
            elif isinstance(child, dict):
                yield from starts(child, (*path, key))
    before, after = dict(starts(old)), dict(starts(new))
    # the settings of the name detector's old label mode went with it, and the flow names the relation model
    assert {p: v for p, v in before.items() if p in after and after[p] != v} == {}
    assert {p for p in before if p not in after} <= {("gliner_label_mode",)} | {("relation_model", k) for k in (
        "backend", "model", "revision")}


#: The record of a type's in-document name matching, and its override per genre.
SHARED_PRECISION = ["relationship_defaults/precision" + tail for tail in (
    "", "/generic_endpoint_sieve", "/generic_endpoint_sieve/enabled", "/generic_endpoint_sieve/generic_noun_lexicon",
    "/licensing_cue", *(f"/licensing_cue/{key}" for key in (
        "enabled", "cue_window_tokens", "inversion_cues", "weight", "refuse_cross_clause", "require_cue_in_clause",
        "clause_separators", "bare_and_is_a_boundary", "contrast_weight")),
    "/assertion", *(f"/assertion/{key}" for key in (
        "enabled", "denial_words", "denial_weight", "speculation_words", "speculation_weight", "marker_links",
        "statement_links")),
    "/citation_shape_sieve", "/citation_shape_sieve/enabled", "/citation_shape_sieve/reject_pattern")]
#: what a sentence says of its own statement, and what a contrast costs: new, and one relationship may write its own
OWN_PRECISION = {"relationships/<REL_NAME>/" + shared.removeprefix("relationship_defaults/") for shared in SHARED_PRECISION
                 if "/assertion" in shared or shared.endswith("/contrast_weight")}
#: a relationship's word list with a window of tokens, which the assertion block took the place of
GONE = {"relationships/<REL_NAME>/negation" + tail for tail in ("", "/position", "/window")}
NAME_MATCHING = {f"ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/{slot}{key}"
                 for slot in ("document_name_matching", "document_name_matching_by_genre/<GENRE_ID>")
                 for key in ("", "/key_steps", "/min_matched_tokens", "/min_full_words", "/naming")} | {
                     "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/document_name_matching_by_genre"}


#: the numbers an entry, or a type, writes for itself
ENTRY_NUMBERS = {
    "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/span_completion_max_extension_tokens",
    *(f"ontology/<SPACY_TYPE>/{own}{entry}" for own in ("", "<DOMAIN_TYPE>/")
      for entry in ("anchors/birth_max_tokens", "negation/window"))}

#: what says that a capitalised word is a name
CAPITALS = {
    *(f"ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/evidence_weights/{family}" for family in ("capitalization", "sentence_opening")),
    *(f"identity_resolution/{record}/{key}" for record in ("null_prior", "null_prior_by_genre/<GENRE_ID>") for key in (
        "midpoint", "signal_weights", *(f"signal_weights/{signal}" for signal in (
            "type_evidence", "name_case", "document_corroboration", "embedded_master"))))}


#: the switch of the list a cue heads
LIST_CLAIM = "relationships/<REL_NAME>/formation/list_unit_claim"

#: how each kind of token list is compared with the text, once per kind; a stoplist's three groups; and what a type
#: writes once for every entry of one of its lists
_TIERS = ("ontology/<SPACY_TYPE>", "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>")
_GROUPS = ("whole_surface", "compositional", "last_word")
ENTRY_LISTS = {
    "entry_matching", *(f"entry_matching/{line}" for line in (
        "type_anchors", "type_anchors/match", "type_anchors/case", "keywords", "keywords/match", "keywords/case",
        "stoplist", "stoplist/case", "suppress", "suppress/match", "suppress/case", "self_reference",
        "self_reference/case", "negation", "negation/position")),
    *(f"{tier}/{slot}" for tier in _TIERS for slot in (
        *(f"stoplist/{group}" for group in _GROUPS), "every_anchor", "every_anchor/position", "every_anchor/birth",
        "every_anchor/birth_max_tokens", "every_negation", "every_negation/window"))}
#: the token lists whose own row says something else now
LIST_ROWS = {"protagonist/self_reference", *(f"{tier}/stoplist" for tier in _TIERS)}


def test_the_surface_file_and_the_entry_grammar_carry_the_same_records():
    old, new = _json("v6.3.54.surface.json"), _json("v6.3.56.surface.json")
    assert {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)} == {
        "schema_version", "source", "slots", "stats", "surfaces", "tuning_modes", "experimental"}
    assert old["slots"].keys() - new["slots"].keys() == {
        "gliner_label_mode", "gliner_label_aliases", "ner_models/models", "relation_model/backend",
        "relation_model/model", "relation_model/revision", *GONE}
    assert new["slots"].keys() - old["slots"].keys() == {
        "ner_models/label_map", "tuned_with", "vocabulary/name_titles", "vocabulary/person_name_patterns",
        "vocabulary/initial_patterns", "vocabulary/family_name_position",
        "vocabulary/joined_initials_patterns", "vocabulary/generation_suffixes", *NAME_MATCHING, *SHARED_PRECISION, *ENTRY_NUMBERS,
        *CAPITALS, *OWN_PRECISION,
        *ENTRY_LISTS}
    # the two levels of the precision levers say the same of each field, but for where it is read
    for shared in SHARED_PRECISION:
        own = new["slots"]["relationships/<REL_NAME>/" + shared.removeprefix("relationship_defaults/")]
        assert {**own, "why": new["slots"][shared]["why"]} == new["slots"][shared]
    assert {**new["experimental"], "count": 0, "slots": []} == {**old["experimental"], "count": 0, "slots": []}
    assert set(new["experimental"]["slots"]) ^ set(old["experimental"]["slots"]) == {
        s for s in SHARED_PRECISION if new["slots"][s].get("experimental")}
    # what the models' labels mean is a bundle setting; which models run is the flow's
    block = {"ner_models", "ner_models/dependency_roles", "ner_models/merge", "relation_model"}
    assert {new["slots"][k]["surface"] for k in block} == {"BOOTSTRAP_ONLY", "TUNABLE"}
    moved = {k for k in new["slots"] if k in old["slots"] and old["slots"][k] != new["slots"][k]} - block - LIST_ROWS - {
        "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/evidence_weights", LIST_CLAIM}
    assert moved == {"agentic", "agentic/post_prompt", "agentic/pre_prompt",
                     "identity_resolution/null_prior",
                     "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/surface_policy",
                     "relationships/<REL_NAME>/formation/possessive_is_rel_marker",
                     "relationships/<REL_NAME>/precision/citation_shape_sieve/reject_pattern",
                     "relationships/<REL_NAME>/precision/licensing_cue/inversion_cues",
                     "relationships/<REL_NAME>/signal_strength"}
    # the engine reads the list switch now: the record names an event it writes, and the miss that the switch cures
    assert new["slots"][LIST_CLAIM] == {**old["slots"][LIST_CLAIM], "read_events": ["sibling_vote/list_unit_member"],
                                        "failure_modes": {"enable": ["FN-PRD-CONSTRUCTION"]}}
    # the codes of the capital's cell moved to its own row
    weights = "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/evidence_weights"
    said = dict(old["slots"][weights]["failure_modes"]["cells"])
    assert said.pop("capitalization.value") == {"raise": ["FN-MEN-MISSED"]}
    assert new["slots"][weights] == {**old["slots"][weights], "failure_modes": {"cells": said}}
    whys = ("why", "tuning_mode_why")
    assert all({**old["slots"][k], **{w: new["slots"][k][w] for w in whys if w in new["slots"][k]}} == new["slots"][k]
               for k in moved)
    old, new = _json("v6.3.54.entry-grammar.json"), _json("v6.3.56.entry-grammar.json")
    assert {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)} == {
        "schema_version", "provenance", "compositions", "slots", "entry_effects"}
    # one slot per list, a stoplist's three groups apart; each says what kind of list it is
    paths = {s["path"] for s in old["slots"]} - {"relationships.<REL_NAME>.negation"}
    for stoplist in [path for path in paths if path.endswith(".stoplist")]:
        paths = paths - {stoplist} | {f"{stoplist}.{group}" for group in _GROUPS}
    assert {s["path"] for s in new["slots"]} == paths
    allowed = _schema("6.3.56")["entry_adornments"]["sugars"]
    for slot in new["slots"]:
        for key in ("match", "case", "zero_determiner", "require_proper_modifier", "capture_patterns", "referent"):
            assert key not in allowed.get(slot["sugar"], {}), (slot["path"], key)
    changed = [(a, b) for a, b in zip(old["compositions"], new["compositions"], strict=True) if a != b]
    assert [a["id"] for a, _ in changed] == ["type_mass_vs_type_floor", "relation_evidence_vs_confidence_floor"]
    a, b = changed[0]
    assert b == {**a, "flow_inputs": [a["flow_inputs"][0], "policy.cut_name_master_min_families", *a["flow_inputs"][1:]]}
    a, b = changed[1]
    assert b == {**a, "comparison": a["comparison"].replace(
        "mass >= confidence_floor.mass (no epsilon)", "mass > confidence_floor.mass (strictly greater, no epsilon)")}
    for key, name in (("schema_sha256", "v6.3.56.yaml"), ("surface_export_sha256", "v6.3.56.surface.json")):
        assert new["provenance"][key] == hashlib.sha256((SCHEMAS / name).read_bytes()).hexdigest()
