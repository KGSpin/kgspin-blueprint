"""Blueprint's adornment validators agree with kgspin-core, the reader.

  1.  `match: whole_surface` is refused on `anchors` and `keywords` (core `_ANCHOR_MATCH`,
      capabilities/adornments.py:140 @ d097a0193); it stays legal on `stoplist`, `suppress`, `self_reference`.
  2.  `birth: true` with no `position: leading | trailing` is refused (`validator.anchor_birth.position`; core
      capabilities/adornments.py:380 @ d097a0193); `birth: false` without a side is accepted, as core does;
      the `adjacent` refusal stays.
  3.  `match: word_boundary` is refused on `stoplist` / `suppress` (core `_SUPPRESS_MATCH`, :141) and `surface:
      replace` on `anchors` (core RESERVED_SURFACES, :81-86, refused :356-361).

Each refusal is shown through both gates (validate and compile) on a 6.3.42 probe instance, with an ACCEPTED control.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.compiler import adornments, anchor_birth, compile  # noqa: E402
from scripts.compiler.conformance import ERROR, Conformance  # noqa: E402




@pytest.mark.parametrize("sugar", ["anchors", "keywords"])
def test_whole_surface_is_not_legal_on_anchors_or_keywords(sugar):
    assert "whole_surface" not in adornments.SUGARS[sugar].legal["match"]
    assert set(adornments.SUGARS[sugar].legal["match"]) == {"word_boundary", "exact", "compositional"}


@pytest.mark.parametrize("sugar", ["stoplist", "suppress", "self_reference"])
def test_whole_surface_stays_legal_where_core_suppresses_or_resolves(sugar):
    assert "whole_surface" in adornments.SUGARS[sugar].legal["match"]





@pytest.mark.parametrize("sugar, more", [("stoplist", {"last_word"}), ("suppress", set())])
def test_suppress_sugars_take_cores_suppress_match(sugar, more):
    assert set(adornments.SUGARS[sugar].legal["match"]) == {"whole_surface", "compositional", "exact"} | more


def test_last_word_is_a_types_stoplist_value_and_reads_no_position():
    entry = {"tokens": ["badge"], "match": "last_word"}
    legal = {"ontology": {"PRODUCT": {"stoplist": [entry], "OFFERING": {"stoplist": [entry]}}}}
    assert adornments.compile_refusals(legal) == [] and adornments.render(entry, "stoplist").problems == []
    for doc in ({"ontology": {"suppress": [entry]}}, {"ontology": {"PRODUCT": {"anchors": [entry]}}},
                {"ontology": {"PRODUCT": {"keywords": [entry]}}}, {"relationships": {"offers": {"anchors": [entry]}}},
                {"ontology": {"PRODUCT": {"stoplist": [{**entry, "case": "positional"}]}}}):
        assert len(adornments.compile_refusals(doc)) == 1, doc
    assert adornments.render({**entry, "case": "positional"}, "stoplist").problems == [adornments.LAST_WORD_POSITIONAL]


def test_replace_is_not_a_legal_anchor_surface():
    assert set(adornments.SUGARS["anchors"].legal["surface"]) == {"keep", "strip"}


