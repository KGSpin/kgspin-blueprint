"""Schema v6.3.26's co-member cells — the refusals both gates share, and the retired invariant.

sprint-schema-v6326-co-member-pairs-flowast-repin-20261007 (CTO plan, EXECUTE; design of record
the CTO home's docs/roadmap/DESIGN-20261006-co-member-pairs-mention-list-id.md; kgspin-core ADR-113).

  relationships.<REL_NAME>.formation.co_member_pairs   a map DOMAIN_TYPE -> cross | refuse
                                                       (absent map / unlisted type = refuse)
  relationships.<REL_NAME>.formation.co_member_invariant   RR-4's STRUCTURAL `refuse`,
                                                       DEPRECATED in 6.3.26

ONE READER FOR BOTH GATES, in the form `model_labels` set: `Conformance` (validate) and
`compile_v63` (compile) ask this module, so an author is told one thing wherever they ask. The
three refusals are the ones kgspin-core makes at load (`flow/native_bundle.py::
_check_formation_map`, 43dc7208c), made here so no artifact exists that core cannot load:

  * a `co_member_pairs` that is not a mapping;
  * a key that is not a DECLARED DOMAIN TYPE of the instance — a spaCy parent included: the cell
    is read for the pair's SETTLED type, which is never a parent, so a parent key would decide
    no pair (core's own words: "ranges over nothing");
  * a value outside `cross | refuse` — exact words, no coercion: crossing ADDS edges, so a
    coerced `True` or `allow` would read as better recall.

Below 6.3.26 `co_member_pairs` does not exist: `later_slots` refuses it by name, so `problems`
returns nothing there.

THE RETIRED INVARIANT. 6.3.15-6.3.25 declared `co_member_invariant` as a `schema_default: refuse`
slot no instance could write (the conformance gate's error). The COMPILER never enforced that, so
an instance that wrote it compiled with the key carried verbatim — and core's closed formation
vocabulary refuses it at load from 43dc7208c. For an instance BELOW 6.3.26 the compile therefore
maps `refuse` to no key at all (`strip_invariant`: refuse is exactly what an absent
`co_member_pairs` means) and refuses any other value naming ADR-113 (`invariant_problems`). From
6.3.26 the key is DEPRECATED, and `scripts/v63/deprecations.py` refuses it at both gates like
every other retired key.
"""

from __future__ import annotations

from . import model_labels as model_labels_mod

SLOT = "co_member_pairs"
INVARIANT = "co_member_invariant"
VALUES = ("cross", "refuse")
#: The one value the retired invariant ever declared, and the behaviour an absent map has.
INVARIANT_VALUE = "refuse"
V6326 = (6, 3, 26)
ADR = ("kgspin-core ADR-113 (co-member pairs decided at the re_observe collapse; supersedes RR-4; "
       "CEO design DESIGN-20261006-co-member-pairs-mention-list-id)")

NOT_A_MAP = "validator.co_member_pairs.not_a_map"
UNDECLARED_TYPE = "validator.co_member_pairs.undeclared_type"
BAD_VALUE = "validator.co_member_pairs.value"
BAD_INVARIANT = "validator.co_member_invariant.value"


def _version(doc: dict) -> tuple[int, ...]:
    return model_labels_mod._version(doc)


def _formations(doc: dict):
    for name, spec in model_labels_mod.relationships(doc):
        formation = spec.get("formation")
        if isinstance(formation, dict):
            yield name, formation


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for `co_member_pairs`. Empty below 6.3.26 (`later_slots`
    owns that refusal) and on an instance that declares no cell."""
    cells = [(name, formation[SLOT]) for name, formation in _formations(doc) if SLOT in formation]
    if not cells or not _version(doc) or _version(doc) < V6326:
        return []
    declared = {name for _, name, _ in model_labels_mod.types(doc)}
    parents = {parent for parent, _, _ in model_labels_mod.types(doc)}
    out: list[str] = []
    for rel, cell in cells:
        where = f"relationships.{rel}.formation.{SLOT}"
        if not isinstance(cell, dict):
            out.append(f"{NOT_A_MAP} {where} is {cell!r}; the schema declares a map of DOMAIN_TYPE -> "
                       f"one of {list(VALUES)} (absent map or unlisted type = refuse)")
            continue
        for key, value in cell.items():
            if key not in declared:
                kind = ("a spaCy PARENT, not a domain type — the cell is read for the pair's settled "
                        "type, which is never a parent" if key in parents else
                        "not a domain type this instance declares")
                out.append(f"{UNDECLARED_TYPE} {where} names {key!r}, which is {kind}. Declared: "
                           f"{sorted(declared)}. A cell for it decides no pair, and kgspin-core "
                           "refuses it at load")
            if not (isinstance(value, str) and value in VALUES):
                out.append(f"{BAD_VALUE} {where}.{key} is {value!r}; the schema declares exactly "
                           f"{list(VALUES)}. Coercing it would cross or refuse a list the domain did "
                           "not choose, and crossing ADDS edges")
    return out


def invariant_problems(doc: dict) -> list[str]:
    """A `co_member_invariant` other than `refuse` on an instance BELOW 6.3.26 — refused at compile
    naming ADR-113. (From 6.3.26 the key is DEPRECATED and `deprecations` refuses any value.)"""
    version = _version(doc)
    if not version or version >= V6326:
        return []
    out = []
    for rel, formation in _formations(doc):
        if INVARIANT in formation and formation[INVARIANT] != INVARIANT_VALUE:
            out.append(
                f"{BAD_INVARIANT} relationships.{rel}.formation.{INVARIANT} is "
                f"{formation[INVARIANT]!r}. RR-4's invariant only ever meant `{INVARIANT_VALUE}`, and it is "
                f"superseded by {ADR}: a co-member pair is now decided per (relationship, entity type) by "
                f"`relationships.<REL>.formation.{SLOT}` (schema 6.3.26). Move the instance to 6.3.26 and "
                f"declare the cell there, measured; `{INVARIANT_VALUE}` is what an absent map already means")
    return out


def strip_invariant(doc: dict, formation: dict) -> dict:
    """`formation` without a `co_member_invariant: refuse` an instance below 6.3.26 carries.

    Returns `formation` itself (the same object) when there is nothing to strip, so a caller can
    tell "carried verbatim" by identity. The emptied block is KEPT, not dropped: the artifact is
    then exactly what the instance with the key deleted compiles to."""
    version = _version(doc)
    if (not isinstance(formation, dict) or formation.get(INVARIANT) != INVARIANT_VALUE
            or not version or version >= V6326):
        return formation
    return {k: v for k, v in formation.items() if k != INVARIANT}
