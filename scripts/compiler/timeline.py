"""`relationships.<REL>.timeline` (schema v6.3.51, EXPERIMENTAL): what a statement of the relationship says over time.

  timeline: {family: <name>, marks: state | start | end}

`family` names what the relationship speaks of; relationships that speak of the same thing name the same family.
`marks` says what stating the relationship means: the thing holds (`state`), begins (`start`) or ends (`end`). A
consumer that keeps every statement (a graph store) reads the block from the compiled bundle to work out what holds
now between two entities. Extraction reads neither key.

ABSENT = not declared: no value is filled in, here or in the compiled bundle, and nothing is inferred from the
relationship's name. A consumer keeps the statements of such a relationship and reports their current state as unknown.

One reader for both gates (`conformance.py` at validate, `compile.py` at compile), as `hierarchy.py` is. What a
declaration can show to be a mistake is refused (`problems`); what only looks like one is a warning (`notes`). The
members of a family must run in the same direction: their subjects play one part and their objects the other. The
declared direction, seat types and hierarchy show some opposite pairs and are checked; two relationships with the
same types on both seats can still run opposite ways, which stays the author's to check.
"""
from __future__ import annotations

import re

from . import direction as direction_mod
from . import hierarchy as hierarchy_mod
from . import model_labels as model_labels_mod

SLOT = "timeline"
FAMILY, MARKS = "family", "marks"
STATE, START, END = MARK_VALUES = ("state", "start", "end")
BAD_SHAPE = "validator.relationships.timeline.shape"
BAD_FAMILY = "validator.relationships.timeline.family"
BAD_MARKS = "validator.relationships.timeline.marks"
TAKEN_NAME = "validator.relationships.timeline.family_is_a_relationship"
ONLY_END = "validator.relationships.timeline.only_end"
MIXED_DIRECTION = "validator.relationships.timeline.mixed_direction"
OPPOSITE = "validator.relationships.timeline.opposite_directions"
NO_SHARED_PAIR = "validator.relationships.timeline.no_shared_pair"
CHECK_DIRECTION = "validator.relationships.timeline.check_direction"

_NAME = re.compile(r"[a-z][a-z0-9_]*")


def _block_problems(rel: str, value: object) -> list[str]:
    where = f"relationships.{rel}.{SLOT}"
    if not (isinstance(value, dict) and set(value) == {FAMILY, MARKS}):
        return [(f"{BAD_SHAPE} {where} is {value!r}; the schema declares exactly {{{FAMILY}: <name>, {MARKS}: "
                 f"{' | '.join(MARK_VALUES)}}}, both keys. Leave the whole block out when either is not clear")]
    out = []
    if not (isinstance(value[FAMILY], str) and _NAME.fullmatch(value[FAMILY])):
        out.append(f"{BAD_FAMILY} {where}.{FAMILY} is {value[FAMILY]!r}; a family is a name in lowercase letters, "
                   "digits and underscores, starting with a letter (`position`)")
    if not (isinstance(value[MARKS], str) and value[MARKS] in MARK_VALUES):
        out.append(f"{BAD_MARKS} {where}.{MARKS} is {value[MARKS]!r}; the schema declares exactly "
                   f"{' | '.join(MARK_VALUES)}")
    return out


def _families(doc: dict) -> dict[str, dict[str, dict]]:
    """`{family: {relationship: its instance block}}` for every well-formed declaration."""
    out: dict[str, dict[str, dict]] = {}
    for rel, spec in model_labels_mod.relationships(doc):
        if SLOT in spec and not _block_problems(rel, spec[SLOT]):
            out.setdefault(spec[SLOT][FAMILY], {})[rel] = spec
    return out


def _parent_seat(spec: dict) -> str | None:
    block = spec.get(hierarchy_mod.SLOT)
    return block.get("parent_seat") if isinstance(block, dict) else None


def _types(spec: dict, seat: str) -> set[str]:
    return set(spec.get(f"{seat}_types") or ())


def _can_share_a_pair(a: dict, b: dict) -> bool:
    return bool(_types(a, "subject") & _types(b, "subject") and _types(a, "object") & _types(b, "object"))


def _family_problems(family: str, members: dict[str, dict], names: set[str]) -> list[str]:
    out = []
    listed = ", ".join(members)
    if family in names and family not in members:
        out.append(f"{TAKEN_NAME} the family {family!r} ({listed}) has the name of a relationship that is not in it. A "
                   f"relationship with no `{SLOT}` stands alone under its own name, so a reader would join the two. "
                   "Rename the family, or declare that relationship in it")
    if {spec[SLOT][MARKS] for spec in members.values()} == {END}:
        out.append(f"{ONLY_END} the family {family!r} has only `{END}` ({listed}): nothing in it says the thing holds "
                   f"or begins. Declare the relationship that does (`{STATE}` or `{START}`) in the same family, or "
                   "check the family's spelling")
    if len({direction_mod.effective(spec) for spec in members.values()}) > 1:
        out.append(f"{MIXED_DIRECTION} the family {family!r} mixes directed and undirected relationships ({listed}); "
                   "its members must run in the same direction")
        return out
    if len({_parent_seat(spec) for spec in members.values()} - {None}) > 1:
        out.append(f"{OPPOSITE} the family {family!r} joins relationships whose `{hierarchy_mod.SLOT}.parent_seat` "
                   f"differ ({listed}): they run in opposite directions. Give them different families, or declare one "
                   "the other way round")
    if len(members) > 1:
        for rel, spec in members.items():
            if not any(_can_share_a_pair(spec, other) for name, other in members.items() if name != rel):
                out.append(f"{NO_SHARED_PAIR} relationships.{rel} is in the family {family!r} ({listed}) and shares no "
                           "subject type and object type with another member, so no two statements could be about "
                           "one pair. Its subject and object may be the other way round, or it speaks of "
                           "something else")
    return out


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses."""
    out: list[str] = []
    names = {rel for rel, _ in model_labels_mod.relationships(doc)}
    for rel, spec in model_labels_mod.relationships(doc):
        if SLOT in spec:
            out.extend(_block_problems(rel, spec[SLOT]))
    for family, members in _families(doc).items():
        out.extend(_family_problems(family, members, names))
    return out


def notes(doc: dict) -> list[str]:
    """A family in which some members state a hierarchy and others do not: legal (an event that begins a hierarchy is
    not one), and what joining two opposite relationships of the same types looks like, so the author is told."""
    out = []
    for family, members in _families(doc).items():
        flagged = [rel for rel, spec in members.items() if _parent_seat(spec)]
        plain = [rel for rel in members if rel not in flagged]
        if flagged and plain:
            out.append(f"{CHECK_DIRECTION} the family {family!r} joins {', '.join(flagged)}, which declares a "
                       f"`{hierarchy_mod.SLOT}`, with {', '.join(plain)}, which does not. Check that the subject "
                       "plays the same part in each: the same types on both seats cannot show it")
    return out
