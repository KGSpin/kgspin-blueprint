"""Schema v6.3.27's spaCy subtype priors — the refusals both gates share, the bootstrap rows, and
the receipt check.

sprint-schema-v6327-direction-subtype-prior-declared-name-20261009 (CTO plan, EXECUTE; CEO 2026-10-09
06:50 "approved"; the CTO home's FLEET-ADR-100 r2, spaCy subtype priors).

  ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.evidence_weights.<FAMILY>.subtype_prior
      {value: float 0-1, lineage: bootstrap | measured} — P(DOMAIN_TYPE | the parent's label),
      a CELL MEMBER of the one family whose `evidence_family_defaults:` row declares it (`spacy`),
      exactly as `normalization` is a member of the cells whose row declares one.

NOTHING HERE NAMES A FAMILY. Which family carries the member, its lineage vocabulary and its
invariant are read from the archived dictionary the instance's own version names; a version whose
table declares the member nowhere is a version that predates it, and a prior there is refused by
name (the `later_slots` rule, for a cell member `later_slots` cannot see).

REFUSED at validate and compile, from 6.3.27:
  * a prior that is not a `{value, lineage}` map (a bare float would borrow the CELL's lineage —
    a measured prior in a bootstrap-weighted cell would read as unmeasured);
  * a `value` that is not a finite number in [0, 1] (a boolean is not a number);
  * a `lineage` outside the declared vocabulary;
  * a prior in a family whose row declares none;
  * a ROW — the children of one parent — whose priors sum above 1 (ADR-100 r2 §1: a spaCy hit
    never asserts more mass than today's one vote), with tolerance 1e-9 for float summation.

ABSENCE IS NOT REFUSED. A child with no prior receives no spaCy share, and a parent row with no prior
at all is read by core as the legacy projection (ADR-100 r2 §1-§2) — `partial_rows` reports the
first case as a warning, because it is legal and is also exactly what a dropped cell looks like.

THE BOOTSTRAP is the legacy projection written as priors (`bootstrap_rows`): per parent, 1.0 for the
only child or the child sharing the parent's name, 0.0 for every other child, all `lineage:
bootstrap` — kgspin-core's `OntologyView.label_projection` rule (e78e5002f flow/native_bundle.py),
so a bootstrapped bundle is byte-identical in behaviour to today. Never a uniform 1/k.
"""

from __future__ import annotations

import math
from pathlib import Path

from . import bind as bind_mod
from . import deprecations
from . import model_labels as model_labels_mod

MEMBER = "subtype_prior"
TOLERANCE = 1e-9
ADR = "FLEET-ADR-100 r2 (spaCy subtype priors)"
BOOTSTRAP_LINEAGE = "bootstrap"

UNDECLARED = "validator.evidence_weights.subtype_prior.undeclared"
WRONG_FAMILY = "validator.evidence_weights.subtype_prior.family"
NOT_A_PRIOR = "validator.evidence_weights.subtype_prior.shape"
BAD_VALUE = "validator.evidence_weights.subtype_prior.value"
BAD_LINEAGE = "validator.evidence_weights.subtype_prior.lineage"
ROW_SUM = "validator.evidence_weights.subtype_prior.row_sum"
PARTIAL_ROW = "compile.evidence_weights.subtype_prior.partial_row"


def _version_text(doc: dict) -> str:
    return str(((doc or {}).get("identity") or {}).get("bundle_schema_version") or "").strip()


def declaration(version: str, *, archive_dir: Path | str = deprecations.ARCHIVE
                ) -> tuple[str, dict] | None:
    """`(family, record)` of the row in `evidence_family_defaults:` that declares the member at
    `version`, or None when that version's table declares it nowhere."""
    if not version:
        return None
    rows = bind_mod.defaults_for(version, archive_dir)
    found = [(family, row[MEMBER]) for family, row in sorted(rows.items())
             if isinstance(row, dict) and isinstance(row.get(MEMBER), dict)]
    if len(found) > 1:
        raise deprecations.DeprecationDefect(
            f"evidence_family_defaults at v{version} declares `{MEMBER}` on {len(found)} families "
            f"({[f for f, _ in found]}); the prior answers which child a PARENT label stands for, and "
            "one family's label is a parent")
    return found[0] if found else None


def priors(doc: dict) -> list[tuple[str, str, str, object]]:
    """`(parent, TYPE, family, prior)` for every prior the instance writes, in document order."""
    out = []
    for parent, name, spec in model_labels_mod.types(doc):
        weights = spec.get("evidence_weights")
        if not isinstance(weights, dict):
            continue
        for family, cell in weights.items():
            if isinstance(cell, dict) and MEMBER in cell:
                out.append((parent, name, str(family), cell[MEMBER]))
    return out


