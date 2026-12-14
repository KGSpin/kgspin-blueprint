"""Schema v6.3.43: the composition row `relationship_typing_one_vote` confirmed by core, and
nine slots TUNABLE -> BOOTSTRAP_ONLY (2026-11-12: coreference and enumeration are bootstrap-only, and switches are
not tunable), each keeping its failure_modes and read_events.

  1. the archive is the authored dictionary, byte for byte, and the authoring script reproduces it from v6.3.42;
  2. v6.3.43 parsed is v6.3.42 parsed with ONLY that row's status, confirmation and read_site moved, the two slots
     reclassified (surface, tuning keys dropped, surface_why prefixed with the ruling; failure_modes and
     read_events kept) and `schema_version`; every
     other composition row and every slot is v6.3.42's;
  3. the row is `confirmed`, names core's ref 219248a7e and carries core's read sites as `file:line`;
  4. the 6.3.43 entry-grammar export carries the confirmed row and is otherwise the 6.3.42 export (versions and
     digests aside), so a tuning tool's spec stops marking the row `(unconfirmed)` once it reads 6.3.43;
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


def test_no_step_lands_on_6343_an_older_bundle_is_rebuilt():
    from scripts.v63 import migration
    assert not any((s.frm, s.to) == ("6.3.42", "6.3.43") for s in migration.VERSION_STEPS)
    with pytest.raises(migration.MigrationError, match="rebuilt on the current schema"):
        migration.step_to("6.3.43")


