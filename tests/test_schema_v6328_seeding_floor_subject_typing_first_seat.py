"""Schema v6.3.28 — `relationships.<REL>.seat_prior_seeding_floor.{subject,object}`, `…formation.subject_typing_by_role`,
`…reading_order_first_seat` (plan r3), and the enforced deprecation of `…symmetric`.

sprint-schema-6328-seeding-floor-and-subject-typing-by-role-20261013 (CTO plan r2 + r3, EXECUTE; CEO 2026-10-13).

  1. The dictionary: each new slot's surface, mode, declared_since, NO default; `symmetric` gone from the body and in
     `deprecated:`; the authored file reproduces from its script; the archive is its bytes; the census moves by exactly
     the declared slots.
  2. The refusals (MUST-FAIL) at both gates, one reader; the notes; below 6.3.28 refused by name; the carry.
  3. The migration step refuses a lone `symmetric` and strips a redundant one.
  4. The candidates: landed by the registered emitter, diff vs record = the declared hop, diff vs the 6.3.27 twin = the
     version only.
  5. lorem v23: every new lever at its absent-equivalent value, the floor not written, nothing else moved.
  6. The bed: `bed_manifest` lists the new fields and accepts a declared-absent floor seat; the authored rows reproduce,
     carry >= 5 per shape, and reuse no surface of the bed.
  7. A mutation control: with the reader neutered, the refusals vanish (the tests above can fail).
"""
from __future__ import annotations

import copy
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import (bed_manifest, compile_v63, deprecations, direction, later_slots, migration,  # noqa: E402
                         seeding_floor, subtype_prior)
from scripts.v63.conformance import ERROR, Conformance  # noqa: E402

SCHEMAS = REPO / "references/schemas"
V6327, V6328 = SCHEMAS / "v6.3.27.yaml", SCHEMAS / "v6.3.28.yaml"
DOMAINS = REPO / "references/bundles/domains"
FIN_29, FIN_30 = DOMAINS / "financial/financial-v6.3.29.yaml", DOMAINS / "financial/financial-v6.3.30.yaml"
TECH_9, TECH_10 = DOMAINS / "tech/tech-v6.3.22-v9.yaml", DOMAINS / "tech/tech-v6.3.22-v10.yaml"
LOREM_22, LOREM_23 = DOMAINS / "lorem/lorem-v6.3.8-v22.yaml", DOMAINS / "lorem/lorem-v6.3.8-v23.yaml"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _node(*path: str) -> dict:
    node = _load(V6328)
    for part in path:
        node = node[part]
    return node


# -- 1. the dictionary -----------------------------------------------------------------------------------------------


# -- 2. the refusals, the notes, the carry -------------------------------------------------------------------------


# -- 3. the migration step -------------------------------------------------------------------------------------------


def test_the_6327_to_6328_step_is_registered():
    assert any(s.frm == "6.3.27" and s.to == "6.3.28" for s in migration.VERSION_STEPS)


# -- 4. the candidates -----------------------------------------------------------------------------------------------








# -- 7. the mutation control -----------------------------------------------------------------------------------------
