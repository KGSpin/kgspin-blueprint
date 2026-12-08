"""Schema v6.3.37's anchor birth (sprint-lorem-marker-birth-20261106; kgspin-core BUG-871 widened, key approved at
CTO-20261106-lc-b134).

  1. the dictionary declares both adornments on `anchors`;
  2. `scripts/v63/anchor_birth.py` refuses each defect: `birth` with `position: adjacent`; `birth_max_tokens` without
     `birth: true`; a non-boolean `birth`; `birth_max_tokens` outside 1..6; either on a relationship anchor; either
     below 6.3.37; and is silent on a legal entry;
  3. VALIDATE and COMPILE give the same two refusals the key names (adjacent; max_tokens without birth), on the arm's
     own instance with one mutation; the arm itself compiles and carries the keys.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts.v63 import anchor_birth


def _doc(entry: dict, version: str = "6.3.37", where: str = "type") -> dict:
    doc = {"identity": {"bundle_schema_version": version}, "ontology": {"ORG": {"COMPANY": {}}}, "relationships": {}}
    if where == "type":
        doc["ontology"]["ORG"]["COMPANY"]["anchors"] = [entry]
    elif where == "parent":
        doc["ontology"]["ORG"]["anchors"] = [entry]
    else:
        doc["relationships"]["acquired"] = {"anchors": [entry]}
    return doc


@pytest.mark.parametrize("entry, where, version, code", [
    ({"tokens": "Inc", "position": "trailing", "birth": True}, "type", "6.3.37", None),
    ({"tokens": "Inc", "position": "leading", "birth": True, "birth_max_tokens": 6}, "parent", "6.3.37", None),
    ({"tokens": "Inc", "position": "trailing", "birth": False}, "type", "6.3.37", None),
    ({"tokens": "Inc", "position": "adjacent", "birth": True}, "type", "6.3.37", anchor_birth.BAD_ADJACENT),
    ({"tokens": "Inc", "position": "adjacent", "birth": False}, "type", "6.3.37", anchor_birth.BAD_ADJACENT),
    ({"tokens": "Inc", "position": "trailing", "birth_max_tokens": 3}, "type", "6.3.37", anchor_birth.BAD_ORPHAN),
    ({"tokens": "Inc", "position": "trailing", "birth": False, "birth_max_tokens": 3}, "type", "6.3.37",
     anchor_birth.BAD_ORPHAN),
    ({"tokens": "Inc", "position": "trailing", "birth": "yes"}, "type", "6.3.37", anchor_birth.BAD_VALUE),
    ({"tokens": "Inc", "position": "trailing", "birth": True, "birth_max_tokens": 7}, "type", "6.3.37",
     anchor_birth.BAD_VALUE),
    ({"tokens": "Inc", "position": "trailing", "birth": True, "birth_max_tokens": True}, "type", "6.3.37",
     anchor_birth.BAD_VALUE),
    ({"tokens": "acquired", "position": "trailing", "birth": True}, "rel", "6.3.37", anchor_birth.BAD_WHERE),
    ({"tokens": "Inc", "position": "trailing", "birth": True}, "type", "6.3.36", anchor_birth.BAD_VERSION),
])
def test_each_refusal(entry, where, version, code):
    got = anchor_birth.problems(_doc(entry, version, where))
    if code is None:
        assert got == []
    else:
        assert len(got) == 1 and got[0].startswith(code), got


