"""The evidence-family receipt names the roster the installed kgspin-core declares.

`references/contracts/core-evidence-families.json` is a frozen copy of kgspin-core's public export
(`docs/contracts/core-evidence-families.json`), taken by `python3 -m scripts.v63.receive_evidence_families`.
The compile reads the copy, never core, so this test is the check that the copy still describes the engine
installed beside it: the family names, the bootstrap set, the detector families, the renamed families and the
relationship-evidence sources must equal what kgspin-core's authority modules declare.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

# The one skip this suite allows: the check needs the engine, and a checkout without kgspin-core installed has
# nothing to compare the receipt with.
core_families = pytest.importorskip(
    "kgspin_core.capabilities.evidence_families",
    reason="kgspin-core is not installed; the evidence-family receipt is checked against an installed engine")
core_sources = pytest.importorskip(
    "kgspin_core.capabilities.relationship_sources",
    reason="kgspin-core is not installed; the evidence-family receipt is checked against an installed engine")

RECEIPT = Path(__file__).resolve().parents[1] / "references" / "contracts" / "core-evidence-families.json"


def _receipt() -> dict:
    return json.loads(RECEIPT.read_text(encoding="utf-8"))


def test_the_family_roster_is_cores():
    assert [f["name"] for f in _receipt()["families"]] == sorted(core_families.family_ids())


def test_the_bootstrap_set_is_cores():
    assert _receipt()["bootstrap_families"] == sorted(core_families.bootstrap_family_ids())


def test_the_detector_families_are_cores():
    assert _receipt()["detector_families"] == sorted(core_families.DETECTOR_FAMILIES)


def test_the_renamed_families_are_cores():
    assert sorted(_receipt()["renamed"]) == sorted(core_families.RENAMED_FAMILIES)


def test_the_relationship_sources_are_cores():
    assert [s["name"] for s in _receipt()["relationship_sources"]] == sorted(core_sources.source_ids())


def test_the_receipt_names_a_public_core_export():
    """The receipt records the digest of the export it was taken from and the core commit; both are public."""
    doc = _receipt()
    assert doc["source_path"] == "docs/contracts/core-evidence-families.json"
    assert len(doc["source_sha256"]) == 64 and len(doc["core_sha"]) == 40
    assert doc["source_dirty_at_receipt"] is False
