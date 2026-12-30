"""Schema v6.3.49's master growth settings (EXPERIMENTAL) — the refusals both gates share, and the settings file.

Per entity type, beside its `master_data`:

  ontology.<SPACY_TYPE>.<TYPE>.master_growth            {mode, match, admission}; ABSENT = off
      mode                       enum grow | snap_only | off                      (required)
      match                      written exactly when mode is not `off`
          threshold              decimal in [0, 1], at most six places            (required)
          ranking                enum core | source | blend                       (absent = core)
          blend_weight           decimal in [0, 1], at most six places            (exactly under `blend`)
          maker_must_agree       boolean                                          (required)
      admission                  written exactly when mode is `grow`
          min_documents          integer >= 1                                     (required)
          min_genres             integer >= 1                                     (required)
          min_same_maker_documents  integer >= 0                                  (required)
  ontology.<SPACY_TYPE>.<TYPE>.master_growth_by_genre   map <GENRE_ID> -> a whole record, replacing the base

THE SAME NAMES AND VALUE RULES AS THE GROWTH SETTINGS FILE. A record here is, key for key, one record of the growth
settings file (`kgspin-growth-settings/1`) that kgspin-interface reads with `MasterGrowthSettings.from_source`, and
these rules are that reader's rules, with one addition: from schema 6.3.55 a number may be left out, and
`settings_file` writes the schema's default for it, because that reader requires every number. The compiled bundle
carries both keys verbatim in `ontology.effective_lists.<TYPE>`, so `settings_file(compiled)` is that file: `{"format", "types": {<TYPE>:
{"master_growth", "master_growth_by_genre"}}}`, which kgspin-interface's `growth_settings_types` and
`resolve_master_growth` read. A test holds these refusals to that reader.

ONE READER FOR BOTH GATES: `Conformance` (validate) and `compile` (compile) ask `problems()`. Refused, each with a
structured key: `match`, `admission`, `missing`, `blend_weight`, `decimal`, `integer`, `genre_unknown`, `parent`.
The walk of the schema already refuses an unknown key and a value outside an enum.
"""

from __future__ import annotations

import copy
import math
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path

from . import embedded_master as embedded_master_mod
from . import loader, schema_floor

SLOT = "master_growth"
GENRE_SLOT = "master_growth_by_genre"
SLOTS = (SLOT, GENRE_SLOT)
FORMAT = "kgspin-growth-settings/1"
#: The schema's `key_lists` entry naming the parents whose types may not declare growth.
REFUSED_PARENTS_LIST = "master_growth_refused_parents"
MAX_PLACES = 6

MODES = ("grow", "snap_only", "off")
RANKINGS = ("core", "source", "blend")
#: Each block's keys, and the ones it requires.
MATCH_REQUIRED = ("threshold", "maker_must_agree")
ADMISSION_REQUIRED = ("min_documents", "min_genres", "min_same_maker_documents")
#: The decimals of `match`, and each count of `admission` with its minimum.
DECIMALS = ("threshold", "blend_weight")
COUNT_MINIMUM = {"min_documents": 1, "min_genres": 1, "min_same_maker_documents": 0}

RULING = "master growth per entity type (experimental): mode, match and admission, as the growth settings file"

MATCH = "validator.master_growth.match"
ADMISSION = "validator.master_growth.admission"
MISSING = "validator.master_growth.missing"
BLEND_WEIGHT = "validator.master_growth.blend_weight"
DECIMAL = "validator.master_growth.decimal"
INTEGER = "validator.master_growth.integer"
GENRE_UNKNOWN = "validator.master_growth.genre_unknown"
PARENT = "validator.master_growth.parent"

GENRES = embedded_master_mod.GENRES


@cache
def refused_parents(version: str) -> frozenset[str]:
    """The parents `key_lists.master_growth_refused_parents` lists in schema `version` (empty when it lists none)."""
    path = schema_floor.archive_for(version)
    if not path.is_file():
        return frozenset()
    lists = (loader.parse(Path(path).read_text(encoding="utf-8")) or {}).get("key_lists") or {}
    return frozenset(str(p) for p in lists.get(REFUSED_PARENTS_LIST) or ())


def declared(doc: dict) -> list[tuple[str, str, dict]]:
    """`(parent, type, spec)` for every type that writes either growth key, in document order."""
    out = []
    ontology = (doc or {}).get("ontology")
    for parent, body in (ontology.items() if isinstance(ontology, dict) else ()):
        if not isinstance(body, dict):
            continue
        for name, spec in body.items():
            if isinstance(spec, dict) and any(slot in spec for slot in SLOTS):
                out.append((str(parent), str(name), spec))
    return out


