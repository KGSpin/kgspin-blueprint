"""Schema v6.3.43: the composition row `relationship_typing_one_vote` confirmed by core (CTO-20261111-r30, r31), and
nine slots TUNABLE -> BOOTSTRAP_ONLY (CEO 2026-11-12, ledgers coreference-and-enumeration-bootstrap-only-20261112 and
switches-untunable-and-tuning-warnings-20261112; CTO-20261112-r48, r49), each keeping its failure_modes and read_events.

  1. the archive is the authored dictionary, byte for byte, and the authoring script reproduces it from v6.3.42;
  2. v6.3.43 parsed is v6.3.42 parsed with ONLY that row's status, confirmation and read_site moved, the two slots
     reclassified (surface, tuning keys dropped, surface_why prefixed with the ruling; failure_modes and
     read_events kept) and `schema_version`; every
     other composition row and every slot is v6.3.42's;
  3. the row is `confirmed`, names core's ref 219248a7e and carries core's read sites as `file:line`;
  4. the 6.3.43 entry-grammar export carries the confirmed row and is otherwise the 6.3.42 export (versions and
     digests aside), so the tuner's SDK spec stops marking R1 `(unconfirmed)` once it reads 6.3.43;
  5. the migration chain has a content-free 6.3.42 -> 6.3.43 step;
  6. MUST-FAIL: the guard refuses a render that moves anything else in the row.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
A43 = REPO / "references/schemas/v6.3.43.yaml"
ROW = "relationship_typing_one_vote"
R, F, T = ("relationships", "<REL_NAME>"), ("relationships", "<REL_NAME>", "formation"), ("ontology", "<SPACY_TYPE>",
                                                                                          "<DOMAIN_TYPE>")


def _row(doc: dict) -> dict:
    (row,) = [r for r in doc["composition_contract"]["rows"] if r["id"] == ROW]
    return row


def test_the_migration_chain_steps_6342_to_6343():
    from scripts.v63 import migration
    (step,) = [s for s in migration.VERSION_STEPS if (s.frm, s.to) == ("6.3.42", "6.3.43")]
    assert step.why.startswith("CONTENT-FREE")


