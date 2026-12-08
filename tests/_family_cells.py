"""Floored evidence-family cells for in-test probes (CTO-20261119-b18).

Schema 6.3.31 floors the `embedded_master` family at `required_since: 6.3.31`. Since the receipt was retaken at core
e4d343d5, core lists that family in `bootstrap_families`, so the compile requires its cell of every instance at
6.3.31 or later. A probe a test builds from an older frozen instance and stamps at 6.3.31 or later has no such cell.
The migration steps are content-free by ruling, and the cell is content written by `bootstrap_edit`.

So this module writes that content and nothing else. For every family the receipt lists in `bootstrap_families`
whose floor (`required_since`) is at or below the probe's `bundle_schema_version`, it adds the cell
`{value, lineage: bootstrap}` at the schema's bootstrap default to each type's `evidence_weights`, where the cell is
absent. Today that is exactly `embedded_master`. The frozen instance, the compiler, the schema and the migrations
are untouched.
"""

from __future__ import annotations

from scripts.v63 import bind
from scripts.v63 import compile_v63
from scripts.v63 import receive_evidence_families as evidence_families


def _key(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in str(version).split(".") if p.isdigit())


def floored_families(receipt: dict | None = None) -> dict[str, str]:
    """Bootstrap families that carry a floor, mapped to it (core's receipt first, else the newest schema)."""
    receipt = evidence_families.load() if receipt is None else receipt
    out = {}
    for family in evidence_families.bootstrap_family_names(receipt):
        since = compile_v63._family_required_since(receipt, family)
        if since:
            out[family] = since
    return out


def required_families(version: str, receipt: dict | None = None) -> frozenset[str]:
    """The bootstrap families the compile requires of an instance at `version`."""
    receipt = evidence_families.load() if receipt is None else receipt
    floors = floored_families(receipt)
    return frozenset(f for f in evidence_families.bootstrap_family_names(receipt)
                     if _key(version) >= _key(floors.get(f, "0")))


def with_floored_cells(doc: dict, receipt: dict | None = None) -> dict:
    """Write, in place, each floored family's bootstrap cell the probe's version requires; return `doc`."""
    version = str((doc.get("identity") or {}).get("bundle_schema_version") or "")
    if not version:
        return doc
    floors = floored_families(receipt)
    due = [f for f, since in sorted(floors.items()) if _key(version) >= _key(since)]
    if not due:
        return doc
    defaults = bind.defaults_for(version)
    for body in (doc.get("ontology") or {}).values():
        for spec in body.values() if isinstance(body, dict) else ():
            weights = spec.get("evidence_weights") if isinstance(spec, dict) else None
            if not isinstance(weights, dict):
                continue
            for family in due:
                row = defaults[family]
                weights.setdefault(family, {"value": row["value"], "lineage": row["lineage"]})
    return doc
