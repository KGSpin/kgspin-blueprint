"""Schema v6.3.35's relationship collapse - the refusals both gates share.

Relationships follow the entity collapse model (2026-11-05): per-producer weights times confidence, summed
against one floor.

  relationships.<REL_NAME>.evidence_weights      map producer -> [0, 1] | {value: [0, 1], lineage?},
                                                 over exactly PRODUCERS
  relationships.<REL_NAME>.confidence_floor      the collapse shape `{mass: x}`, x finite and >= 0 in evidence units
                                                 (no upper bound) - the ONE floor the summed
                                                 mass (weight x confidence, every producer that formed the edge)
                                                 is admitted against, strictly above it

ONE READER FOR BOTH GATES, in the form `embedded_master` set: `Conformance` (validate) and `compile` (compile)
ask this module, so an author is told one thing wherever they ask. Refused from 6.3.35:

  * `weights`     the weight block is not a map, omits a producer or names one outside PRODUCERS (an unread weight and
                  an absent one are indistinguishable downstream, the per-source floor map's own reason);
  * `cell`        a cell is not a number or `{value, lineage?}`, its value is a bool, non-finite or outside [0, 1],
                  or its lineage is outside `bootstrap | universal_row | measured`;
  * `together`    weights beside a floor of another form; before 6.3.55 also weights with no floor, and the `{mass}`
                  floor without weights (from 6.3.55 the engine uses the schema's default floor and weights);
  * `mass`        the `{mass}` floor carries any other cell (a per-source cell beside `mass` is two admission rules
                  for one edge), or its value is a bool, non-finite or below 0. From 2026-11-29 (floors
                  in evidence units) a value above 1 is legal: it demands more than one fully confident
                  producer at weight 1, and one above the sum of the declared weights never passes.

`superseded` returns the compile WARNINGS (not refusals): from 6.3.35 a per-source floor map is legal and SUPERSEDED.

THE PRODUCERS are core's, named here once. Core's `relationship_sources` export carries five of the seven as sources of
their own (`agentic_proposal`, `anchor`, `construction`, `cue_claim`, `model_proposal`); a bind edge and an
embedded-master edge are stamped with the source `anchor`, and only the collapse weighs those two on their own.
"""

from __future__ import annotations

import math


SLOT = "evidence_weights"
FLOOR = "confidence_floor"
MASS = "mass"
PRODUCERS = ("anchor", "cue_claim", "model_proposal", "bind", "embedded_master", "construction", "agentic_proposal")
#: The producers schema 6.3.52 took out of another: where their weight starts, the weight that covered them before.
STARTS_AT = {"construction": "anchor", "agentic_proposal": "model_proposal"}
#: The engine's lineage words (kgspin-core `algebra/calibration.py` LINEAGES). The engine reads a cell's `value` and
#: nothing else, so a cell may be a bare number and its lineage is optional.
LINEAGES = ("bootstrap", "universal_row", "measured")

RULING = ("relationship collapse: per-producer weights times confidence, summed against one floor, as "
          "entities collapse")

BAD_WEIGHTS = "validator.rel_mass.weights"
BAD_CELL = "validator.rel_mass.cell"
NOT_TOGETHER = "validator.rel_mass.together"
BAD_MASS = "validator.rel_mass.mass"




def is_mass_floor(value: object) -> bool:
    """The 6.3.35 collapse shape: a floor MAP that carries the `mass` cell."""
    return isinstance(value, dict) and MASS in value


def _number(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x))


