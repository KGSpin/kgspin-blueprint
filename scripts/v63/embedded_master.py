"""Schema v6.3.31's embedded-master claim — the refusals both gates share.

sprint-prd139-embedded-master-claim-20261030 (PRD-139 r3; CEO 2026-10-30 "ok go for both"; CTO rulings R1-R17;
kgspin-core ADR-106/107 amendment D14, feat/prd139-embedded-master @ 1bc360a9d, ACCEPTED).

  relationships.<REL_NAME>.embedded_master            enum subj | obj | off; absent = off
  relationships.<REL_NAME>.embedded_master_by_genre   map <GENRE_ID> -> enum subj | obj | off
  embedded_master_factors                             {naked_bound, common_alias_penalty, by_genre};
                                                      each factor {value: [0, 1], lineage: bootstrap | measured}
                                                      + tail_common_penalty (6.3.34, optional; absent = 1.0)

ONE READER FOR BOTH GATES, in the form `cue_fold` set: `Conformance` (validate) and `compile_v63` (compile)
ask this module, so an author is told one thing wherever they ask. Refused from 6.3.31:

  * `value`            the flag or a genre override is outside `subj | obj | off`;
  * `unmastered_seat`  `subj`/`obj` names a seat that does not resolve to EXACTLY ONE type with a
                       `master_data` declaration — zero, or two or more (R8b). The OTHER seat may carry
                       several types: the vote goes toward each of them and pooled typing decides;
  * `undirected`       the flag is on for a `direction: undirected` predicate (the deprecated `symmetric`
                       alias included): a mastered head seat has no meaning without direction;
  * `factor`           a factor is not `{value, lineage}`, its value is non-finite or outside [0, 1], or
                       its lineage is outside `bootstrap | measured`; or a flag is on and the instance
                       declares no `embedded_master_factors` (core holds no factor value);
  * `genre`            a `by_genre` key is not a genre id of record, a genre map is not a map, or a factor
                       override names an unknown factor.

A genre override that turns the flag on is checked against the same seat and direction rules as the base
flag. Below 6.3.31 the fields do not exist: `later_slots` refuses each by name (`declared_since`), and
`problems` returns nothing there, so every landed instance compiles to the bytes it compiled to before.
"""

from __future__ import annotations

import math
from pathlib import Path

import yaml

from . import direction as direction_mod
from . import model_labels as model_labels_mod

SLOT = "embedded_master"
GENRE_SLOT = "embedded_master_by_genre"
FACTORS_SLOT = "embedded_master_factors"
FACTORS = ("naked_bound", "common_alias_penalty")
OPTIONAL_FACTORS = ("tail_common_penalty",)
V6334 = (6, 3, 34)
FACTOR_BY_GENRE = "by_genre"
VALUES = ("subj", "obj", "off")
LINEAGES = ("bootstrap", "measured")
MASTER_SLOT = "master_data"
V6331 = (6, 3, 31)
RULING = ("PRD-139 r3; ADR-106/107 amendment D14 (kgspin-core 1bc360a9d); CTO rulings R8b/R8c; "
          "sprint-prd139-embedded-master-claim-20261030")

BAD_VALUE = "validator.embedded_master.value"
UNMASTERED_SEAT = "validator.embedded_master.unmastered_seat"
UNDIRECTED = "validator.embedded_master.undirected"
BAD_FACTOR = "validator.embedded_master.factor"
BAD_GENRE = "validator.embedded_master.genre"

GENRES = Path(__file__).resolve().parents[2] / "references" / "genres"


def _version(doc: dict) -> tuple[int, ...]:
    return model_labels_mod._version(doc)


def applies(doc: dict) -> bool:
    version = _version(doc)
    return bool(version) and version >= V6331


