"""Schema v6.3.26 — `formation.co_member_pairs` (TUNABLE, per entity type) replaces RR-4's invariant; lorem v20;
flow-AST re-pinned to kgspin-core 43dc7208c.

sprint-schema-v6326-co-member-pairs-flowast-repin-20261007 (CTO plan, EXECUTE; design of record
the CTO home's docs/roadmap/DESIGN-20261006-co-member-pairs-mention-list-id.md; kgspin-core ADR-113).

  1. The dictionary: `co_member_pairs` TUNABLE `policy`, declared from 6.3.26, no `bootstrap:`;
     `co_member_invariant` gone from the body and DEPRECATED in `legacy_key_index`; the authored file reproduces
     from its script; the archive is its bytes; the surface export swaps exactly that one slot.
  2. MUST-FAILs (a)-(e), at compile, plus the same refusals at validate (`Conformance`), one text each.
  3. The migration step 6.3.25 -> 6.3.26 is registered and content-free.
  4. The bed: one field per cell of a declared map; declared-absent cells in the manifest of record; the
     builder's refusals; the compile's extra-entry exemption.
  5. lorem-v6.3.8-v20: the leaf diff against v19 is version + provenance only.
  6. The flow-AST pin and its one new edge.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import (bed_manifest, co_member, compile_v63, deprecations, dictionary,  # noqa: E402
                         later_slots, migration)
from scripts.v63.conformance import ERROR, Conformance  # noqa: E402

SCHEMAS = REPO / "references/schemas"
V6325, V6326 = SCHEMAS / "v6.3.25.yaml", SCHEMAS / "v6.3.26.yaml"
DOMAINS = REPO / "references/bundles/domains"
LOREM_19, LOREM_20 = DOMAINS / "lorem/lorem-v6.3.8-v19.yaml", DOMAINS / "lorem/lorem-v6.3.8-v20.yaml"


# -- 1. the dictionary -------------------------------------------------------------------------------------------


# -- 2. MUST-FAILs (a)-(e) ---------------------------------------------------------------------------------------


# -- 3. the migration step ---------------------------------------------------------------------------------------

def test_the_6325_to_6326_step_is_registered_and_names_the_deprecation():
    step = migration.step_to("6.3.26")
    assert (step.frm, step.to) == ("6.3.25", "6.3.26")
    assert "co_member_invariant" in step.why and "ADR-113" in step.ruling










# -- 6. the flow-AST ---------------------------------------------------------------------------------------------

#: the live state is `tests/test_flowast_repin_054fcfa.py`'s.


