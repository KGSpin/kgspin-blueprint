"""A sensitivity stamp on a tree that carries no arm registry is refused by name, not crashed on.

The registry (`references/beds/sensitivity-arms.yaml`, read through `scripts/beds/`) is not part of the published
repository or the installed package. Before 0.2.0 the check imported it unconditionally, so a bundle carrying a fresh
sensitivity stamp failed with ModuleNotFoundError instead of a finding."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.v63 import surface

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.skipif((REPO / "scripts" / "beds" / "sensitivity_arms.py").is_file(),
                    reason="this tree carries an arm registry")
def test_a_stamp_without_a_registry_is_a_named_refusal() -> None:
    doc = {"identity": {"provenance": {"sensitivity": {"bed_id": "any", "arm_id": "any"}}}}
    defect = surface._unregistered_sensitivity(doc)
    assert defect.startswith(surface.SENSITIVITY_STAMP)
    assert "not part of this distribution" in defect
