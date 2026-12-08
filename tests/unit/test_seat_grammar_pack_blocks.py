"""CTO-20261118-b1 (CEO "A"): four en 7.0.0 blocks hold the parser and language facts kgspin-core's seat code
hard-codes - semantics.dependency_roles, semantics.clause_punctuation, semantics.word_order and
word_classes.possessive_clitics. Values EQUAL core's literals at the seat lane's head (99ba3e4f7), transcribed, not
reconciled; data only; carried into the compiled bundle as written; the pack is the clitics' source of record.
CTO-20261118-b3 adds the groups core's seat readers read and morphology.past_participle; b5 morphology.relative_pronoun."""
import ast
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.v63 import legal_form_packs as LFP  # noqa: E402
from scripts.v63 import pack_list  # noqa: E402


ROLES = {
    "subject": ["nsubj", "nsubjpass", "nsubj:pass"],
    "passive_subject": ["nsubjpass", "nsubj:pass"],
    "object": ["dobj", "obj"],
    "passive_agent": ["agent", "obl:agent"],
    "prepositional_object": ["pobj"],
    "preposition": ["prep"],
    "aside_seat_choice": ["appos", "acl", "relcl"],
    "aside_dependency_seating": ["appos", "acl", "relcl", "acl:relcl"],
    "aside": ["appos", "acl", "relcl", "acl:relcl"],
    "conjunct": ["conj"],
    "possessor": ["poss", "nmod:poss"],
    "copula_complement": ["attr"],
    "subject_seat": ["nsubj", "agent", "obl:agent"],
    "object_seat": ["nsubjpass", "nsubj:pass", "dobj", "obj", "pobj", "attr", "acl"],
    "auxiliary_passive": ["auxpass", "aux:pass"],
    "relative_clause": ["relcl", "acl:relcl"],
    "clausal_modifier": ["acl"],
    "inherits_subject": ["xcomp", "conj"],
    "apposition": ["appos"],
    "governor_climb": ["pobj", "prep", "dobj"],
    "name_part": ["compound", "flat", "flat:name", "amod", "nummod", "nmod"],
    "determiner": ["det"],
    "verb_tags": ["VERB"],
    "auxiliary_tags": ["AUX"],
    "pronoun_tags": ["PRON"],
    "adposition_tags": ["ADP"],
    "noun_tags": ["NOUN", "PROPN"],
}


def test_the_aside_union_is_the_union_of_both_readers():
    r = ROLES
    assert set(r["aside"]) == set(r["aside_seat_choice"]) | set(r["aside_dependency_seating"])
    assert set(r["aside_dependency_seating"]) - set(r["aside_seat_choice"]) == {"acl:relcl"}


def test_reader_refuses_malformed_blocks(tmp_path, monkeypatch):
    ok_morph = {"section": "morphology", "description": "d", "consumers": ["c"], "values": {"Tense": ["Past"]},
                "cites": {"Tense": "x"}}
    good = {"section": "semantics", "description": "d", "consumers": ["c"], "values": ["SVO"], "cites": {"SVO": "x"}}
    bad = [{**good, "section": "vocabulary"}, {**good, "description": ""}, {**good, "consumers": []},
           {**good, "values": []}, {**good, "values": ["SVO", "SVO"]}, {**good, "cites": {}},
           {**good, "cites": {"SVO": "x", "SOV": "y"}}, {**good, "values": {"a": [1]}, "cites": {"a": "x"}}]
    f = tmp_path / "s.yaml"
    monkeypatch.setattr(LFP, "SEAT_GRAMMAR_SOURCE", f)
    f.write_text(yaml.safe_dump({"source": "s", "design": "d", "blocks": {"word_order": good}}), encoding="utf-8")
    assert LFP.read_seat_grammar()["semantics"]["word_order"]["values"] == ["SVO"]
    f.write_text(yaml.safe_dump({"source": "s", "design": "d", "blocks": {"past_participle": ok_morph}}),
                 encoding="utf-8")
    assert LFP.read_seat_grammar()["morphology"]["past_participle"]["values"] == {"Tense": ["Past"]}
    for b in bad:
        f.write_text(yaml.safe_dump({"source": "s", "design": "d", "blocks": {"word_order": b}}), encoding="utf-8")
        with pytest.raises(LFP.PackError):
            LFP.read_seat_grammar()
