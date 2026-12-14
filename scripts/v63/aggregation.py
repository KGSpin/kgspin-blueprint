"""The observation-aggregation variants, and the one guard that refuses.

Schema amendment, 2026-09-01: how an observation combines a candidate's
marker array is a PIPELINE decision, and the variants settle by RUNNING -- the
way the original flow set did. Three are declared:

    family_collapsed      the bootstrap-era default: the aggregation key at family grain,
                          max-calibrated survivor.
    span_pooled_bounded   span-aware aggregation key plus bounded pooling (diminishing
                          returns on multiplicity).
    interval_lb           calibrated-posterior lower-bound gating.

THE GUARD, and why it is a refusal rather than a warning. `interval_lb` gates on
the lower bound of a calibrated posterior. On a bundle whose evidence weights are
all `bootstrap` -- scalar one-bin values graded from engine defaults, never
measured -- that interval is computed over numbers nobody measured. The result
would look like a calibrated decision and would be an arithmetic operation on a
guess.

The schema says it outright: *"REQUIRES measured calibration tables (an interval
over bootstrap weights measures the bootstrap); compile refuses it on an
all-bootstrap bundle."* So this refuses at compile, where the flow and the bundle
are both in hand, rather than producing a run whose numbers cannot mean what they
appear to mean.

A warning would not do. A warning on a run that still happens produces a number,
and the number outlives the warning.
"""

from __future__ import annotations

FAMILY_COLLAPSED = "family_collapsed"
SPAN_POOLED_BOUNDED = "span_pooled_bounded"
INTERVAL_LB = "interval_lb"

AGGREGATIONS = (FAMILY_COLLAPSED, SPAN_POOLED_BOUNDED, INTERVAL_LB)

#: Variants that need measured calibration to mean anything.
REQUIRES_MEASURED = (INTERVAL_LB,)


class AggregationRefused(ValueError):
    """`interval_lb` against a bundle that has nothing measured to interval."""


def aggregation_of(flow_doc: dict) -> str | None:
    """The aggregation an observation step declares, if any.

    Absent means the engine's documented default (chosen-values doctrine:
    absence means absence, not a value invented here).
    """
    for entry in flow_doc.get("flow") or ():
        if not isinstance(entry, dict):
            continue
        policy = entry.get("policy")
        if isinstance(policy, dict) and "aggregation" in policy:
            return str(policy["aggregation"])
    return None


def measured_cells(evidence_weights: dict) -> int:
    """Cells carrying a lineage other than `bootstrap`, or a measured table.

    A `{table: uri}` cell IS measured by construction -- that form exists to
    name a measured curve. A `{value, lineage}` cell is measured only if it says
    so. A bare float is bootstrap by the schema's own default.
    """
    measured = 0
    for row in (evidence_weights or {}).values():
        for cell in (row or {}).values():
            if isinstance(cell, dict):
                if "table" in cell:
                    measured += 1
                elif cell.get("lineage", "bootstrap") != "bootstrap":
                    measured += 1
    return measured


def check(flow_doc: dict, evidence_weights: dict, *, flow_name: str = "") -> str | None:
    """Refuse a variant the bundle cannot support. Returns the aggregation.

    Raises :class:`AggregationRefused` rather than warning, because a warning on
    a run that still happens produces a number, and the number outlives the
    warning.
    """
    aggregation = aggregation_of(flow_doc)
    if aggregation is None:
        return None

    if aggregation not in AGGREGATIONS:
        raise AggregationRefused(
            f"{flow_name or 'flow'}: aggregation {aggregation!r} is not one of "
            f"({', '.join(AGGREGATIONS)})."
        )

    if aggregation in REQUIRES_MEASURED:
        measured = measured_cells(evidence_weights)
        if measured == 0:
            total = sum(len(row or {}) for row in (evidence_weights or {}).values())
            raise AggregationRefused(
                f"{flow_name or 'flow'} declares aggregation {aggregation!r}, "
                f"which gates on a calibrated posterior — but all {total} "
                "evidence-weight cells in this bundle are bootstrap, so the "
                "interval would be computed over numbers nobody measured. "
                "An interval over bootstrap weights measures the bootstrap. "
                "Supply measured calibration (a `{table: uri}` cell, or a cell "
                "whose lineage is not `bootstrap`) or use a variant that does "
                "not require it."
            )
    return aggregation