def _value(prior: object) -> float | None:
    if not isinstance(prior, dict):
        return None
    value = prior.get("value")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def problems(doc: dict, *, archive_dir: Path | str = deprecations.ARCHIVE) -> list[str]:
    """Everything either gate refuses for a subtype prior. Empty on an instance that writes none."""
    written = priors(doc)
    if not written:
        return []
    version = _version_text(doc)
    declared = declaration(version, archive_dir=archive_dir)
    if declared is None:
        return [f"{UNDECLARED} ontology.{p}.{t}.evidence_weights.{f}.{MEMBER}: bundle_schema_version "
                f"{version!r} declares no `{MEMBER}` (declared_since=6.3.27, {ADR}). Move the instance "
                "to 6.3.27 or remove the prior" for p, t, f, _ in written]
    family, record = declared
    lineages = tuple(str(x) for x in (record.get("lineage") or ()))
    out: list[str] = []
    rows: dict[str, list[tuple[str, float]]] = {}
    for parent, name, fam, prior in written:
        where = f"ontology.{parent}.{name}.evidence_weights.{fam}.{MEMBER}"
        if fam != family:
            out.append(f"{WRONG_FAMILY} {where}: only the `{family}` cell carries `{MEMBER}` (its "
                       f"`evidence_family_defaults:` row declares it); a `{fam}` label is not a parent "
                       f"whose children a prior could split ({ADR} §1)")
            continue
        if not isinstance(prior, dict) or set(prior) != {"value", "lineage"}:
            out.append(f"{NOT_A_PRIOR} {where} is {prior!r}; the schema declares "
                       f"{{value: float 0-1, lineage: {' | '.join(lineages)}}}. A bare number would "
                       "borrow the cell's own lineage, so a measured prior in a bootstrap-weighted "
                       "cell would read as unmeasured")
            continue
        value = _value(prior)
        if value is None or not 0.0 <= value <= 1.0:
            out.append(f"{BAD_VALUE} {where}.value is {prior.get('value')!r}; a prior is a probability "
                       f"in [0, 1] ({ADR} §1)")
        if str(prior.get("lineage")) not in lineages:
            out.append(f"{BAD_LINEAGE} {where}.lineage is {prior.get('lineage')!r}; the schema declares "
                       f"{list(lineages)} (a measured prior lands only through a measured promotion "
                       "path)")
        if value is not None and 0.0 <= value <= 1.0:
            rows.setdefault(parent, []).append((name, value))
    for parent, cells in rows.items():
        total = sum(v for _, v in cells)
        if total > 1.0 + TOLERANCE:
            listed = ", ".join(f"{n}={v:g}" for n, v in cells)
            out.append(f"{ROW_SUM} ontology.{parent}: the `{MEMBER}` priors of its children sum to "
                       f"{total:.6g} > 1 ({listed}). Children of one parent sum to <= 1 ({ADR} §1): "
                       "one spaCy hit never casts more mass than today's single vote (§3). The "
                       "receipt for this row needs re-measuring, not rescaling")
    return out


def legacy_projection(doc: dict) -> dict[str, dict[str, float]]:
    """`{parent: {child: 1.0 | 0.0}}` — core's `label_projection` rule over this instance's ontology:
    one child -> that child; several, one sharing the parent's name -> that one; else none."""
    children: dict[str, list[str]] = {}
    for parent, name, _ in model_labels_mod.types(doc):
        children.setdefault(parent, []).append(name)
    out: dict[str, dict[str, float]] = {}
    for parent, kids in children.items():
        chosen = kids[0] if len(kids) == 1 else (parent if parent in kids else None)
        out[parent] = {kid: (1.0 if kid == chosen else 0.0) for kid in kids}
    return out


def bootstrap_rows(doc: dict) -> dict[tuple[str, str], dict]:
    """`{(parent, TYPE): {value, lineage: bootstrap}}` — what the bootstrap writes for every child."""
    return {(parent, kid): {"value": value, "lineage": BOOTSTRAP_LINEAGE}
            for parent, row in legacy_projection(doc).items() for kid, value in row.items()}


def partial_rows(doc: dict) -> list[str]:
    """A parent row where SOME children carry a prior and others do not — legal (the silent child gets
    no spaCy share), and reported because it is also what a dropped cell looks like."""
    written = {(p, t) for p, t, _, _ in priors(doc)}
    if not written:
        return []
    out = []
    for parent, row in legacy_projection(doc).items():
        have = [k for k in row if (parent, k) in written]
        if have and len(have) != len(row):
            missing = [k for k in row if (parent, k) not in written]
            out.append(f"{PARTIAL_ROW} ontology.{parent}: {', '.join(missing)} carr"
                       f"{'ies' if len(missing) == 1 else 'y'} no `{MEMBER}` while {', '.join(have)} "
                       f"do{'es' if len(have) == 1 else ''}; a child with no prior receives NO spaCy "
                       f"share ({ADR} §1)")
    return out


def overlay(doc: dict, fields: list[dict]) -> tuple[dict, list[str]]:
    """A COPY of `doc` with a receipt's `fields` written at their paths, and the path defects.

    A field path must be `ontology.<PARENT>.<TYPE>.evidence_weights.<FAMILY>.subtype_prior` naming a
    parent and a child this instance declares, with an existing cell to carry it; anything else is a
    defect, never a silent skip. The value written is `{value, lineage}` from the field."""
    import copy
    out = copy.deepcopy(doc)
    defects: list[str] = []
    for i, field in enumerate(fields):
        path = str(field.get("path") or "")
        parts = path.split(".")
        if (len(parts) != 6 or parts[0] != "ontology" or parts[3] != "evidence_weights"
                or parts[5] != MEMBER):
            defects.append(f"fields[{i}].path {path!r} is not "
                           f"ontology.<PARENT>.<TYPE>.evidence_weights.<FAMILY>.{MEMBER}")
            continue
        _, parent, name, _, family, _ = parts
        spec = ((out.get("ontology") or {}).get(parent) or {}).get(name)
        if not (str(name).isupper() and isinstance(spec, dict)):
            defects.append(f"fields[{i}].path {path!r}: {parent}.{name} is not a declared child")
            continue
        cell = (spec.get("evidence_weights") or {}).get(family)
        if not isinstance(cell, dict):
            defects.append(f"fields[{i}].path {path!r}: no object `{family}` cell to carry the prior")
            continue
        cell[MEMBER] = {"value": field.get("value"), "lineage": field.get("lineage")}
    return out, defects
