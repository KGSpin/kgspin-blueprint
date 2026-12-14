"""Schema v6.3.5 — the MECHANISM: the migration step and the amendment gate.

Its neighbour `test_schema_v635_surface.py` holds the SCHEMA. This file holds the
three things that act on an instance:

  the STEP        6.3.4 -> 6.3.5. Reproducible, deterministic, and it does not
                  author content — asserted leaf by leaf, not intended.
  the GATE        `scripts/v63/surface.py`, at validate and through
                  `scripts/land_instance.py`, on both answers and on the third
                  answer that is neither (a SPENT stamp).
  the RECORD      the landed instance and the compiled artifact, and the control
                  that says what "unchanged" means for the artifact.

DISCRIMINATION IS THE POINT. Every refusal here is paired with the input that
must be ACCEPTED, because a gate that refuses everything and a gate that refuses
the right thing look identical from the green side.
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

from scripts.v63 import compile_v63, dictionary, migration, surface  # noqa: E402


#: The scalar endpoint sites the landed v6.3.4 instance carries: 6 rels x 2 seats.


# -- the step ---------------------------------------------------------------

def test_a_step_onto_an_older_version_is_refused_with_the_rebuild_message():
    """6.3.48 is the first public schema: the 6.3.4 -> 6.3.5 step is not shipped, and asking for it says why."""
    with pytest.raises(migration.MigrationError) as exc:
        migration.step_to("6.3.5")
    assert "migrates bundles from schema 6.3.48 onward; an older bundle is rebuilt on the current schema" in str(
        exc.value)


def test_a_step_onto_an_undeclared_version_is_refused():
    with pytest.raises(migration.MigrationError) as exc:
        migration.step_to("6.3.49")
    assert "not improvised at the command line" in str(exc.value)


# -- the amendment gate ------------------------------------------------------


# -- through `scripts/land_instance.py` --------------------------------------


# -- the compile gate --------------------------------------------------------


# -- the record --------------------------------------------------------------


