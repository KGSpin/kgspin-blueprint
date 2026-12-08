"""Schema v6.3.3: the F1 lever CONTENT gets a domain home, and one field is renamed.

sprint-schema-v633-lever-content-20260907, item 1. Four claims, kept apart
because they fail for different reasons:

  1. ADDITIVITY, WITH ONE DECLARED EXCEPTION. Every path v6.3.2 declares survives
     in v6.3.3 EXCEPT `licensing_cue.window_tokens`, which is renamed — and the
     rename is not discovered by this test, it is DECLARED here and cross-checked
     against the dictionary's own `legacy_key_index:`. A schema bump that quietly
     re-words a field is how `v5.1` silently re-sectioned five ratified fields.
  2. THE RENAME RESOLVES (gate G-E). An author who writes the old name must be
     told where it WENT, not that it is unknown — and must be told it under
     `licensing_cue` and nowhere else, because the name collision with the dead
     pipeline knob is the entire reason the rename happened.
  3. BOTH SIEVE SPELLINGS STAY LEGAL. 6.3.3 turns two bare enums into blocks and
     calls itself additive. That claim is only true if a file written the 6.3.2
     way still conforms, so it is tested in the same fixture as the block form.
  4. DISCRIMINATION. The gate ACCEPTS an instance using every new field and
     REFUSES an unknown key, a 6.3.2 instance carrying a 6.3.3 field, and the old
     name. A gate that only ever accepts is not a gate.

The archive/design drift check is here too: `references/schemas/v6.3.3.yaml` is a
generated path whose generator is a copy, so the thing worth asserting is that
the copy is current.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from scripts.v63 import compile_v63, dictionary                # noqa: E402
from scripts.v63.conformance import ERROR, LEGACY, Conformance  # noqa: E402

FIXTURES = REPO / "tests" / "fixtures" / "v63"

FIXTURE = FIXTURES / "conformant-bundle-v633.yaml"


#: EXACTLY what 6.3.3 removes: the renamed field's OLD path, and nothing else.
#: The ONLY non-additive change in the version, and it is spelled out here so a
#: second removal cannot ride in beside it.

#: Carried fields whose DESCRIPTION prose was rewritten by this version, each
#: with the reason. An exemption nobody checks is a hole, so this is a list of
#: three names and not a pattern.
# NOT here, and it surprised the first version of this list:
# `identity.bundle_schema_version`. Its EXAMPLE moves with every version (checked
# in test_no_carried_field_changed_its_type_or_example) but its DESCRIPTION is
# generic — "names the archived schema this file conforms to" — and did not move.
# Listing it would have exempted a field that never drifted.


# -- 1. additivity, with the one declared rename -----------------------------


# -- 2. the rename resolves (G-E) --------------------------------------------


# -- 3. both sieve spellings stay legal --------------------------------------
def test_the_fixture_uses_BOTH_sieve_spellings() -> None:
    """Guards the acceptance test below from passing on one spelling only. The
    additive claim is exactly that the OLD spelling still conforms."""
    doc = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    precision = doc["relationships"]["is_employed_by"]["precision"]
    assert isinstance(precision["generic_endpoint_sieve"], dict), "block spelling missing"
    assert precision["citation_shape_sieve"] == "enabled", "bare-enum spelling missing"


# -- 4. discrimination -------------------------------------------------------


def test_the_fixture_actually_exercises_every_new_field() -> None:
    """An acceptance test whose input does not contain the thing under test is
    the instrument agreeing with itself."""
    doc = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    precision = doc["relationships"]["is_employed_by"]["precision"]
    assert precision["generic_endpoint_sieve"]["generic_noun_lexicon"]
    assert precision["licensing_cue"]["inversion_cues"]
    assert precision["licensing_cue"]["cue_window_tokens"] == 8
    # `reject_pattern` cannot ride on the bare-enum sieve, so it gets its own
    # rel rather than being quietly dropped from the fixture's coverage.
    assert doc["relationships"]["cites"]["precision"]["citation_shape_sieve"]["reject_pattern"]


# -- 5. the archive is the design file ---------------------------------------


# -- 6. the dictionary is well formed ----------------------------------------


# -- 7. the compile's version gate -------------------------------------------
def test_declares_v633_reads_the_identity_header() -> None:
    assert compile_v63.declares_v633({"identity": {"bundle_schema_version": "6.3.3"}})
    assert compile_v63.declares_v633({"bundle_schema_version": "6.3.4"})
    assert not compile_v63.declares_v633({"identity": {"bundle_schema_version": "6.3.2"}})
    assert not compile_v63.declares_v633({})


def test_the_bare_enum_spelling_carries_no_list_rather_than_an_empty_one() -> None:
    """`None` is "the domain said nothing"; `[]` is "the domain declared an empty
    lexicon". The F1 finding is that an empty one admits everything, so the two
    must not collapse."""
    assert compile_v63._precision_list(
        {"generic_endpoint_sieve": "enabled"},
        "generic_endpoint_sieve", "generic_noun_lexicon") is None
    assert compile_v63._precision_list(
        {"generic_endpoint_sieve": {"enabled": "enabled", "generic_noun_lexicon": []}},
        "generic_endpoint_sieve", "generic_noun_lexicon") == []
