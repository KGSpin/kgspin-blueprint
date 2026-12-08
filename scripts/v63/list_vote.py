"""Schema v6.3.42's `list_vote` — the list expected-type vote's bundle-level levers, refused and filled in one place.

the list expected-type vote (2026-11-11).

  list_vote.min_margin   {value: float in [0, 1), lineage: bootstrap | measured}; bootstrap {0.4, bootstrap}

ONE READER FOR BOTH GATES, in the form `embedded_master` set: `Conformance` (validate) and `compile_v63` (compile)
ask this module, so an author is told one thing wherever they ask. From 6.3.42 it refuses
(`validator.list_vote.min_margin`) a cell that is not `{value, lineage}`, a value that is not a finite number in
[0, 1), a lineage outside `bootstrap | measured`, and an unknown child of `list_vote`. Below 6.3.42 the key does not
exist: `later_slots` refuses it by name (`declared_since`), and `problems` returns nothing there.

THE FILL (`compiled`). An instance at 6.3.42 or above that omits a child compiles WITH the child's `bootstrap:` as
the archived dictionary at the instance's own version states it — read, never written here — so every bundle of
record compiled at 6.3.42 carries `list_vote.min_margin = {value: 0.4, lineage: bootstrap}`. Below 6.3.42 nothing
is filled and nothing is carried, so every landed artifact compiles to the bytes it compiled to before. The fill is
at COMPILE and never in a migration: writing a calibration cell into an instance is what a migration may never do
(RCA 2026-08-10).
"""

from __future__ import annotations

import math
from functools import lru_cache

import yaml

from . import deprecations
from . import model_labels as model_labels_mod

SLOT = "list_vote"
MIN_MARGIN = "min_margin"
V6342 = (6, 3, 42)
LINEAGES = ("bootstrap", "measured")
BAD_MIN_MARGIN = "validator.list_vote.min_margin"
BAD_CHILD = "validator.list_vote.unknown"
RULING = "list expected-type vote, 2026-11-11"


def _version(doc: dict) -> tuple[int, ...]:
    return model_labels_mod._version(doc)


def applies(doc: dict) -> bool:
    version = _version(doc)
    return bool(version) and version >= V6342


@lru_cache(maxsize=8)
def _declared(version: str) -> dict:
    """The archived dictionary's `list_vote` block at `version` ({} when there is none)."""
    path = deprecations.archive_for(version)
    if not path.is_file():
        return {}
    block = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get(SLOT)
    return block if isinstance(block, dict) else {}


def children(version: str) -> dict[str, dict]:
    """child name -> its dictionary row, for every child the version declares under `list_vote`."""
    return {k: v for k, v in _declared(version).items() if isinstance(v, dict) and "surface" in v}


def _version_text(doc: dict) -> str:
    return ".".join(str(p) for p in _version(doc))


def _cell_problem(cell: object, where: str) -> list[str]:
    if not isinstance(cell, dict) or set(cell) != {"value", "lineage"}:
        return [f"{BAD_MIN_MARGIN} {where} is {cell!r}; the schema declares a cell {{value, lineage}}"]
    out: list[str] = []
    value = cell.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) \
            or not 0.0 <= float(value) < 1.0:
        out.append(f"{BAD_MIN_MARGIN} {where}.value is {value!r}; the schema declares a number in [0, 1)")
    if cell.get("lineage") not in LINEAGES:
        out.append(f"{BAD_MIN_MARGIN} {where}.lineage is {cell.get('lineage')!r}; the schema declares "
                   f"{' | '.join(LINEAGES)}")
    return out


def problems(doc: dict) -> list[str]:
    """Every refusal of this instance's `list_vote`. Empty below 6.3.42 and when the key is absent."""
    if not isinstance(doc, dict) or SLOT not in doc or not applies(doc):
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
    dictionary `bootstrap:`. None below 6.3.42 (the artifact carries no `list_vote`)."""
    if not applies(doc):
        return None
    declared = doc.get(SLOT) if isinstance(doc.get(SLOT), dict) else {}
    out: dict = {}
    for name, row in children(_version_text(doc)).items():
        if name in declared:
            out[name] = declared[name]
        elif isinstance(row.get("bootstrap"), dict):
            out[name] = dict(row["bootstrap"])
    return out or None