def _rel_problems(name: str, spec: dict) -> list[str]:
    where = f"relationships.{name}"
    out: list[str] = []
    weights, floor = spec.get(SLOT), spec.get(FLOOR)
    if weights is not None:
        if not isinstance(weights, dict):
            out.append(f"{BAD_WEIGHTS} {where}.{SLOT} is {type(weights).__name__}; it is a map of producer -> "
                       f"{{value, lineage}} over {', '.join(PRODUCERS)}")
        else:
            unknown = [k for k in weights if k not in PRODUCERS]
            missing = [p for p in PRODUCERS if p not in weights]
            if unknown:
                out.append(f"{BAD_WEIGHTS} {where}.{SLOT} names {', '.join(map(repr, unknown))}, which is no edge "
                           f"producer ({', '.join(PRODUCERS)}): a weight no producer reads governs nothing")
            if missing:
                out.append(f"{BAD_WEIGHTS} {where}.{SLOT} omits {', '.join(map(repr, missing))}: a weight map declares "
                           "every producer (0.0 is legal and says that producer counts for nothing here), because "
                           "an unread weight and an absent one are indistinguishable downstream"
                           + "".join(f"; {p} starts at this map's {STARTS_AT[p]} weight, {weights[STARTS_AT[p]]!r}"
                                     for p in missing if STARTS_AT.get(p) in weights))
            for producer, cell in weights.items():
                if producer not in PRODUCERS:
                    continue
                if not isinstance(cell, dict):
                    cell = {"value": cell}                  # a bare number is the cell's value
                if "value" not in cell or not set(cell) <= {"value", "lineage"}:
                    out.append(f"{BAD_CELL} {where}.{SLOT}.{producer} is {cell!r}; a cell is a float 0-1 or "
                               "{value: float 0-1, lineage?: bootstrap | universal_row | measured}")
                    continue
                if not _number(cell["value"]) or not 0.0 <= float(cell["value"]) <= 1.0:
                    out.append(f"{BAD_CELL} {where}.{SLOT}.{producer}.value is {cell['value']!r}, not a float in [0, 1]")
                if "lineage" in cell and cell["lineage"] not in LINEAGES:
                    out.append(f"{BAD_CELL} {where}.{SLOT}.{producer}.lineage is {cell['lineage']!r}, not one of "
                               f"{' | '.join(LINEAGES)}")
    if weights is not None and not is_mass_floor(floor):
        out.append(f"{NOT_TOGETHER} {where} declares `{SLOT}` and its `{FLOOR}` is {floor!r}, not the collapse floor "
                   f"`{{{MASS}: x}}`: the weights make a summed mass that only the one mass floor admits")
    if is_mass_floor(floor):
        if weights is None:
            out.append(f"{NOT_TOGETHER} {where}.{FLOOR} is the collapse floor `{{{MASS}: ...}}` and the predicate "
                       f"declares no `{SLOT}`: a mass floor with no weights has no mass to admit")
        others = [k for k in floor if k != MASS]
        if others:
            out.append(f"{BAD_MASS} {where}.{FLOOR} carries {', '.join(map(repr, others))} beside `{MASS}`: the "
                       "collapse floor is ONE floor; a per-source cell beside it is a second admission rule for the "
                       "same edge")
        cell = floor[MASS]
        if not _number(cell) or float(cell) < 0.0:
            out.append(f"{BAD_MASS} {where}.{FLOOR}.{MASS} is {cell!r}, not a finite float >= 0 (evidence units)")
    return out


def problems(doc: dict) -> list[str]:
    """Every 6.3.35 relationship-collapse refusal in the instance."""
    out: list[str] = []
    for name, spec in sorted((doc.get("relationships") or {}).items()):
        if isinstance(spec, dict):
            out += _rel_problems(str(name), spec)
    return out


def superseded(doc: dict) -> list[str]:
    """The compile WARNINGS: a per-source floor map is legal and superseded by the collapse floor."""
    out = []
    for name, spec in sorted((doc.get("relationships") or {}).items()):
        floor = spec.get(FLOOR) if isinstance(spec, dict) else None
        if isinstance(floor, dict) and not is_mass_floor(floor):
            out.append(f"relationships.{name}.{FLOOR} is a per-source map, SUPERSEDED in 6.3.35 by the collapse "
                       f"floor `{{{MASS}: x}}` with `relationships.{name}.{SLOT}` (legal through 6.3.35)")
    return out
