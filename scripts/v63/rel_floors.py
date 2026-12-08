"""PER-SOURCE RELATIONSHIP FLOORS: the one reader of `relationship_floor_defaults:`.

Schema v6.3.9, sprint-agreement-quorum-20260912. `relationships.<p>.confidence_floor`
becomes EITHER a scalar (legal, applies to every source) OR a MAP keyed by the
rel-evidence SOURCE that formed the edge. This module holds the two halves of
that nobody else should hold a second opinion about:

  THE BOOTSTRAP   what a generator WRITES into the slot, read from the schema's
                  `relationship_floor_defaults:` header — per source, with the
                  per-PREDICATE exceptions. A number that lives in a generator
                  is a calibration claim no bundle can be read against
                  (RCA 2026-08-10), and this line has already paid for that
                  once: the rel floor moved 0.5 -> 0.3 within three hours of
                  first being written down.

  THE SHAPE       whether a floor an instance declares is legal, checked against
                  a SOURCE ROSTER THE CALLER SUPPLIES. `check_floor` takes the
                  names; it does not go and find them. That is deliberate and it
                  is the same split `compile_v63`'s evidence-family gate has: the
                  roster is kgspin-core's, frozen at
                  `references/contracts/core-evidence-families.json`
                  (`python3 -m scripts.v63.receive_evidence_families`), and a
                  source id spelled in THIS file would mean the roster had moved
                  into blueprint and the first disagreement would be silent.

WHY THE FLOOR IS KEYED AT ALL, in one line, because the whole design rests on
it: a GLiREL probability and a cue-sum ratio are not the same quantity and are
not on the same scale, so one floor over both is a floor that means two things.
The CTO's finance read of 2026-09-12 measured the cost — the H-module's real
officer edges (0.30-0.35) and its junk (0.32-0.45) overlap, while a cue-claim
edge carries 1.0, so no single number can admit the first and refuse the second.

NOTHING IN THIS FILE NAMES A SOURCE OR A PREDICATE. The `holds_position_at`
exception is a number in the SCHEMA; if its name appears here, the calibration
has moved into code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import deprecations, dictionary

#: Keys of `relationship_floor_defaults:` that describe the HEADER rather than
#: naming a floor. `slot:` is here and is load-bearing: it is how a generator
#: learns WHICH slot this header defaults without naming the slot itself, which
#: is the property `scripts/bootstrap_domain_v0.py` needs to stay a generator
#: with no schema opinions of its own.
HEADER_META = frozenset({"version", "surface", "slot", "ruling", "source_roster"})

#: The two content blocks. `by_source` is the base floor per rel-evidence source;
#: `per_predicate` overrides a cell for one predicate and may override nothing
#: else.
BY_SOURCE, PER_PREDICATE = "by_source", "per_predicate"
#: Schema v6.3.15: the cells a BOUND predicate cannot use — which source, the formation flag
#: that restores it, the only legal cell, the refusal key. Read here; named nowhere in code.
BOUND_UNREACHABLE = "bound_unreachable"

ERROR = "error"


class FloorDefect(ValueError):
    """A `relationship_floor_defaults:` header that cannot be read."""


@dataclass
class Problem:
    """One thing wrong with one declared `confidence_floor`."""
    level: str
    message: str

    def __str__(self) -> str:                       # pragma: no cover - trivial
        return self.message


@dataclass(frozen=True)
class Defaults:
    """The header, normalised. Empty on every dictionary before v6.3.9."""
    version: str = ""
    surface: str = ""
    slot: str = ""
    ruling: str = ""
    source_roster: str = ""
    by_source: dict = field(default_factory=dict)
    per_predicate: dict = field(default_factory=dict)
    #: v6.3.15 `bound_unreachable.rules`, as records. Empty before 6.3.15.
    bound_unreachable: tuple = ()

    def declares(self) -> bool:
        return bool(self.by_source)

    def names(self) -> tuple[str, ...]:
        """The source ids the SCHEMA declares a default for, sorted.

        NOT the roster. The roster is core's and is the receipt's; this is the
        set the schema has a number for, and `tests/` compares the two so the
        transcription cannot drift into a second opinion.
        """
        return tuple(sorted(self.by_source))


def defaults(root: dictionary.Node) -> Defaults:
    """Read the header off a loaded dictionary, REFUSING what it cannot enforce.

    A cell whose `value:` is not a number is refused rather than skipped, for the
    reason `bind.defaults` gives about evidence weights: the whole point of the
    header is that a generator can fill a slot from it, and a default nothing can
    write is a default nothing applies.
    """
    raw = root.relationship_floor_defaults or {}
    if not raw:
        return Defaults()

    # A CLOSED KEY SET, and the reason is the quiet direction. A typo in
    # `by_source:` is caught by the empty-table refusal below, because the table
    # then has no cells. A typo in `per_predicate:` is NOT: the base table still
    # reads, every predicate gets the same floor, and the exception becomes a
    # number in a schema that nothing reads — which is the precise failure this
    # whole version exists to remedy, arriving inside the remedy. So an
    # unrecognised key is named rather than skipped. `_`-prefixed keys are prose
    # about the header, by the convention `dictionary.load` applies to a
    # `_`-prefixed top-level key.
    unknown = sorted(k for k in raw
                     if not str(k).startswith("_")
                     and k not in HEADER_META
                     and k not in (BY_SOURCE, PER_PREDICATE, BOUND_UNREACHABLE))
    if unknown:
        raise FloorDefect(
            f"`relationship_floor_defaults:` declares {unknown}, which this "
            f"reader does not recognise. The blocks are `{BY_SOURCE}:` and "
            f"`{PER_PREDICATE}:`; the header keys are "
            f"{', '.join(sorted(HEADER_META))}. A misspelled `{PER_PREDICATE}:` "
            "would leave the base table reading perfectly and silently drop "
            "every per-predicate exception.")

    by_source: dict[str, dict] = {}
    for name, record in (raw.get(BY_SOURCE) or {}).items():
        if str(name).startswith("_"):
            continue
        by_source[str(name)] = _cell(f"{BY_SOURCE}.{name}", record)
    if not by_source:
        raise FloorDefect(
            f"`relationship_floor_defaults:` declares no `{BY_SOURCE}:` cells. An "
            "empty default table must never be read as 'every source floors at "
            "nothing': a generator asking it for a value would get silence, and "
            "an instance emitted from that silence declares no floor at all — "
            "which admits every edge and reads in a diff exactly like a floor "
            "somebody chose.")

    per_predicate: dict[str, dict] = {}
    for predicate, block in (raw.get(PER_PREDICATE) or {}).items():
        if str(predicate).startswith("_"):
            continue
        if not isinstance(block, dict):
            raise FloorDefect(
                f"{PER_PREDICATE}.{predicate} is {type(block).__name__}, not a "
                "map of source -> cell")
        cells: dict[str, dict] = {}
        for name, record in block.items():
            if str(name).startswith("_"):
                continue
            if name not in by_source:
                # AN OVERRIDE OF A CELL THAT HAS NO BASE. Refused rather than
                # accepted as a fourth source, because the two blocks answer
                # different questions: `by_source` says which cells exist and
                # `per_predicate` says which of them one predicate moves. A name
                # admitted here alone would be a cell that exists for exactly one
                # predicate — which is a source the roster does not carry, wearing
                # a predicate's name.
                raise FloorDefect(
                    f"{PER_PREDICATE}.{predicate} overrides {name!r}, which "
                    f"`{BY_SOURCE}:` does not declare. An override needs a base: "
                    f"the declared sources are {', '.join(sorted(by_source))}.")
            cells[str(name)] = _cell(f"{PER_PREDICATE}.{predicate}.{name}", record)
        if cells:
            per_predicate[str(predicate)] = cells

    return Defaults(
        version=str(raw.get("version") or ""),
        surface=str(raw.get("surface") or ""),
        slot=str(raw.get("slot") or ""),
        ruling=" ".join(str(raw.get("ruling") or "").split()),
        source_roster=" ".join(str(raw.get("source_roster") or "").split()),
        by_source=by_source,
        per_predicate=per_predicate,
        bound_unreachable=_bound_rules(raw.get(BOUND_UNREACHABLE)),
    )


def _cell(where: str, record: object) -> dict:
    if not isinstance(record, dict):
        raise FloorDefect(f"{where} is {type(record).__name__}, not a record")
    value = record.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise FloorDefect(
            f"{where} declares value {value!r}, which is not a number. A default "
            "the generator cannot write is a default nothing applies.")
    if not 0.0 <= float(value) <= 1.0:
        raise FloorDefect(
            f"{where} declares value {value!r}, which is outside 0-1. A floor "
            "above the band its own producer emits in is not a strict floor, it "
            "is an off switch wearing a number (the 0.5 lesson of v6.3.8).")
    return dict(record)


_BOUND_RULE_KEYS = ("source", "unless_formation", "required_cell", "refusal_key")


def _bound_rules(block: object) -> tuple:
    """`bound_unreachable.rules` (v6.3.15), each REFUSED unless complete: a rule missing its
    source, its restoring formation flag, its legal cell or its refusal key is a rule nothing
    can enforce, and it must not read as "nothing to check"."""
    if not block:
        return ()
    rules = (block or {}).get("rules") if isinstance(block, dict) else None
    if not isinstance(rules, list) or not rules:
        raise FloorDefect(f"`{BOUND_UNREACHABLE}:` declares no `rules:` list")
    out = []
    for i, rule in enumerate(rules):
        missing = [k for k in _BOUND_RULE_KEYS if not isinstance(rule, dict) or k not in rule]
        if missing:
            raise FloorDefect(f"`{BOUND_UNREACHABLE}.rules[{i}]` lacks {missing}")
        out.append({k: rule[k] for k in _BOUND_RULE_KEYS})
    return tuple(out)


def unreachable_on_bound(declared: Defaults, name: str, spec: dict) -> list[str]:
    """Schema v6.3.15: a BOUND predicate's floor cell for a source it cannot produce.

    A predicate BINDS when any of its `anchors` carries a `bind` block. For each rule the
    instance's own version declares, a MAP cell for the rule's source that is not the rule's
    `required_cell` is a floor on edges that cannot exist — unless the predicate arms the
    rule's restoring formation flag. A scalar floor is one number for every source and is not
    a declaration of that cell. Nothing here names a source: the rules are the schema's.
    """
    if not declared.bound_unreachable or not isinstance(spec, dict):
        return []
    binds = any(isinstance(a, dict) and a.get("bind") for a in (spec.get("anchors") or ()))
    floor = spec.get("confidence_floor")
    if not binds or not isinstance(floor, dict):
        return []
    out = []
    for rule in declared.bound_unreachable:
        src, flag, legal = rule["source"], rule["unless_formation"], rule["required_cell"]
        if (spec.get("formation") or {}).get(flag) or src not in floor:
            continue
        cell = floor[src]
        if isinstance(cell, (int, float)) and not isinstance(cell, bool) and float(cell) == float(legal):
            continue
        out.append(
            f"{rule['refusal_key']} predicate={name}: relationships.{name} binds (an anchor "
            f"carries `bind`) and does not arm `formation.{flag}`, so no edge of it can have "
            f"source `{src}` — a bound predicate may not carry cues. Its "
            f"`confidence_floor.{src}` is {cell!r}, a floor on edges that cannot exist. Declare "
            f"`{src}: {legal}` (\"a predicate that wants no floor for a source declares 0.0 "
            f"there and says so\"), arm `formation.{flag}`, or declare a scalar floor (schema "
            f"`relationship_floor_defaults.{BOUND_UNREACHABLE}`).")
    return out


def required_on_bound(declared: Defaults, spec: dict, source: str) -> float | None:
    """The ONE legal cell for `source` on this predicate under a `bound_unreachable` rule, or None.

    The same reading as `unreachable_on_bound`: the predicate binds (an anchor carries `bind`)
    and does not arm the rule's restoring formation flag. For such a predicate the schema
    declares exactly one value a generator may write for that source — so it is the cell's
    bootstrap default, and `surface.bootstrap_default` reads it as one (a hop across 6.3.15 that
    writes it is a bootstrap act, not a calibration). Nothing here names a source.
    """
    if not declared.bound_unreachable or not isinstance(spec, dict):
        return None
    if not any(isinstance(a, dict) and a.get("bind") for a in (spec.get("anchors") or ())):
        return None
    for rule in declared.bound_unreachable:
        if rule["source"] == source and not (spec.get("formation") or {}).get(rule["unless_formation"]):
            return float(rule["required_cell"])
    return None


def defaults_for(version: str,
                 archive_dir: Path | str = deprecations.ARCHIVE) -> Defaults:
    """`relationship_floor_defaults:` from the archived dictionary for `version`.

    Empty for a version with no archive, for the reason every other accessor in
    this package gives: such a spec is already reported as a wall of unknown
    keys, and a second, quieter failure here would make the first harder to read.
    """
    if not str(version or "").strip():
        return Defaults()
    path = deprecations.archive_for(version, archive_dir)
    if not path.is_file():
        return Defaults()
    return defaults(dictionary.load(path))


def bootstrap_for(declared: Defaults, predicate: str) -> dict:
    """The floor MAP a generator writes for ONE predicate: base, then overrides.

    Returns `{}` on a version that declares no header, which is every dictionary
    before v6.3.9 — and an empty map is not a floor of zero. The caller emits
    nothing, which is the absent-stays-absent rule this line holds everywhere:
    a predicate that declares no floor is admitted as it was before the slot
    existed.
    """
    if not declared.declares():
        return {}
    out = {name: float(cell["value"]) for name, cell in declared.by_source.items()}
    for name, cell in (declared.per_predicate.get(predicate) or {}).items():
        out[name] = float(cell["value"])
    return out


# -- checking a floor an instance declared -----------------------------------

def check_floor(value: object, sources: tuple[str, ...] | list[str]) -> list[Problem]:
    """Every problem with ONE declared `confidence_floor`, against a roster.

    TWO LEGAL SHAPES, and the scalar is not deprecated. A scalar applies to every
    source and is what every landed v6.3.8 instance carries; core reads both
    (its own contract line: "EITHER a scalar (legal; applies to every source) OR
    a map keyed by exactly these ids").

    A MAP IS CHECKED IN BOTH DIRECTIONS, which is the half a reader is most
    likely to expect only one of:

      an UNKNOWN id   is a cell core will never read. The number looks like a
                      floor, sits in the artifact, survives review, and governs
                      nothing.
      a MISSING id    is a source with NO floor while its neighbours have one.
                      Core refuses that at load naming the cell; this refuses it
                      at compile, so the artifact never ships to find out.

    Both are the same defect from opposite ends — "an unread floor and an absent
    one are indistinguishable downstream" — and it is core's own words for why
    the key exists at all.

    THE ROSTER IS THE CALLER'S. An empty `sources` means the caller could not
    establish one, and this returns the refusal that says so rather than
    admitting every name: a check that passes because it knows nothing is the
    failure shape this repo keeps paying for.
    """
    roster = tuple(str(s) for s in (sources or ()))

    if isinstance(value, bool):
        return [Problem(ERROR, "`confidence_floor` is a boolean; it is a float "
                               "0-1 or a map of source -> float 0-1")]
    if isinstance(value, (int, float)):
        if not 0.0 <= float(value) <= 1.0:
            return [Problem(ERROR, f"`confidence_floor` is {value!r}, outside 0-1")]
        return []
    if not isinstance(value, dict):
        return [Problem(
            ERROR,
            f"`confidence_floor` is {type(value).__name__}; it is a float 0-1 "
            "(applying to every source) or a map of rel-evidence source -> "
            "float 0-1")]

    if not roster:
        return [Problem(
            ERROR,
            "`confidence_floor` is a MAP by rel-evidence source, and this repo "
            "holds no receipt of core's source roster — so there is nothing to "
            "check the cell names against. Take it: `python3 -m "
            "scripts.v63.receive_evidence_families` (core's T0 exports "
            "`relationship_sources` into docs/contracts/core-evidence-families.json). "
            "A map admitted against an empty roster is a set of numbers nobody "
            "has checked anything reads.")]

    out: list[Problem] = []
    unknown = [k for k in sorted(value) if k not in roster]
    if unknown:
        out.append(Problem(
            ERROR,
            f"`confidence_floor` declares {', '.join(repr(u) for u in unknown)}, "
            f"which core's rel-evidence source roster does not carry. The roster "
            f"is `references/contracts/core-evidence-families.json` -> "
            f"`relationship_sources` ({len(roster)}: {', '.join(sorted(roster))}). "
            f"A cell keyed on a name core never reads is a number that looks like "
            f"a floor and governs nothing."))
    missing = [s for s in sorted(roster) if s not in value]
    if missing:
        out.append(Problem(
            ERROR,
            f"`confidence_floor` is a map and omits {', '.join(repr(m) for m in missing)}. "
            f"Core refuses a partial map at load naming the missing cell: an "
            f"unread floor and an absent one are indistinguishable downstream, "
            f"so a map declares EVERY source or the predicate declares a scalar."))
    for key in sorted(value):
        cell = value[key]
        if isinstance(cell, bool) or not isinstance(cell, (int, float)):
            out.append(Problem(
                ERROR,
                f"`confidence_floor.{key}` is {type(cell).__name__}, not a float "
                f"0-1. A cell is the floor itself — there is no object form here, "
                f"because a floor is not a calibration curve."))
        elif not 0.0 <= float(cell) <= 1.0:
            out.append(Problem(
                ERROR, f"`confidence_floor.{key}` is {cell!r}, outside 0-1"))
    return out
