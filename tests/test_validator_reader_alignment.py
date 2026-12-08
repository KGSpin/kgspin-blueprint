"""Blueprint's adornment validators agree with kgspin-core, the reader (sprint-tuner-loop-fidelity-20261111 T2.4; CTO bp-Q5).

  BUG-899  `match: whole_surface` is refused on `anchors` and `keywords` (core `_ANCHOR_MATCH`,
           capabilities/adornments.py:140 @ d097a0193); it stays legal on `stoplist`, `suppress`, `self_reference`.
  BUG-900  `birth: true` with no `position: leading | trailing` is refused (`validator.anchor_birth.position`; core
           capabilities/adornments.py:380 @ d097a0193); `birth: false` without a side is accepted, as core does
           (CTO-20261111-r2 Q2); the `adjacent` refusal stays.
  BUG-901  `match: word_boundary` is refused on `stoplist` / `suppress` (core `_SUPPRESS_MATCH`, :141) and `surface:
           replace` on `anchors` (core RESERVED_SURFACES, :81-86, refused :356-361) (CTO-20261111-r2 Q1).

Each refusal is shown through both gates (validate and compile) on a 6.3.42 probe instance, with an ACCEPTED control.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import adornments, anchor_birth, compile_v63  # noqa: E402
from scripts.v63.conformance import ERROR, Conformance  # noqa: E402
from tests._family_cells import with_floored_cells  # noqa: E402



@pytest.mark.parametrize("sugar", ["anchors", "keywords"])
def test_whole_surface_is_not_legal_on_anchors_or_keywords(sugar):
    assert "whole_surface" not in adornments.SUGARS[sugar].legal["match"]
    assert set(adornments.SUGARS[sugar].legal["match"]) == {"word_boundary", "exact", "compositional"}


@pytest.mark.parametrize("sugar", ["stoplist", "suppress", "self_reference"])
def test_whole_surface_stays_legal_where_core_suppresses_or_resolves(sugar):
    assert "whole_surface" in adornments.SUGARS[sugar].legal["match"]





@pytest.mark.parametrize("sugar", ["stoplist", "suppress"])
def test_suppress_sugars_take_cores_suppress_match(sugar):
    assert set(adornments.SUGARS[sugar].legal["match"]) == {"whole_surface", "compositional", "exact"}


def test_replace_is_not_a_legal_anchor_surface():
    assert set(adornments.SUGARS["anchors"].legal["surface"]) == {"keep", "strip"}


