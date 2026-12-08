"""Schema v6.3.33's null-hypothesis prior — the refusals both gates share, and the carry rule.

sprint-adr108-phase2-20261102 (FLEET-ADR-108 phase 2, row A; CTO ruling RR-A1 2026-11-02: the key is
`identity_resolution.null_prior`, beside the other identity-at-the-seat levers, not under the BOOTSTRAP_ONLY
`identity` container).

  identity_resolution.null_prior            {arm, weight_source, weight}; ABSENT = off
      arm             enum off | on                                  (BOOTSTRAP_ONLY: the CEO arms it)
      weight_source   enum declared | lexicon_flag | edit_log_derived
      weight          {value: [0, 1], lineage: bootstrap | measured} (value TUNABLE, lineage BOOTSTRAP_ONLY)
  identity_resolution.null_prior_by_genre   map <GENRE_ID> -> the same record, keyed by genre ids of record

ONE READER FOR BOTH GATES, in the form `embedded_master` set: `Conformance` (validate) and `compile_v63`
(compile) ask this module. Refused from 6.3.33, each with a structured key:

  * `weight_missing`     `weight_source: declared` and no `weight` — the bundle names the number or nothing does;
  * `weight_unexpected`  a `weight` under any other source (or none): a lexicon flag or an edit-log derivation
                         supplies the number at run time, so a declared one would be a second, silent authority;
  * `genre_unknown`      a `null_prior_by_genre` key that is not a genre id of record;
  * `range`              `weight.value` not a finite number in [0, 1];
  * `value`              everything else about the shape: a record that is not a map, an unknown key, an `arm`,
                         `weight_source` or `lineage` outside its enum, a `weight` that is not exactly
                         `{value, lineage}`, an armed record with no `weight_source`.

NO LOADER MATERIALISES A NUMBER: nothing here or in the compiler supplies a default weight (the hierarchy rule).

THE CARRY (`carried`). `identity_resolution` is carried verbatim from 6.3.19. From 6.3.33 the two null-prior keys
ride inside it ONLY WHEN SOMETHING IS ARMED — the base record or any genre override says `arm: on`. When nothing
is armed, both keys are elided, so an instance with the key absent and the same instance with `arm: off` compile to
the same bytes (modulo the instance's own digest and version stamps), and core reads "absent" in both cases.
A genre override saying `off` under an armed base is carried: there it is a decision, not a no-op.

Below 6.3.33 the keys do not exist: `later_slots` refuses each by name (`declared_since`, read from the archive),
and `problems` returns nothing there, so every landed instance compiles to the bytes it compiled to before.
"""

from __future__ import annotations

import math

from . import embedded_master as embedded_master_mod
from . import model_labels as model_labels_mod

CONTAINER = "identity_resolution"
SLOT = "null_prior"
GENRE_SLOT = "null_prior_by_genre"
FIELDS = ("arm", "weight_source", "weight")
ARMS = ("off", "on")
SOURCES = ("declared", "lexicon_flag", "edit_log_derived")
DECLARED = "declared"
LINEAGES = ("bootstrap", "measured")
V6333 = (6, 3, 33)
RULING = ("FLEET-ADR-108 phase 2 row A; CTO ruling RR-A1 (2026-11-02, key `identity_resolution.null_prior`); "
          "sprint-adr108-phase2-20261102")

WEIGHT_MISSING = "validator.null_prior.weight_missing"
WEIGHT_UNEXPECTED = "validator.null_prior.weight_unexpected"
GENRE_UNKNOWN = "validator.null_prior.genre_unknown"
RANGE = "validator.null_prior.range"
BAD_VALUE = "validator.null_prior.value"

GENRES = embedded_master_mod.GENRES


def applies(doc: dict) -> bool:
    version = model_labels_mod._version(doc)
    return bool(version) and version >= V6333


def _container(doc: dict) -> dict:
    block = (doc or {}).get(CONTAINER)
    return block if isinstance(block, dict) else {}


def declares(doc: dict) -> bool:
    """Whether the instance writes either of the 6.3.33 null-prior keys."""
    block = _container(doc)
    return SLOT in block or GENRE_SLOT in block


