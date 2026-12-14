"""`relationships.<REL>.hierarchy` (schema v6.3.44; v2 round rule 7): the predicate states that one seat is the parent.

Decided 2026-10-20: "a hierarchy needs to be an explicit expression of a specific rel that is flagged as being a
hierarchy". The flag lives on the predicate in the domain bundle and is carried verbatim into the compiled artifact,
so code reads the declaration and never a type or predicate name (rule 7).

One reader for both gates (`conformance.py` at validate, `compile_v63.py` at compile), as `direction.py` is:

  * the shape: a mapping `{parent_seat: subject | object}`, nothing else;
  * the one structural refusal: a hierarchy on an UNDIRECTED predicate, which has no seat to name.

Below 6.3.44 `later_slots` owns the refusal of the key (declared_since 6.3.44). Refusals that would need a type or
predicate name in code (a PERSON or PRODUCT parent; `acquired` / `divested`) are not written: bootstrap review is
the protection there (CTO ruling on the blueprint re-plan, item 7).
"""
from __future__ import annotations

from . import direction as direction_mod
from . import model_labels as model_labels_mod

SLOT = "hierarchy"
SEATS = ("subject", "object")
V6344 = (6, 3, 44)
BAD_SHAPE = "validator.relationships.hierarchy.shape"
ON_UNDIRECTED = "validator.relationships.hierarchy.undirected"


def applies(doc: dict) -> bool:
    version = model_labels_mod._version(doc)
    return bool(version) and version >= V6344


def problems(doc: dict) -> list[str]:
    if not applies(doc):
        return []
    out: list[str] = []
    for rel, spec in model_labels_mod.relationships(doc):
        if SLOT not in spec:
            continue
        where = f"relationships.{rel}.{SLOT}"
        value = spec[SLOT]
        if not (isinstance(value, dict) and set(value) == {"parent_seat"} and value["parent_seat"] in SEATS):
            out.append(f"{BAD_SHAPE} {where} is {value!r}; the schema declares exactly "
                       f"{{parent_seat: {' | '.join(SEATS)}}} (v6.3.44, rule 7)")
            continue
        if direction_mod.effective(spec) == direction_mod.UNDIRECTED:
            out.append(f"{ON_UNDIRECTED} {where} is declared on an UNDIRECTED predicate: both orders are one "
                       "edge, so neither seat can be the parent. Remove it, or declare the predicate directed")
    return out


def compiled(doc: dict, spec: dict) -> dict | None:
    """The block carried into the artifact: verbatim when declared at >= 6.3.44, else None (absent)."""
    if not applies(doc) or not isinstance(spec.get(SLOT), dict):
        return None
    return {"parent_seat": spec[SLOT]["parent_seat"]}
