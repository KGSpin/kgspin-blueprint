"""The entries of a bundle's token lists, and the block that says how they are compared (schema 6.3.56).

  1.  An entry writes only what its kind of list reads; `match`, `case` and a negation cue's `position` stand once, in
      `entry_matching`, and are refused on an entry, by the engine's own rule and in its words.
  2.  Every line of `entry_matching` holds a value the engine reads.
  3.  `every_anchor` and `every_negation` say a value once for the entries beside them: never in both places, never
      beside no entry; compiled, the value is on the entries.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kgspin_core.capabilities import adornments as core  # noqa: E402

from scripts.compiler import adornments, every_entry, required  # noqa: E402

BLOCK = {"type_anchors": {"match": "word_boundary", "case": "insensitive"},
         "keywords": {"match": "word_boundary", "case": "insensitive"}, "stoplist": {"case": "insensitive"},
         "suppress": {"match": "whole_surface", "case": "insensitive"}, "self_reference": {"case": "insensitive"},
         "negation": {"position": "preceding"}}


def _type(**lists):
    return {"entry_matching": BLOCK, "ontology": {"PRODUCT": {"OFFERING": lists}}}


def _relationship(**entry):
    return {"entry_matching": BLOCK, "relationships": {"offers": {"anchors": [{"tokens": "offers", **entry}]}}}


def _top(top, name, **entry):
    return {"entry_matching": BLOCK, top: {name: [{"tokens": "badge", **entry}]}}


@pytest.mark.parametrize("doc", [
    _type(anchors=["Kit", {"tokens": ["Suite"], "position": "trailing", "surface": "strip", "role": "delimiter"}],
          keywords=[{"tokens": "badge"}], negation=[{"tokens": "mock", "window": 2}],
          stoplist={"whole_surface": ["token"], "compositional": [], "last_word": [{"tokens": ["badge"]}]}),
    _relationship(bind={"subject": [], "object": ["appos_right"]}),
    _top("ontology", "suppress"), _top("protagonist", "self_reference")])
def test_an_entry_of_tokens_and_its_own_keys_is_taken(doc):
    assert adornments.problems(doc) == []


@pytest.mark.parametrize("doc, where, said", [
    (_type(anchors=[{"tokens": "Kit", "match": "word_boundary"}]), "OFFERING.anchors[0]", "entry_matching.type_anchors.match"),
    (_type(anchors=[{"tokens": "Kit", "case": "sensitive"}]), "OFFERING.anchors[0]", "entry_matching.type_anchors.case"),
    (_type(keywords=[{"tokens": "kit", "case": "sensitive"}]), "OFFERING.keywords[0]", "entry_matching.keywords.case"),
    (_type(stoplist={"last_word": [{"tokens": "badge", "case": "sensitive"}]}), "stoplist.last_word[0]",
     "entry_matching.stoplist.case"),
    (_type(negation=[{"tokens": "mock", "window": 2, "position": "preceding"}]), "OFFERING.negation[0]",
     "entry_matching.negation.position"),
    (_top("ontology", "suppress", match="whole_surface"), "ontology.suppress[0]", "entry_matching.suppress.match"),
    (_top("protagonist", "self_reference", case="sensitive"), "self_reference[0]", "entry_matching.self_reference.case"),
    # read by nothing
    (_type(anchors=[{"tokens": "Kit", "surface": "keep"}]), "OFFERING.anchors[0]", "keep"),
    (_type(keywords=[{"tokens": "kit", "require_proper_modifier": True}]), "keywords[0]", "require_proper_modifier"),
    (_type(keywords=[{"tokens": "kit", "capture_patterns": ["x"]}]), "keywords[0]", "capture_patterns"),
    (_type(stoplist={"whole_surface": [{"tokens": "kit", "match": "exact"}]}), "whole_surface[0]", "match"),
    (_type(stoplist={"whole_surface": [{"tokens": "kit", "zero_determiner": True}]}), "whole_surface[0]",
     "zero_determiner"),
    (_top("ontology", "suppress", use="suppress"), "ontology.suppress[0]", "use"),
    *((_top("protagonist", "self_reference", **{key: "x"}), "self_reference[0]", key)
      for key in ("match", "referent", "use")),
    *((_relationship(**{key: "x"}), "offers.anchors[0]", key)
      for key in ("match", "case", "position", "surface", "role", "birth"))])
def test_a_key_an_entry_may_not_write_is_refused_by_name(doc, where, said):
    got = adornments.problems(doc)
    assert len(got) == 1 and got[0].startswith(adornments.BAD_ENTRY) and where in got[0] and said in got[0], got


@pytest.mark.parametrize("kind, key", [(kind, key) for kind, keys in core.ENTRY_MATCHING.items() for key in keys])
def test_a_line_of_the_block_is_required_and_holds_a_value_the_engine_reads(kind, key):
    left_out = {**BLOCK, kind: {k: v for k, v in BLOCK[kind].items() if k != key}}
    doc = {"identity": {"bundle_schema_version": "6.3.56"}, "entry_matching": left_out}
    assert ("entry_matching", kind, key) in required.missing(doc)
    wrong = adornments.problems({"entry_matching": {**BLOCK, kind: {**BLOCK[kind], key: "sometimes"}}})
    assert len(wrong) == 1 and f"entry_matching.{kind}.{key} is 'sometimes'" in wrong[0], wrong


def test_positional_beside_a_last_word_list_is_refused():
    block = {**BLOCK, "stoplist": {"case": "positional"}}
    lists = {"whole_surface": ["token"], "compositional": [], "last_word": []}
    assert adornments.problems({**_type(stoplist=lists), "entry_matching": block}) == []
    got = adornments.problems({**_type(stoplist={**lists, "last_word": ["badge"]}), "entry_matching": block})
    assert len(got) == 1 and "last_word" in got[0], got


def test_a_value_said_once_is_on_every_entry_and_the_block_is_gone():
    doc = _type(anchors=["Kit", {"tokens": ["Suite"], "position": "trailing"}],
                every_anchor={"birth": False}, negation=[{"tokens": "mock"}], every_negation={"window": 4})
    assert every_entry.problems(doc) == []
    spec = every_entry.expanded(doc)["ontology"]["PRODUCT"]["OFFERING"]
    assert spec == {"anchors": [{"tokens": "Kit", "birth": False},
                                {"tokens": ["Suite"], "position": "trailing", "birth": False}],
                    "negation": [{"tokens": "mock", "window": 4}]}


@pytest.mark.parametrize("lists, code", [
    ({"anchors": [{"tokens": "Kit", "position": "leading"}], "every_anchor": {"position": "leading"}},
     every_entry.WRITTEN_TWICE),
    ({"negation": [{"tokens": "mock", "window": 2}], "every_negation": {"window": 3}}, every_entry.WRITTEN_TWICE),
    ({"anchors": [], "every_anchor": {"position": "leading"}}, every_entry.NO_ENTRY),
    ({"negation": ["mock"], "every_negation": {}}, every_entry.NO_ENTRY)])
def test_a_value_has_one_place(lists, code):
    got = every_entry.problems(_type(**lists))
    assert len(got) == 1 and got[0].startswith(code), got


def test_the_shipped_bundles_have_no_problem():
    for name in ("finance", "twowiki"):
        found = sorted((REPO / "examples").rglob(f"*{name}*.yaml"))
        for path in found:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            if isinstance(doc, dict) and "ontology" in doc:
                assert adornments.problems(doc) == [] and every_entry.problems(doc) == [], path
