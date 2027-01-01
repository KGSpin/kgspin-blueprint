"""What schema 6.3.57 moves from 6.3.54, and the two files derived from it."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "references" / "schemas"

#: Every starting number 6.3.57 moves, as (6.3.54, 6.3.57).
MOVED = {
    ("evidence_family_defaults", "gliner", "value"): (0.7, 0.8),
    ("relationship_floor_defaults", "by_source", "model_proposal", "value"): (0.5, 0.4),
}


def _schema(version: str) -> dict:
    return yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8"))


def _json(name: str) -> dict:
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


def test_only_the_named_starting_numbers_of_6_3_54_move():
    old, new = _schema("6.3.54"), _schema("6.3.57")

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


DEFAULTS, OWN = "relationship_defaults/precision", "relationships/<REL_NAME>/precision"
#: every setting of the four blocks, all of them bundle-wide; a relationship may write its own value of the ones in OWN_KEYS
KEYS = {"generic_endpoint_sieve": ("generic_noun_lexicon",),
        "licensing_cue": ("inversion_cues", "contrast_weight", "weight", "refuse_cross_clause", "require_cue_in_clause",
                          "clause_separators", "bare_and_is_a_boundary"),
        "assertion": ("denial_words", "denial_weight", "speculation_words", "speculation_weight", "marker_links",
                      "statement_links"),
        "citation_shape_sieve": ("reject_pattern",)}
OWN_KEYS = {"generic_endpoint_sieve": KEYS["generic_endpoint_sieve"],
            "licensing_cue": ("weight", "refuse_cross_clause", "require_cue_in_clause", "bare_and_is_a_boundary")}


def _tree(level: str, keys: dict) -> set[str]:
    return {level, *(f"{level}/{lever}" for lever in keys), *(f"{level}/{lever}/{key}" for lever in keys for key in keys[lever])}


SHARED_PRECISION, OWN_PRECISION = _tree(DEFAULTS, KEYS), _tree(OWN, OWN_KEYS)
#: what a relationship no longer writes: the switches, the window, and what is a fact of the language
OWN_GONE = {f"{OWN}/{gone}" for gone in (
    "generic_endpoint_sieve/enabled", "licensing_cue/enabled", "licensing_cue/cue_window_tokens", "licensing_cue/inversion_cues",
    "licensing_cue/clause_separators", "citation_shape_sieve", "citation_shape_sieve/enabled",
    "citation_shape_sieve/reject_pattern")}
#: a relationship's word list with a window of tokens, which the assertion block took the place of
GONE = {"relationships/<REL_NAME>/negation" + tail for tail in ("", "/position", "/window")}
#: The record of a type's in-document name matching, and its override per genre.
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
    old, new = _json("v6.3.54.surface.json"), _json("v6.3.57.surface.json")
    assert {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)} == {
        "schema_version", "source", "slots", "stats", "surfaces", "tuning_modes", "experimental", "retired"}
    # the old name of the licensing window went with the window
    assert [r["key"] for r in old["retired"] if r not in new["retired"]] == ["window_tokens"]
    assert old["slots"].keys() - new["slots"].keys() == {
        "gliner_label_mode", "gliner_label_aliases", "ner_models/models", "relation_model/backend",
        "relation_model/model", "relation_model/revision", *GONE, *OWN_GONE}
    assert new["slots"].keys() - old["slots"].keys() == {
        "ner_models/label_map", "tuned_with", "vocabulary/name_titles", "vocabulary/person_name_patterns",
        "vocabulary/initial_patterns", "vocabulary/family_name_position",
        "vocabulary/joined_initials_patterns", "vocabulary/generation_suffixes", *NAME_MATCHING, *SHARED_PRECISION, *ENTRY_NUMBERS,
        *CAPITALS,
        *ENTRY_LISTS}
    # a relationship writes the settings whose right value depends on what it means, and the two levels say the same of each
    assert {k for k in new["slots"] if k.startswith(OWN)} == OWN_PRECISION
    for own in OWN_PRECISION:
        shared = new["slots"][DEFAULTS + own.removeprefix(OWN)]
        said = ("why",) if "/" in own.removeprefix(OWN + "/") else ("why", "tuning_mode_why")   # a block names its own rows
        assert {**new["slots"][own], **{key: shared[key] for key in said}} == shared, own
    assert {**new["experimental"], "count": 0, "slots": []} == {**old["experimental"], "count": 0, "slots": []}
    assert set(new["experimental"]["slots"]) ^ set(old["experimental"]["slots"]) == {
        s for s in SHARED_PRECISION if new["slots"][s].get("experimental")} | {OWN + "/licensing_cue/clause_separators"}
    # what the models' labels mean is a bundle setting; which models run is the flow's
    block = {"ner_models", "ner_models/dependency_roles", "ner_models/merge", "relation_model"}
    assert {new["slots"][k]["surface"] for k in block} == {"BOOTSTRAP_ONLY", "TUNABLE"}
    # the sieve's block was a switch when it was written as one word, and the switch had a failure code
    sieve = f"{OWN}/generic_endpoint_sieve"
    assert old["slots"][sieve] == {**new["slots"][sieve], "failure_modes": {"set": ["FP-PRD-UNLICENSED"]},
                                   "tuning_mode_why": old["slots"][sieve]["tuning_mode_why"]}
    moved = {k for k in new["slots"] if k in old["slots"] and old["slots"][k] != new["slots"][k]} - block - LIST_ROWS - {
        "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/evidence_weights", LIST_CLAIM, sieve}
    assert moved == {"agentic", "agentic/post_prompt", "agentic/pre_prompt",
                     "identity_resolution/null_prior",
                     "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/surface_policy",
                     "relationships/<REL_NAME>/formation/possessive_is_rel_marker",
                     f"{OWN}/licensing_cue", "relationships/<REL_NAME>/signal_strength"}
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
    old, new = _json("v6.3.54.entry-grammar.json"), _json("v6.3.57.entry-grammar.json")
    assert {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)} == {
        "schema_version", "provenance", "compositions", "slots", "entry_effects"}
    # one slot per list, a stoplist's three groups apart; each says what kind of list it is
    paths = {s["path"] for s in old["slots"]} - {"relationships.<REL_NAME>.negation"}
    for stoplist in [path for path in paths if path.endswith(".stoplist")]:
        paths = paths - {stoplist} | {f"{stoplist}.{group}" for group in _GROUPS}
    assert {s["path"] for s in new["slots"]} == paths
    allowed = _schema("6.3.57")["entry_adornments"]["sugars"]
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
    for key, name in (("schema_sha256", "v6.3.57.yaml"), ("surface_export_sha256", "v6.3.57.surface.json")):
        assert new["provenance"][key] == hashlib.sha256((SCHEMAS / name).read_bytes()).hexdigest()


def test_every_setting_of_the_precision_blocks_is_always_required():
    schema, switches = _schema("6.3.57"), {"enabled", "cue_window_tokens"}
    for level, keys in ((schema["relationship_defaults"]["precision"], KEYS),
                        (schema["relationships"]["<REL_NAME>"]["precision"], OWN_KEYS)):
        assert {k for k in KEYS if k in level} == set(keys)
        for lever, names in keys.items():
            assert not switches & level[lever].keys() and set(names) <= level[lever].keys()
    # the starting value and the rule stand in one of the two rows, and the rule is never a condition
    for lever, names in KEYS.items():
        for key in names:
            rows = [r for r in (schema["relationship_defaults"]["precision"][lever][key],
                                schema["relationships"]["<REL_NAME>"]["precision"].get(lever, {}).get(key)) if r]
            assert [r["required"] for r in rows if "bootstrap" in r] == [True], (lever, key)