def _record_problems(where: str, record: object) -> list[str]:
    if not isinstance(record, dict):
        return [f"{BAD_VALUE} {where} is {record!r}; the schema declares a map {{arm, weight_source, weight}}"]
    out: list[str] = []
    unknown = sorted(str(k) for k in record if k not in FIELDS)
    if unknown:
        out.append(f"{BAD_VALUE} {where} carries unknown key(s) {unknown}; the schema declares {list(FIELDS)}")
    arm = record.get("arm", "off")
    if not (isinstance(arm, str) and arm in ARMS):
        hint = ("; YAML 1.1 reads an unquoted on/off as a boolean, so quote it (`arm: \"off\"`)"
                if isinstance(arm, bool) else "")
        out.append(f"{BAD_VALUE} {where}.arm is {arm!r}; the schema declares exactly the strings {list(ARMS)} "
                   f"(absent = off){hint}")
    source = record.get("weight_source")
    if "weight_source" in record and not (isinstance(source, str) and source in SOURCES):
        out.append(f"{BAD_VALUE} {where}.weight_source is {source!r}; the schema declares exactly {list(SOURCES)}")
    elif "weight_source" not in record and arm == "on":
        out.append(f"{BAD_VALUE} {where} is armed and declares no `weight_source`; an armed prior names where "
                   f"its weight comes from ({list(SOURCES)})")
    if source == DECLARED and "weight" not in record:
        out.append(f"{WEIGHT_MISSING} {where}.weight is absent and `weight_source` is `declared`; the bundle "
                   "declares the number or nothing does (no loader materialises one)")
    if "weight" in record and source != DECLARED:
        out.append(f"{WEIGHT_UNEXPECTED} {where}.weight is present and `weight_source` is {source!r}; a weight "
                   "is declared only under `weight_source: declared` (a lexicon flag or an edit-log derivation "
                   "supplies it otherwise)")
    if "weight" in record:
        out.extend(_weight_problems(f"{where}.weight", record["weight"]))
    return out


def _weight_problems(where: str, weight: object) -> list[str]:
    if not (isinstance(weight, dict) and set(weight) == {"value", "lineage"}):
        return [f"{BAD_VALUE} {where} is {weight!r}; a weight is exactly {{value, lineage}}"]
    out: list[str] = []
    value = weight["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not 0 <= value <= 1:
        out.append(f"{RANGE} {where}.value is {value!r}; the schema declares a finite number in [0, 1]")
    if weight["lineage"] not in LINEAGES:
        out.append(f"{BAD_VALUE} {where}.lineage is {weight['lineage']!r}; the schema declares {list(LINEAGES)}")
    return out


def problems(doc: dict, *, genres_dir=GENRES) -> list[str]:
    """Everything either gate refuses for the null prior. Empty below 6.3.33 and when neither key is written."""
    if not applies(doc) or not declares(doc):
        return []
    block = _container(doc)
    out: list[str] = []
    if SLOT in block:
        out.extend(_record_problems(f"{CONTAINER}.{SLOT}", block[SLOT]))
    if GENRE_SLOT in block:
        where = f"{CONTAINER}.{GENRE_SLOT}"
        overrides = block[GENRE_SLOT]
        if not isinstance(overrides, dict):
            return out + [f"{BAD_VALUE} {where} is {overrides!r}; the schema declares a map <GENRE_ID> -> "
                          "{arm, weight_source, weight}"]
        genres = embedded_master_mod.genre_ids(genres_dir)
        for genre, record in overrides.items():
            at = f"{where}.{genre}"
            if genre not in genres:
                out.append(f"{GENRE_UNKNOWN} {at}: {genre!r} is not a genre id of record {sorted(genres)}")
            out.extend(_record_problems(at, record))
    return out


def _armed(record: object) -> bool:
    return isinstance(record, dict) and record.get("arm") == "on"


def armed(doc: dict) -> bool:
    """Whether the base record or any genre override says `arm: on`."""
    block = _container(doc)
    overrides = block.get(GENRE_SLOT)
    return _armed(block.get(SLOT)) or (isinstance(overrides, dict) and any(map(_armed, overrides.values())))


def carried(doc: dict, identity_resolution: dict) -> dict:
    """The `identity_resolution` block as compiled: verbatim, except that at >= 6.3.33 the two null-prior keys
    are elided when nothing is armed (absent and `arm: off` are one state, and compile to one set of bytes)."""
    if not applies(doc) or armed(doc):
        return identity_resolution
    return {k: v for k, v in identity_resolution.items() if k not in (SLOT, GENRE_SLOT)}
