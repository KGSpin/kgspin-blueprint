"""A predicate's direction: the refusals both gates share, and the form the compiled bundle carries.

  relationships.<REL_NAME>.direction   enum directed | undirected, BOOTSTRAP_ONLY, required on every predicate

ONE READER FOR BOTH GATES: `Conformance` (lint) and `compile` ask this module, so an author is told one thing
wherever they ask. Refused:

  * a `direction` outside `directed | undirected` (an undirected predicate is written once in canonical order by
    core, so a coerced value would change which edges exist);
  * a predicate with no `direction`;
  * `protagonist_role` on an undirected predicate (a lever that moves nothing: an undirected edge has no side for
    the protagonist to take).

The compiled bundle also carries `symmetric` beside `direction` (true exactly when the predicate is undirected),
because the engine still reads that key in places. An instance may not write `symmetric`: the schema does not
declare it, so both gates refuse it as an undeclared key.
"""

from __future__ import annotations

from . import model_labels as model_labels_mod

SLOT = "direction"
VALUES = ("directed", "undirected")
UNDIRECTED = "undirected"
ROLE = "protagonist_role"
#: the value that says the main entity fills no seat
NO_ROLE = "none"

BAD_VALUE = "validator.direction.value"
MISSING = "validator.direction.missing"
ROLE_ON_UNDIRECTED = "validator.protagonist_role.undirected"


def effective(spec: dict) -> str | None:
    """The predicate's direction when it declares a legal one, else None."""
    value = spec.get(SLOT)
    return value if isinstance(value, str) and value in VALUES else None


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for `direction` and `protagonist_role`."""
    out: list[str] = []
    for rel, spec in model_labels_mod.relationships(doc):
        where = f"relationships.{rel}"
        if SLOT not in spec:
            out.append(f"{MISSING} {where} declares no `{SLOT}`. Every predicate states whether it is "
                       f"{' or '.join(VALUES)} by definition (compile refuses it absent)")
        elif effective(spec) is None:
            out.append(f"{BAD_VALUE} {where}.{SLOT} is {spec.get(SLOT)!r}; the schema declares exactly "
                       f"{list(VALUES)}. An undirected predicate is written ONCE in "
                       "canonical order, so a coerced value would change which edges exist")
        if effective(spec) == UNDIRECTED and spec.get(ROLE) not in (None, NO_ROLE):
            out.append(f"{ROLE_ON_UNDIRECTED} {where}.{ROLE} is {spec.get(ROLE)!r} on an UNDIRECTED "
                       f"predicate: both orders are one edge, so there is no side for the protagonist "
                       f"to take and the lever moves nothing. Write {NO_ROLE!r}")
    return out


def compiled(spec: dict) -> tuple[str | None, bool]:
    """`(direction, symmetric)` as the compiled bundle carries them: the declared direction, and `symmetric` derived
    from it."""
    direction = effective(spec)
    return direction, direction == UNDIRECTED
