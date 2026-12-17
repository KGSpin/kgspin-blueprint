"""Schema v6.3.26's co-member cells — the refusals both gates share.

  relationships.<REL_NAME>.formation.co_member_pairs   a map DOMAIN_TYPE -> cross | refuse
                                                       (absent map / unlisted type = refuse)

ONE READER FOR BOTH GATES, in the form `model_labels` set: `Conformance` (validate) and
`compile` (compile) ask this module, so an author is told one thing wherever they ask. The
three refusals are the ones kgspin-core makes at load (`flow/native_bundle.py::
_check_formation_map`, 43dc7208c), made here so no artifact exists that core cannot load:

  * a `co_member_pairs` that is not a mapping;
  * a key that is not a DECLARED DOMAIN TYPE of the instance — a spaCy parent included: the cell
    is read for the pair's SETTLED type, which is never a parent, so a parent key would decide
    no pair (core's own words: "ranges over nothing");
  * a value outside `cross | refuse` — exact words, no coercion: crossing ADDS edges, so a
    coerced `True` or `allow` would read as better recall.

The retired `co_member_invariant` is not declared, so both gates refuse it as an undeclared key.
"""

from __future__ import annotations

from . import model_labels as model_labels_mod

SLOT = "co_member_pairs"
VALUES = ("cross", "refuse")

NOT_A_MAP = "validator.co_member_pairs.not_a_map"
UNDECLARED_TYPE = "validator.co_member_pairs.undeclared_type"
BAD_VALUE = "validator.co_member_pairs.value"


def _formations(doc: dict):
    for name, spec in model_labels_mod.relationships(doc):
        formation = spec.get("formation")
        if isinstance(formation, dict):
            yield name, formation


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for `co_member_pairs`. Empty on an instance that declares no cell."""
    cells = [(name, formation[SLOT]) for name, formation in _formations(doc) if SLOT in formation]
    if not cells:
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