def decimal_problem(value: object) -> str:
    """Why `value` is not a decimal in [0, 1] with at most six places, read from its decimal text ('' when it is)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return f"{value!r} is not a number"
    if isinstance(value, float) and not math.isfinite(value):
        return f"{value!r} is not finite"
    try:
        exact = Decimal(repr(value)) if isinstance(value, float) else Decimal(value)
    except InvalidOperation:
        return f"{value!r} is not a plain number"
    if not 0 <= exact <= 1:
        return f"{value!r} is not in [0, 1]"
    if (exact * 10 ** MAX_PLACES) != (exact * 10 ** MAX_PLACES).to_integral_value():
        return f"{value!r} has more than {MAX_PLACES} decimal places"
    return ""


def record_problems(where: str, record: object) -> list[str]:
    """Everything refused in one growth record (the base record, or one genre's)."""
    if not isinstance(record, dict):
        return []                                  # the walk refuses a record that is not a mapping
    out: list[str] = []
    mode = record.get("mode")
    if "mode" not in record:
        out.append(f"{MISSING} {where}.mode is absent; every growth record names its mode {list(MODES)}")
    if mode in MODES:
        if (mode != "off") != ("match" in record):
            out.append(f"{MATCH} {where}.match is written exactly when the mode is not 'off' (mode {mode!r})")
        if (mode == "grow") != ("admission" in record):
            out.append(f"{ADMISSION} {where}.admission is written exactly when the mode is 'grow' (mode {mode!r})")
    match = record.get("match")
    if isinstance(match, dict):
        for key in MATCH_REQUIRED:
            if key not in match:
                out.append(f"{MISSING} {where}.match.{key} is absent; `match` requires {list(MATCH_REQUIRED)}")
        for key in DECIMALS:
            if key in match and (problem := decimal_problem(match[key])):
                out.append(f"{DECIMAL} {where}.match.{key}: {problem}; the schema declares a decimal in [0, 1] "
                           f"with at most {MAX_PLACES} decimal places")
        blend = match.get("ranking", "core") == "blend"
        if ("blend_weight" in match) != blend:
            out.append(f"{BLEND_WEIGHT} {where}.match.blend_weight is written exactly when `ranking` is 'blend' "
                       f"(ranking {match.get('ranking', 'core')!r})")
    admission = record.get("admission")
    if isinstance(admission, dict):
        for key, minimum in COUNT_MINIMUM.items():
            if key not in admission:
                out.append(f"{MISSING} {where}.admission.{key} is absent; `admission` requires "
                           f"{list(ADMISSION_REQUIRED)}")
                continue
            value = admission[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                out.append(f"{INTEGER} {where}.admission.{key} is {value!r}; the schema declares an integer >= "
                           f"{minimum}")
    return out


def problems(doc: dict, *, genres_dir: Path = GENRES) -> list[str]:
    """Everything either gate refuses for master growth. Empty when no type writes it."""
    found = declared(doc)
    if not found:
        return []
    version = ".".join(map(str, schema_floor.version_tuple(schema_floor.declared_version(doc))))
    refused = refused_parents(version)
    genres = embedded_master_mod.genre_ids(genres_dir)
    out: list[str] = []
    for parent, name, spec in found:
        where = f"ontology.{parent}.{name}"
        if parent in refused:
            out.append(f"{PARENT} {where}: a type under {parent} declares master growth; the schema refuses it "
                       f"under {sorted(refused)} (`key_lists.{REFUSED_PARENTS_LIST}`)")
        if SLOT in spec:
            out.extend(record_problems(f"{where}.{SLOT}", spec[SLOT]))
        overrides = spec.get(GENRE_SLOT)
        if isinstance(overrides, dict):
            for genre, record in overrides.items():
                at = f"{where}.{GENRE_SLOT}.{genre}"
                if genre not in genres:
                    out.append(f"{GENRE_UNKNOWN} {at}: {genre!r} is not a genre id of record {sorted(genres)}")
                out.extend(record_problems(at, record))
    return out


def settings_file(compiled: dict) -> dict:
    """The growth settings file (`kgspin-growth-settings/1`) a compiled bundle's growth keys make: for each type
    whose `ontology.effective_lists.<TYPE>` carries either key, those keys as written. A type with neither is `off`
    and is left out, as the file leaves it out."""
    lists = ((compiled or {}).get("ontology") or {}).get("effective_lists") or {}
    types = {name: {slot: copy.deepcopy(block[slot]) for slot in SLOTS if slot in block}
             for name, block in sorted(lists.items()) if isinstance(block, dict) and any(s in block for s in SLOTS)}
    return {"format": FORMAT, "types": types}
