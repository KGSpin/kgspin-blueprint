"""Schema v6.3.42's `list_vote` — the list expected-type vote's bundle-level levers, refused and filled in one place.

the list expected-type vote (2026-11-11).

  list_vote.min_margin   float in [0, 1) | {value: float in [0, 1), lineage?: bootstrap | universal_row | measured};
                         bootstrap {0.4, bootstrap}

ONE READER FOR BOTH GATES, in the form `embedded_master` set: `Conformance` (validate) and `compile` (compile)
ask this module, so an author is told one thing wherever they ask. From 6.3.42 it refuses
(`validator.list_vote.min_margin`) a cell that is not a number or `{value, lineage?}`, a value that is not a finite
number in [0, 1), a lineage outside `bootstrap | universal_row | measured`, and an unknown child of `list_vote`.

THE FILL (`compiled`). An instance that omits a child compiles WITH the child's `bootstrap:` as the dictionary at the
instance's own version states it — read, never written here — so every compiled bundle carries
`list_vote.min_margin = {value: 0.4, lineage: bootstrap}` unless it declares its own. The fill is at COMPILE and
never in a migration: writing a calibration cell into an instance is what a migration may never do.
"""

from __future__ import annotations

import math
from functools import lru_cache

from . import schema_floor
from . import loader
from . import model_labels as model_labels_mod

SLOT = "list_vote"
MIN_MARGIN = "min_margin"
#: The engine's lineage words (kgspin-core `algebra/calibration.py` LINEAGES). The lineage is optional, as the
#: engine's reader of this cell defaults it.
LINEAGES = ("bootstrap", "universal_row", "measured")
BAD_MIN_MARGIN = "validator.list_vote.min_margin"
BAD_CHILD = "validator.list_vote.unknown"
RULING = "list expected-type vote, 2026-11-11"



@lru_cache(maxsize=8)
def _declared(version: str) -> dict:
    """The archived dictionary's `list_vote` block at `version` ({} when there is none)."""
    path = schema_floor.archive_for(version)
    if not path.is_file():
        return {}
    block = (loader.parse(path.read_text(encoding="utf-8")) or {}).get(SLOT)
    return block if isinstance(block, dict) else {}


def children(version: str) -> dict[str, dict]:
    """child name -> its dictionary row, for every child the version declares under `list_vote`."""
    return {k: v for k, v in _declared(version).items() if isinstance(v, dict) and "surface" in v}


def _version_text(doc: dict) -> str:
    return ".".join(str(p) for p in model_labels_mod._version(doc))


def _cell_problem(cell: object, where: str) -> list[str]:
    if not isinstance(cell, dict):
        cell = {"value": cell}                              # a bare number is the cell's value, as the engine reads it
    if "value" not in cell or not set(cell) <= {"value", "lineage"}:
        return [f"{BAD_MIN_MARGIN} {where} is {cell!r}; the schema declares a number or a cell {{value, lineage?}}"]
    out: list[str] = []
    value = cell.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) \
            or not 0.0 <= float(value) < 1.0:
        out.append(f"{BAD_MIN_MARGIN} {where}.value is {value!r}; the schema declares a number in [0, 1)")
    if "lineage" in cell and cell.get("lineage") not in LINEAGES:
        out.append(f"{BAD_MIN_MARGIN} {where}.lineage is {cell.get('lineage')!r}; the schema declares "
                   f"{' | '.join(LINEAGES)}")
    return out


def problems(doc: dict) -> list[str]:
    """Every refusal of this instance's `list_vote`. Empty when the key is absent."""
    if not isinstance(doc, dict) or SLOT not in doc:
        return []
    block = doc[SLOT]
    if not isinstance(block, dict):
        return [f"{BAD_MIN_MARGIN} {SLOT} is {type(block).__name__}; the schema declares a map {{{MIN_MARGIN}}}"]
    known = children(_version_text(doc))
    out = [f"{BAD_CHILD} {SLOT}.{k} is not declared by schema {_version_text(doc)} (declared: {sorted(known)})"
           for k in sorted(block) if k not in known]
    if MIN_MARGIN in block:
        out.extend(_cell_problem(block[MIN_MARGIN], f"{SLOT}.{MIN_MARGIN}"))
    return out


def compiled(doc: dict) -> dict | None:
    """The `list_vote` key of the compiled artifact: the instance's cells verbatim, each omitted child filled at its
    dictionary `bootstrap:`."""
    declared = doc.get(SLOT) if isinstance(doc.get(SLOT), dict) else {}
    out: dict = {}
    for name, row in children(_version_text(doc)).items():
        if name in declared:
            out[name] = declared[name]
        elif isinstance(row.get("bootstrap"), dict):
            out[name] = dict(row["bootstrap"])
    return out or None
