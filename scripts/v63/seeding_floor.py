"""Schema v6.3.28's three relationship levers — the refusals both gates share.

sprint-schema-6328-seeding-floor-and-subject-typing-by-role-20261013 (CTO plan r2 + r3, EXECUTE;
CEO 2026-10-13).

  relationships.<REL_NAME>.seat_prior_seeding_floor.{subject,object}   float >= 0 per seat, no upper
        bound, each optional; compared against SUMMED AGREEING mass (each family's strongest vote,
        mass-only excluded, summed over agreeing families — it can exceed 1; CTO 2026-10-13);
        absent = today's guard (any positive mass), 0.0 = cast onto every candidate in scope, cast
        when `mass >= floor`
  relationships.<REL_NAME>.formation.subject_typing_by_role            enum enabled | disabled;
        absent = the BUG-489 subject arm does not run
  relationships.<REL_NAME>.reading_order_first_seat                    enum subject | object;
        absent = subject (today's reading-order fallback); IGNORED on an undirected predicate and
        inert where the seat types differ

ONE READER FOR BOTH GATES, in the form `co_member` set: `Conformance` (validate) and `compile_v63`
(compile) ask this module, so an author is told one thing wherever they ask. Refused from 6.3.28:

  * a floor that is not a mapping, or an EMPTY one (a lever that moves nothing — the BUG-529
    family), or one keyed by anything but `subject` / `object`;
  * a floor value that is not a finite number >= 0 — a boolean is not a number (`True >= 0.5` would
    read as a floor of 1.0), NaN is not a number in any interval, and an infinite floor is refused
    because the compiled bundle is JSON, which has no infinity (it would also move nothing a
    floor above every reachable mass does not). There is NO upper bound;
  * a `subject_typing_by_role` outside `enabled | disabled` (kgspin-core refuses it at load,
    `execution/_native_formation.py`) — exact words, no coercion: the arm ADDS edges;
  * a `reading_order_first_seat` outside `subject | object`.

WARNED, not refused (`notes`): a `reading_order_first_seat` on an undirected predicate, or on one
whose subject and object types differ. The plan r3 rationale says the field is IGNORED there — the
direction is not contradicted, it is decided by something else — so the instance is legal and the
author is told the value moves nothing.

Below 6.3.28 none of the three exists: `later_slots` refuses each by name (`declared_since`), and
`problems` returns nothing there — every landed instance compiles to the bytes it compiled to before.
"""

from __future__ import annotations

import math

from . import model_labels as model_labels_mod

FLOOR = "seat_prior_seeding_floor"
SEATS = ("subject", "object")
SUBJECT_ARM = "subject_typing_by_role"
ARM_VALUES = ("enabled", "disabled")
FIRST_SEAT = "reading_order_first_seat"
FIRST_SEAT_VALUES = ("subject", "object")
V6328 = (6, 3, 28)
RULING = "CEO 2026-10-13; CTO plan r2/r3 sprint-schema-6328-seeding-floor-and-subject-typing-by-role-20261013"

NOT_A_MAP = "validator.seat_prior_seeding_floor.not_a_map"
EMPTY = "validator.seat_prior_seeding_floor.empty"
BAD_SEAT = "validator.seat_prior_seeding_floor.seat"
BAD_FLOOR = "validator.seat_prior_seeding_floor.value"
BAD_ARM = "validator.subject_typing_by_role.value"
BAD_FIRST_SEAT = "validator.reading_order_first_seat.value"
FIRST_SEAT_IGNORED = "compile.reading_order_first_seat.ignored"


def _version(doc: dict) -> tuple[int, ...]:
    return model_labels_mod._version(doc)


def _is_number(value: object) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and not (isinstance(value, float) and math.isnan(value)))


def _floor_problems(rel: str, floor: object) -> list[str]:
    where = f"relationships.{rel}.{FLOOR}"
    if not isinstance(floor, dict):
        return [f"{NOT_A_MAP} {where} is {floor!r}; the schema declares a map with the optional keys "
                f"{list(SEATS)}, each a finite number >= 0 (the scalar form was withdrawn at plan r2)"]
    if not floor:
        return [f"{EMPTY} {where} is empty: it moves no seat (absent already means today's guard). "
                "Write the seat(s) the floor is for, or delete the block"]
    out = []
    for seat, value in floor.items():
        if seat not in SEATS:
            out.append(f"{BAD_SEAT} {where} names {seat!r}; the keys are exactly {list(SEATS)} "
                       "(one floor per seat of the predicate)")
            continue
        if not _is_number(value) or not math.isfinite(float(value)) or float(value) < 0.0:
            out.append(f"{BAD_FLOOR} {where}.{seat} is {value!r}; the schema declares a finite number "
                       ">= 0, no upper bound — summed agreeing mass can exceed 1 (0.0 = cast onto every "
                       "candidate in scope; absent = any positive mass). A boolean is not a number")
    return out


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for the three 6.3.28 levers. Empty below 6.3.28."""
    version = _version(doc)
    if not version or version < V6328:
        return []
    out: list[str] = []
    for rel, spec in model_labels_mod.relationships(doc):
        if FLOOR in spec:
            out.extend(_floor_problems(rel, spec[FLOOR]))
        formation = spec.get("formation")
        if isinstance(formation, dict) and SUBJECT_ARM in formation:
            value = formation[SUBJECT_ARM]
            if not (isinstance(value, str) and value in ARM_VALUES):
                out.append(f"{BAD_ARM} relationships.{rel}.formation.{SUBJECT_ARM} is {value!r}; the "
                           f"schema declares exactly {list(ARM_VALUES)} (absent = the arm does not run). "
                           "kgspin-core refuses any other value at load")
        if FIRST_SEAT in spec:
            value = spec[FIRST_SEAT]
            if not (isinstance(value, str) and value in FIRST_SEAT_VALUES):
                out.append(f"{BAD_FIRST_SEAT} relationships.{rel}.{FIRST_SEAT} is {value!r}; the schema "
                           f"declares exactly {list(FIRST_SEAT_VALUES)} (absent = subject)")
    return out


def notes(doc: dict) -> list[str]:
    """The compile's notices for a `reading_order_first_seat` the engine ignores (not refusals)."""
    version = _version(doc)
    if not version or version < V6328:
        return []
    out = []
    for rel, spec in model_labels_mod.relationships(doc):
        value = spec.get(FIRST_SEAT)
        if value not in FIRST_SEAT_VALUES:
            continue
        if spec.get("direction") == "undirected":
            out.append(f"{FIRST_SEAT_IGNORED} relationships.{rel}.{FIRST_SEAT} = {value!r} is IGNORED: "
                       "the predicate is undirected, so there is no seat to choose")
        elif sorted(spec.get("subject_types") or []) != sorted(spec.get("object_types") or []):
            out.append(f"{FIRST_SEAT_IGNORED} relationships.{rel}.{FIRST_SEAT} = {value!r} is inert: the "
                       "subject and object types differ, so the types decide direction and the "
                       "reading-order fallback never runs")
    return out
