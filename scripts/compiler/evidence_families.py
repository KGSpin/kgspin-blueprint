"""Core's evidence-family roster, as the frozen receipt `references/contracts/core-evidence-families.json` records it.

kgspin-core produces evidence under named FAMILIES, and `ontology.<parent>.<T>.evidence_weights.<family>` is the only
place a weight for one can live: core holds no number of its own. So the compile refuses an instance that omits a
family the receipt requires, by name, and refuses a relationship floor keyed by a source the receipt does not name.

The receipt is a checked-in copy of core's public export (`docs/contracts/core-evidence-families.json` in
kgspin-core). The compile reads the copy, never core, so what this package compiles does not depend on the engine
installed beside it; `tests/test_evidence_family_receipt_matches_core.py` checks that the copy still describes the
installed engine.
"""

from __future__ import annotations

import json
from pathlib import Path

#: The frozen receipt. Read by `compile`.
RECEIPT = Path(__file__).resolve().parents[2] / "references" / "contracts" / "core-evidence-families.json"


def relationship_source_names(receipt: dict) -> tuple[str, ...]:
    """Every rel-evidence SOURCE id the receipt declares, sorted.

    `()` when core has not exported the roster — which is NOT "no source names
    are legal". It is "this repo cannot say", and the caller owes a refusal
    rather than a pass; `compile._refuse_bad_relationship_floors` is the one
    that owes it. Kept apart from `family_names` for the reason the two rosters
    are kept apart in the receipt: they answer different questions and share one
    name.
    """
    return tuple(str(s.get("name")) for s in (receipt.get("relationship_sources") or ())
                 if isinstance(s, dict) and s.get("name"))


def family_names(receipt: dict) -> tuple[str, ...]:
    """Every family name the receipt declares, sorted — what core can produce or
    read a weight for. NOT the completeness set since core 48cf21c: that is
    `bootstrap_family_names`."""
    return tuple(str(f.get("name")) for f in (receipt.get("families") or ())
                 if isinstance(f, dict) and f.get("name"))


def bootstrap_family_names(receipt: dict) -> tuple[str, ...]:
    """The families a bootstrap EMITS and a v6.3.8+ compile REQUIRES, sorted.

    The receipt's `bootstrap_families` when it carries one. A receipt taken
    before core published that key carries none, and under the contract it was
    taken against every family was required — so absence reads as the whole
    roster. An AGENTIC family is therefore optional only on a receipt that says
    so, and a test can hold the older reading fixed by dropping the key.
    """
    if "bootstrap_families" in receipt:
        return tuple(sorted(str(n) for n in (receipt.get("bootstrap_families") or ())))
    return family_names(receipt)


def load(path: Path | str = RECEIPT) -> dict:
    """The frozen receipt, or `{}` when it has never been taken.

    `{}` rather than a raise: a repo that has not taken the receipt is reported
    by the gate that needs it, naming this command, and a second failure mode
    here would only make the first harder to read.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:                                  # pragma: no cover
        return {}
    return doc if isinstance(doc, dict) else {}
