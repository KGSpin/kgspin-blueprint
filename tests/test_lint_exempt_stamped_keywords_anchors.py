"""The PORTED single-authority lint exemptions (CTO ruling 2026-10-19, tech-v6.3.22-v14 promotion, option 2, on the
2026-09-25 stoplist precedent): keywords may repeat tokens of `category_heads` and anchors may repeat tokens of
`list_delimiters` ONLY for a leaf the instance lists in a well-formed `identity.provenance.ported_leaves` record, on a
stamped instance. Every other leaf, every pairing across blocks, and a stamped instance without the record keep the
lint (the 2026-09-25 MUST_FAIL arm is unchanged)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63.conformance import Conformance, ported_leaves_defects  # noqa: E402

KW_LEAF = "ontology.PRODUCT.COMMERCIAL_OFFERING.keywords"
SRC = {"session": "retune-tech-20261015", "candidate": "v3-final", "sha": "f" * 64}


def test_the_record_validator_names_each_defect():
    assert ported_leaves_defects([]) and ported_leaves_defects("x")
    ok = [{"leaf": KW_LEAF, "from": dict(SRC)}]
    assert ported_leaves_defects(ok) == []
    assert ported_leaves_defects(ok + copy.deepcopy(ok))                       # listed twice
    assert ported_leaves_defects([{"leaf": "keywords", "from": dict(SRC)}])    # not a dotted path
    assert ported_leaves_defects([{"leaf": KW_LEAF, "from": dict(SRC), "extra": 1}])
