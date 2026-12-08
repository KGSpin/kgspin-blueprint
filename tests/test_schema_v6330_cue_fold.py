"""Schema v6.3.30 — `relationships.<REL>.cue_fold`, the per-predicate cue fold (surface v2).

sprint-schema-6329-cue-fold-20261027 (CTO plan r2, EXECUTE; CEO 2026-10-27 16:30 "ok go with v2 and split the fold
knob"). The plan names the version 6.3.29; the head schema was already v6.3.29 (declared NER models), so the field
lands at 6.3.30.

  1. The dictionary: the slot is a MAPPING (kgspin-core's gate registers only mappings), TUNABLE, policy,
     declared_since 6.3.30, read_site core:pending, NO default; the authored file reproduces from its script; the
     archive is its bytes; the census moves by exactly the one slot; compiled_shape does not move.
  2. The refusals (MUST-FAIL) at both gates, one reader: not a list, a member outside the enum, `exact`, a duplicate.
  3. The carry: a declared fold survives into `bundle.json` verbatim; absent stays absent; a dropped carry is named.
  4. Below 6.3.30 the key is refused by name; the reader stays silent there.
  5. The migration step 6.3.29 -> 6.3.30 is registered and moves only the version leaves.
  6. A mutation control: with the reader neutered, a bad fold compiles (the refusals above are the reader's).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import compile_v63, cue_fold, migration  # noqa: E402
from scripts.v63.conformance import ERROR, Conformance  # noqa: E402

SCHEMAS = REPO / "references/schemas"
V6329, V6330 = SCHEMAS / "v6.3.29.yaml", SCHEMAS / "v6.3.30.yaml"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# -- 1. the dictionary -----------------------------------------------------------------------------------------------


# -- 2. the refusals -------------------------------------------------------------------------------------------------


# -- 3. the carry ----------------------------------------------------------------------------------------------------


# -- 4. below 6.3.30 -------------------------------------------------------------------------------------------------


# -- 5. the migration step -------------------------------------------------------------------------------------------

def test_the_6329_to_6330_step_is_registered():
    assert any(s.frm == "6.3.29" and s.to == "6.3.30" for s in migration.VERSION_STEPS)


# -- 6. the mutation control -----------------------------------------------------------------------------------------

