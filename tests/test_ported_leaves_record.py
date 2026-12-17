"""`identity.provenance.ported_leaves`: the record's shape, which lint refuses (`conformance.ported_leaves_defects`)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.compiler.conformance import ported_leaves_defects  # noqa: E402

KW_LEAF = "ontology.PRODUCT.COMMERCIAL_OFFERING.keywords"
SRC = {"session": "example-session-1", "candidate": "v3-final", "sha": "f" * 64}


def test_the_record_validator_names_each_defect():
    assert ported_leaves_defects([]) and ported_leaves_defects("x")
    ok = [{"leaf": KW_LEAF, "from": dict(SRC)}]
    assert ported_leaves_defects(ok) == []
    assert ported_leaves_defects(ok + copy.deepcopy(ok))                       # listed twice
    assert ported_leaves_defects([{"leaf": "keywords", "from": dict(SRC)}])    # not a dotted path
    assert ported_leaves_defects([{"leaf": KW_LEAF, "from": dict(SRC), "extra": 1}])
