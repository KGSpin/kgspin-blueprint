"""Schema v6.3.33's null-hypothesis prior — the refusals both gates share, and the carry rule.

Part of the master-data layer's second phase (2026-11-02). The key is
`identity_resolution.null_prior`, beside the other identity-at-the-seat levers, not under the BOOTSTRAP_ONLY
`identity` container.

  identity_resolution.null_prior            {arm, weight_source, weight, signal_weights, midpoint}
      arm             enum off | on                                  (BOOTSTRAP_ONLY: the bundle author arms it)
      weight_source   enum declared | lexicon_flag | edit_log_derived
      weight          {value: [0, 1], lineage?: bootstrap | universal_row | measured} (value TUNABLE, lineage BOOTSTRAP_ONLY)
      signal_weights  {<signal>: [0, 1]} for each of the four signals         (TUNABLE, from 6.3.55)
      midpoint        [0, 1]                                                  (TUNABLE, from 6.3.55)
  identity_resolution.null_prior_by_genre   map <GENRE_ID> -> the same record, keyed by genre ids of record

ONE READER FOR BOTH GATES, in the form `embedded_master` set: `Conformance` (validate) and `compile`
(compile) ask this module. Refused from 6.3.33, each with a structured key:

  * `weight_missing`     `weight_source: declared` and no `weight`;
  * `weight_unexpected`  a `weight` under any other source (or none): a lexicon flag or an edit-log derivation
                         supplies the number at run time, so a declared one would be a second, silent authority;
  * `genre_unknown`      a `null_prior_by_genre` key that is not a genre id of record;
  * `range`              `weight.value`, a signal's weight or `midpoint` not a finite number in [0, 1];
  * `value`              everything else about the shape: a record that is not a map, an unknown key, an `arm`,
                         `weight_source` or `lineage` outside its enum, a `weight` that is not exactly
                         `{value, lineage?}`, an armed record with no `weight_source`.

NO LOADER MATERIALISES A NUMBER: nothing here or in the compiler supplies a default weight (the hierarchy rule).

THE CARRY. `identity_resolution` is carried verbatim. `signal_weights` (one number for each of the four signals) and
`midpoint` are required rows of the schema on the base record (`scripts/compiler/required.py`), and required here of an
armed genre record, which is whole.
"""

from __future__ import annotations

import math

from . import embedded_master as embedded_master_mod
from . import model_labels as model_labels_mod

CONTAINER = "identity_resolution"
SLOT = "null_prior"
GENRE_SLOT = "null_prior_by_genre"
FIELDS = ("arm", "weight_source", "weight", "signal_weights", "midpoint")
SIGNALS = ("type_evidence", "name_case", "document_corroboration", "embedded_master")
ARMS = ("off", "on")
SOURCES = ("declared", "lexicon_flag", "edit_log_derived")
DECLARED = "declared"
#: The engine's lineage words (kgspin-core `algebra/calibration.py` LINEAGES). The lineage is optional, as the
#: engine's reader of this cell defaults it.
LINEAGES = ("bootstrap", "universal_row", "measured")

RULING = ("the null-hypothesis prior at `identity_resolution.null_prior`: arm, weight source and a weight in "
          "[0, 1]")

WEIGHT_MISSING = "validator.null_prior.weight_missing"
WEIGHT_UNEXPECTED = "validator.null_prior.weight_unexpected"
GENRE_UNKNOWN = "validator.null_prior.genre_unknown"
RANGE = "validator.null_prior.range"
BAD_VALUE = "validator.null_prior.value"

GENRES = embedded_master_mod.GENRES



def _container(doc: dict) -> dict:
    block = (doc or {}).get(CONTAINER)
    return block if isinstance(block, dict) else {}


def declares(doc: dict) -> bool:
    """Whether the instance writes either of the 6.3.33 null-prior keys."""
    block = _container(doc)
    return SLOT in block or GENRE_SLOT in block


def _record_problems(where: str, record: object) -> list[str]:
    if not isinstance(record, dict):
        return [f"{BAD_VALUE} {where} is {record!r}; the schema declares a map {{{', '.join(FIELDS)}}}"]
    out: list[str] = []
    unknown = sorted(str(k) for k in record if k not in FIELDS)
    if unknown:
        out.append(f"{BAD_VALUE} {where} carries unknown key(s) {unknown}; the schema declares {list(FIELDS)}")
    arm = record.get("arm")
    if "arm" not in record:
        out.append(f"{BAD_VALUE} {where}.arm is absent; every record says {' or '.join(ARMS)}")
    elif not (isinstance(arm, str) and arm in ARMS):
        hint = ("; YAML 1.1 reads an unquoted on/off as a boolean, so quote it (`arm: \"off\"`)"
                if isinstance(arm, bool) else "")
        out.append(f"{BAD_VALUE} {where}.arm is {arm!r}; the schema declares exactly the strings {list(ARMS)}"
                   f"{hint}")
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
    signals = record.get("signal_weights")
    if "signal_weights" in record and not (isinstance(signals, dict) and set(signals) == set(SIGNALS)):
        out.append(f"{BAD_VALUE} {where}.signal_weights is {signals!r}; it gives each of {list(SIGNALS)} a number")
        signals = {}
    numbers = {f"signal_weights.{name}": value for name, value in (signals or {}).items()}
    numbers.update({"midpoint": record["midpoint"]} if "midpoint" in record else {})
    out.extend(f"{RANGE} {where}.{key} is {value!r}; the schema declares a finite number in [0, 1]"
               for key, value in numbers.items() if not _share(value))
    return out


def _share(value: object) -> bool:
    """A finite number in [0, 1]."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) and 0 <= value <= 1


def _weight_problems(where: str, weight: object) -> list[str]:
    if not (isinstance(weight, dict) and "value" in weight and set(weight) <= {"value", "lineage"}):
        return [f"{BAD_VALUE} {where} is {weight!r}; a weight is {{value, lineage?}}"]
    out: list[str] = []
    value = weight["value"]
    if not _share(value):
        out.append(f"{RANGE} {where}.value is {value!r}; the schema declares a finite number in [0, 1]")
    if "lineage" in weight and weight["lineage"] not in LINEAGES:
        out.append(f"{BAD_VALUE} {where}.lineage is {weight['lineage']!r}; the schema declares {list(LINEAGES)}")
    return out


def problems(doc: dict, *, genres_dir=GENRES) -> list[str]:
    """Everything either gate refuses for the null prior. Empty when neither key is written."""
    if not declares(doc):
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
                          f"{{{', '.join(FIELDS)}}}"]
        genres = embedded_master_mod.genre_ids(genres_dir)
        for genre, record in overrides.items():
            at = f"{where}.{genre}"
            if genre not in genres:
                out.append(f"{GENRE_UNKNOWN} {at}: {genre!r} is not a genre id of record {sorted(genres)}")
            out.extend(_record_problems(at, record))
            if isinstance(record, dict) and record.get("arm") == "on":
                out.extend(f"{BAD_VALUE} {at}.{key} is not written; an armed genre record is whole"
                           for key in ("signal_weights", "midpoint") if key not in record)
    return out