def genre_ids(genres_dir: Path = GENRES) -> frozenset[str]:
    """Genre ids of record: `identity.name` of each `references/genres/*.GENRE-*.yaml`. Candidates
    (`genres/candidates/`) are not of record."""
    out = set()
    for path in sorted(Path(genres_dir).glob("*.GENRE-*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        out.add(str((doc.get("identity") or {}).get("name") or path.name.split(".")[0]))
    return frozenset(out)


def _seat_types(doc: dict, names: object) -> list[str]:
    """The domain types a seat resolves to: a domain type stands for itself, a parent for its children."""
    ontology = (doc or {}).get("ontology") or {}
    out: list[str] = []
    for name in names if isinstance(names, list) else []:
        body = ontology.get(name)
        if isinstance(body, dict):
            out.extend(t for t, spec in body.items() if str(t).isupper() and isinstance(spec, dict))
        else:
            out.append(str(name))
    return list(dict.fromkeys(out))


def mastered_types(doc: dict) -> set[str]:
    """Every domain type that declares a non-empty `master_data`."""
    return {name for _, name, spec in model_labels_mod.types(doc) if spec.get(MASTER_SLOT)}


def _seat_problem(doc: dict, rel: str, spec: dict, value: str, where: str) -> list[str]:
    """`unmastered_seat` and `undirected` for one flag that is on."""
    out: list[str] = []
    seat_key = "subject_types" if value == "subj" else "object_types"
    seat = _seat_types(doc, spec.get(seat_key))
    mastered = sorted(t for t in seat if t in mastered_types(doc))
    if len(mastered) != 1:
        out.append(f"{UNMASTERED_SEAT} {where} is {value!r}, and the {seat_key} seat {seat} resolves to "
                   f"{len(mastered)} type(s) with a `{MASTER_SLOT}` declaration {mastered}; the flagged seat "
                   "must resolve to EXACTLY ONE (R8b) — the other seat may carry several")
    if direction_mod.effective(spec) == direction_mod.UNDIRECTED:
        out.append(f"{UNDIRECTED} {where} is {value!r} on an undirected predicate; a mastered head seat has "
                   "no meaning without direction")
    return out


def _factor_problems(where: str, record: object) -> list[str]:
    if not (isinstance(record, dict) and set(record) == {"value", "lineage"}):
        return [f"{BAD_FACTOR} {where} is {record!r}; a factor is exactly {{value, lineage}}"]
    out: list[str] = []
    value = record["value"]
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not 0 <= value <= 1:
        out.append(f"{BAD_FACTOR} {where}.value is {value!r}; the schema declares a finite number in [0, 1] "
                   "(0 = the family votes nothing for that genre, R8c)")
    if record["lineage"] not in LINEAGES:
        out.append(f"{BAD_FACTOR} {where}.lineage is {record['lineage']!r}; the schema declares "
                   f"{list(LINEAGES)}")
    return out


def _flags(doc: dict, genres: frozenset[str]) -> tuple[list[str], bool]:
    """Every flag problem, and whether any flag (base or genre override) is on."""
    out: list[str] = []
    on = False
    for rel, spec in model_labels_mod.relationships(doc):
        where = f"relationships.{rel}.{SLOT}"
        if SLOT in spec:
            value = spec[SLOT]
            if not (isinstance(value, str) and value in VALUES):
                out.append(f"{BAD_VALUE} {where} is {value!r}; the schema declares exactly {list(VALUES)} "
                           "(absent = off)")
            elif value != "off":
                on = True
                out.extend(_seat_problem(doc, rel, spec, value, where))
        if GENRE_SLOT in spec:
            gwhere = f"relationships.{rel}.{GENRE_SLOT}"
            overrides = spec[GENRE_SLOT]
            if not isinstance(overrides, dict):
                out.append(f"{BAD_GENRE} {gwhere} is {overrides!r}; the schema declares a map "
                           "<GENRE_ID> -> subj | obj | off")
                continue
            for genre, value in overrides.items():
                at = f"{gwhere}.{genre}"
                if genre not in genres:
                    out.append(f"{BAD_GENRE} {at}: {genre!r} is not a genre id of record {sorted(genres)}")
                if not (isinstance(value, str) and value in VALUES):
                    out.append(f"{BAD_VALUE} {at} is {value!r}; the schema declares exactly {list(VALUES)}")
                elif value != "off":
                    on = True
                    out.extend(_seat_problem(doc, rel, spec, value, at))
    return out, on


def _known_factors(doc: dict) -> tuple[str, ...]:
    return FACTORS + (OPTIONAL_FACTORS if _version(doc) >= V6334 else ())


def _factors(doc: dict, genres: frozenset[str], on: bool) -> list[str]:
    if FACTORS_SLOT not in doc:
        return ([f"{BAD_FACTOR} {FACTORS_SLOT} is absent and a predicate turns `{SLOT}` on; core holds no "
                 f"factor value, so declare both {list(FACTORS)} (bootstrap {{value: 0.5, lineage: "
                 "bootstrap}})"] if on else [])
    block = doc[FACTORS_SLOT]
    if not isinstance(block, dict):
        return [f"{BAD_FACTOR} {FACTORS_SLOT} is {block!r}; the schema declares a map of "
                f"{list(FACTORS) + [FACTOR_BY_GENRE]}"]
    out: list[str] = []
    for name in FACTORS:
        if name not in block:
            out.append(f"{BAD_FACTOR} {FACTORS_SLOT}.{name} is absent; both factors are declared together")
        else:
            out.extend(_factor_problems(f"{FACTORS_SLOT}.{name}", block[name]))
    known = _known_factors(doc)
    for name in known[len(FACTORS):]:
        if name in block:
            out.extend(_factor_problems(f"{FACTORS_SLOT}.{name}", block[name]))
    if FACTOR_BY_GENRE in block:
        overrides = block[FACTOR_BY_GENRE]
        where = f"{FACTORS_SLOT}.{FACTOR_BY_GENRE}"
        if not isinstance(overrides, dict):
            return out + [f"{BAD_GENRE} {where} is {overrides!r}; the schema declares a map <GENRE_ID> -> "
                          f"{{{', '.join(n + '?' for n in known)}}}"]
        for genre, body in overrides.items():
            at = f"{where}.{genre}"
            if genre not in genres:
                out.append(f"{BAD_GENRE} {at}: {genre!r} is not a genre id of record {sorted(genres)}")
            if not isinstance(body, dict):
                out.append(f"{BAD_GENRE} {at} is {body!r}; a genre override is a map of {list(known)}")
                continue
            for name, record in body.items():
                if name not in known:
                    out.append(f"{BAD_GENRE} {at}.{name}: unknown factor; the factors are {list(known)}")
                else:
                    out.extend(_factor_problems(f"{at}.{name}", record))
    return out


def problems(doc: dict, *, genres_dir: Path = GENRES) -> list[str]:
    """Everything either gate refuses for the embedded-master claim. Empty below 6.3.31."""
    if not applies(doc):
        return []
    genres = genre_ids(genres_dir)
    out, on = _flags(doc, genres)
    return out + _factors(doc, genres, on)


def declares(doc: dict) -> bool:
    """Whether the instance writes any of the 6.3.31 embedded-master keys."""
    return FACTORS_SLOT in (doc or {}) or any(
        SLOT in spec or GENRE_SLOT in spec for _, spec in model_labels_mod.relationships(doc))
