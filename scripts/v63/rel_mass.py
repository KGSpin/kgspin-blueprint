"""Schema v6.3.35's relationship collapse - the refusals both gates share.

sprint-relationship-evidence-collapse-20261105 (CEO ruling relationship-evidence-collapse-20261105, BUG-849 option 3,
"ok option 3 then"; CTO-20261105-lc-b35 (1), lc-b54).

  relationships.<REL_NAME>.evidence_weights      map producer -> {value: [0, 1], lineage: bootstrap | measured},
                                                 over exactly PRODUCERS
  relationships.<REL_NAME>.confidence_floor      the collapse shape `{mass: x}`, x finite and >= 0 in evidence units
                                                 (no upper bound; CTO-20261129-b190, BUG-1014) - the ONE floor the summed
                                                 mass (weight x confidence, every producer that formed the edge)
                                                 is admitted against, at or above

ONE READER FOR BOTH GATES, in the form `embedded_master` set: `Conformance` (validate) and `compile_v63` (compile)
ask this module, so an author is told one thing wherever they ask. Refused from 6.3.35:

  * `weights`     the weight block is not a map, omits a producer or names one outside PRODUCERS (an unread weight and
                  an absent one are indistinguishable downstream, the per-source floor map's own reason);
  * `cell`        a cell is not exactly `{value, lineage}`, its value is a bool, non-finite or outside [0, 1], or its
                  lineage is outside `bootstrap | measured`;
  * `together`    weights without the `{mass}` floor, or the `{mass}` floor without weights;
  * `mass`        the `{mass}` floor carries any other cell (a per-source cell beside `mass` is two admission rules
                  for one edge), or its value is a bool, non-finite or below 0. From CTO-20261129-b190 (CEO: floors
                  in evidence units, BUG-1014) a value above 1 is legal: it demands more than one fully confident
                  producer at weight 1, and one above the sum of the declared weights never passes.

`superseded` returns the compile WARNINGS (not refusals): from 6.3.35 a per-source floor map is legal and SUPERSEDED.

THE PRODUCERS ARE THE CEO RULING'S, named here once. They are not yet core's `relationship_sources` export (anchor,
cue_claim, model_proposal): core stamps a bind edge `anchor` and an embedded-master edge on the cue-claim seam today,
and splits them out when it reads the collapse. When core's export carries all five, this list should be read from it.

Below 6.3.35 the fields do not exist: `later_slots` refuses `evidence_weights` by name (`declared_since`), and a
`mass` cell is an unknown floor cell to `rel_floors.check_floor`; `problems` and `superseded` return nothing there,
so every landed instance compiles to the bytes it compiled to before.
"""

from __future__ import annotations

import math

SLOT = "evidence_weights"
FLOOR = "confidence_floor"
MASS = "mass"
PRODUCERS = ("anchor", "cue_claim", "model_proposal", "bind", "embedded_master")
LINEAGES = ("bootstrap", "measured")
V6335 = (6, 3, 35)
RULING = ("CEO ruling relationship-evidence-collapse-20261105 (BUG-849 option 3); CTO-20261105-lc-b35; "
          "sprint-relationship-evidence-collapse-20261105")

BAD_WEIGHTS = "validator.rel_mass.weights"
BAD_CELL = "validator.rel_mass.cell"
NOT_TOGETHER = "validator.rel_mass.together"
BAD_MASS = "validator.rel_mass.mass"


def _version(doc: dict) -> tuple[int, ...]:
    raw = str((doc.get("identity") or {}).get("bundle_schema_version") or "0")
    try:
        return tuple(int(p) for p in raw.split("."))
    except ValueError:
        return (0,)


def applies(doc: dict) -> bool:
    return isinstance(doc, dict) and _version(doc) >= V6335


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
                           "an unread weight and an absent one are indistinguishable downstream")
            for producer, cell in weights.items():
                if producer not in PRODUCERS:
                    continue
                if not isinstance(cell, dict) or set(cell) != {"value", "lineage"}:
                    out.append(f"{BAD_CELL} {where}.{SLOT}.{producer} is {cell!r}; a cell is exactly "
                               "{value: float 0-1, lineage: bootstrap | measured}")
                    continue
                if not _number(cell["value"]) or not 0.0 <= float(cell["value"]) <= 1.0:
                    out.append(f"{BAD_CELL} {where}.{SLOT}.{producer}.value is {cell['value']!r}, not a float in [0, 1]")
                if cell["lineage"] not in LINEAGES:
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
    """Every 6.3.35 relationship-collapse refusal in the instance; nothing below 6.3.35."""
    if not applies(doc):
        return []
    out: list[str] = []
    for name, spec in sorted((doc.get("relationships") or {}).items()):
        if isinstance(spec, dict):
            out += _rel_problems(str(name), spec)
    return out


def superseded(doc: dict) -> list[str]:
    """The compile WARNINGS: from 6.3.35 a per-source floor map is legal and superseded by the collapse floor."""
    if not applies(doc):
        return []
    out = []
    for name, spec in sorted((doc.get("relationships") or {}).items()):
        floor = spec.get(FLOOR) if isinstance(spec, dict) else None
        if isinstance(floor, dict) and not is_mass_floor(floor):
            out.append(f"relationships.{name}.{FLOOR} is a per-source map, SUPERSEDED in 6.3.35 by the collapse "
                       f"floor `{{{MASS}: x}}` with `relationships.{name}.{SLOT}` (legal through 6.3.35)")
    return out
