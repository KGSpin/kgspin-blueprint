"""PER-TYPE MAPS ON A RELATION — keyed only by the relation's declared seat types (BUG-529, BUG-530).

sprint-lorem-v22-prune-reauthor-20261008, plan item 1. CEO 2026-10-08 ~06:40: "to set floors for types you must
declare them; throwing at compile time and at extract is reasonable." Widened 08:40 (CTO addendum,
`v21-comember-offering-not-legal`): the invariant covers EVERY per-type map on a relation, and the compiler refuses
any compiled variant — a base instance or an `--arm-of` arm — that breaks it.

THE MAPS, AND THE SEAT SET EACH IS KEYED BY (core 5bdf58d30 is the reference):

  relationships.<R>.seats.<role>.confidence_floor   <role>_types
        core `flow/native_bundle.py::RelationshipView.seats` refuses it AT LOAD, lazily, on the first read of the
        seat ("A floor keyed by a type the seat cannot hold never applies …"). A run that never reads the seat
        exits 0, so an arm could compile, land and run green while being unloadable — the 24 BUG-529 arms.
  relationships.<R>.formation.co_member_pairs       subject_types ∩ object_types
        core reads the cell for the pair's SETTLED type, and only a type BOTH seats hold can be a same-type pair
        (`flow/spine_bindings.py`, the collapse: `seat_types = subject_types & object_types`;
        `execution/_co_member.py::decide` retracts it `outside_seat_types`). Core does not refuse the key at load —
        the cell is inert — so nothing but this check stops a lever that moves nothing (BUG-530: lorem v21's
        `competes_with.formation.co_member_pairs.COMMERCIAL_OFFERING`, seats [COMPANY]).

`PER_TYPE_MAPS` is the registry. A LATER schema that adds a `map DOMAIN_TYPE -> …` slot under `relationships`
must be classified here; `unregistered_relationship_maps` lists any the newest archived schema declares that this
registry does not, and a test keeps that list empty (a new map is refused coverage until someone names its seat
set, never silently unchecked).

The seat set is the predicate's LITERAL `subject_types` / `object_types` names, as core compares them (no parent
expansion). Each seat set is built ONCE per predicate, as a set, before its map cells are read (VP Eng r1:
no per-cell rescan).

ONE READER FOR BOTH GATES: `compile_v63` (compile, every variant) and `Conformance` (validate) ask `problems`.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from . import model_labels as model_labels_mod

#: (map kind, the path under `relationships.<R>` as a tuple, how its seat set is derived)
SEAT_FLOOR_SUBJECT = ("seats.subject.confidence_floor", ("seats", "subject", "confidence_floor"), "subject")
SEAT_FLOOR_OBJECT = ("seats.object.confidence_floor", ("seats", "object", "confidence_floor"), "object")
CO_MEMBER_PAIRS = ("formation.co_member_pairs", ("formation", "co_member_pairs"), "both")
PER_TYPE_MAPS = (SEAT_FLOOR_SUBJECT, SEAT_FLOOR_OBJECT, CO_MEMBER_PAIRS)

CODE = "validator.per_type_map.outside_seat_types"

#: core's own words for the floor (native_bundle.py, RelationshipView.seats), reused so both refusals read alike
CORE_WHY = ("A floor keyed by a type the seat cannot hold never applies, and it would read as a lever that "
            "moves nothing.")
CO_MEMBER_WHY = ("A co-member cell keyed by a type both seats cannot hold decides no pair: kgspin-core retracts "
                 "such a pair `outside_seat_types` — the cell scopes co-members, it never widens a seat — so it "
                 "would read as a lever that moves nothing.")


def _seat_set(spec: dict, rule: str) -> frozenset[str]:
    subject = {str(t) for t in (spec.get("subject_types") or ())}
    obj = {str(t) for t in (spec.get("object_types") or ())}
    if rule == "subject":
        return frozenset(subject)
    if rule == "object":
        return frozenset(obj)
    return frozenset(subject & obj)


def _cell_map(spec: dict, path: tuple[str, ...]):
    node = spec
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def cells(doc: dict):
    """Every per-type map cell of every relation: (relation, map kind, key, seat set, seat rule)."""
    for rel, spec in model_labels_mod.relationships(doc):
        seat_sets = {rule: _seat_set(spec, rule) for rule in ("subject", "object", "both")}
        for kind, path, rule in PER_TYPE_MAPS:
            cell_map = _cell_map(spec, path)
            if not isinstance(cell_map, dict):
                continue   # absent, or not a map: the slot's own validator (co_member, core) owns that refusal
            for key in cell_map:
                yield rel, kind, str(key), seat_sets[rule], rule


def problems(doc: dict) -> list[str]:
    """Every per-type map cell keyed outside its seat set, worded as core words the floor refusal."""
    out: list[str] = []
    for rel, kind, key, seats, rule in cells(doc):
        if key in seats:
            continue
        where = f"relationships.{rel}.{kind}.{key}"
        if rule == "both":
            fix = ("Key the map by a type in BOTH the predicate's `subject_types` and `object_types` in the domain "
                   "instance (or drop the cell) and recompile.")
            out.append(f"{CODE} {where}: {key!r} is not one of this predicate's seat types {sorted(seats)} "
                       f"(subject_types ∩ object_types). {CO_MEMBER_WHY} {fix}")
        else:
            out.append(f"{CODE} {where}: relationships.{rel}.seats.{rule}.confidence_floor must map this seat's own "
                       f"types {sorted(seats)} to a floor. {CORE_WHY} Key the map by the predicate's "
                       f"`{rule}_types` in the domain instance and recompile.")
    return out


def unregistered_relationship_maps(schema_path: Path | str) -> list[str]:
    """Schema slots under `relationships` whose value is a `map DOMAIN_TYPE -> …` that `PER_TYPE_MAPS` does not
    classify (dotted slot paths below `relationships.<REL_NAME>`)."""
    doc = yaml.safe_load(Path(schema_path).read_text(encoding="utf-8")) or {}
    rel = (doc.get("relationships") or {})
    rel = rel.get("<REL_NAME>") if isinstance(rel, dict) and "<REL_NAME>" in rel else rel
    known = {".".join(path) for _, path, _ in PER_TYPE_MAPS}
    found: list[str] = []

    def walk(node, path: tuple[str, ...]) -> None:
        if isinstance(node, list):   # a slot nested in a sequence (Eng Phase-3 MINOR): `<slot>[]`
            for v in node:
                walk(v, path[:-1] + (f"{path[-1]}[]",) if path else ())
            return
        if not isinstance(node, dict):
            return
        value = node.get("value")
        if isinstance(value, str) and value.strip().startswith("map DOMAIN_TYPE"):
            found.append(".".join(path))
        for k, v in node.items():
            if isinstance(v, (dict, list)):
                walk(v, path + (str(k),))
    walk(rel, ())
    return sorted(p for p in found if p not in known)
