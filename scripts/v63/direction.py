"""Schema v6.3.27's predicate direction — the refusals both gates share, and the `symmetric` alias.

Relation direction is decided by the predicate's definition, and compile refuses a predicate that leaves it
unsaid.

  relationships.<REL_NAME>.direction   enum directed | undirected, BOOTSTRAP_ONLY, REQUIRED on every
                                       predicate from 6.3.27
  relationships.<REL_NAME>.symmetric   the deprecated ALIAS: legal through 6.3.27, where the compiler
                                       maps true -> undirected and false -> directed with a deprecation
                                       note; refused from the version its scheduled deprecation names

ONE READER FOR BOTH GATES, in the form `co_member` set: `Conformance` (validate) and `compile_v63`
(compile) ask this module, so an author is told one thing wherever they ask. Refused from 6.3.27:

  * a `direction` outside `directed | undirected` (exact words: an undirected predicate is written
    once in canonical order by core, so a coerced value would change which edges exist);
  * a predicate with NEITHER `direction` nor `symmetric` (the direction design: "compile-time refusal when
    absent, as for families");
  * `symmetric` that is not a boolean, or one that DISAGREES with a `direction` beside it;
  * `protagonist_role` on an undirected predicate (an inert lever: a lever that
    moves nothing — an undirected edge has no side for the protagonist to take);
  * `symmetric` at or after the version `legacy_key_index.deprecation_scheduled` names (6.3.28).

Below 6.3.27 `direction` does not exist: `later_slots` refuses it by name, and `problems` returns
nothing there — every landed instance compiles to the bytes it compiled to before.

THE SCHEDULE IS READ, NOT WRITTEN. The refusal version comes from the archived dictionary: its
`legacy_key_index.deprecation_scheduled` entry for `symmetric` (the first archive that declares one) or,
in an archive where the deprecation has taken effect (6.3.48, the only one this package ships), its
`legacy_key_index.deprecated` entry. The scheduled entry also carries the alias map; the deprecated entry
states the same map in its reason (`symmetric: true` is `direction: undirected`, `false` is `directed`),
which is `ALIAS_MAP` here.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from . import deprecations
from . import model_labels as model_labels_mod

SLOT = "direction"
ALIAS = "symmetric"
VALUES = ("directed", "undirected")
UNDIRECTED = "undirected"
ROLE = "protagonist_role"
V6327 = (6, 3, 27)
ADR = "relation direction is declared by definition"
SECTION = "deprecation_scheduled"
TAKEN_EFFECT = "deprecated"
#: the alias map the 6.3.48 `deprecated` entry states in its reason
ALIAS_MAP = {True: "undirected", False: "directed"}

BAD_VALUE = "validator.direction.value"
MISSING = "validator.direction.missing"
BAD_ALIAS = "validator.symmetric.value"
DISAGREES = "validator.direction.disagrees_with_symmetric"
ROLE_ON_UNDIRECTED = "validator.protagonist_role.undirected"
ALIAS_RETIRED = "validator.symmetric.deprecated"
ALIAS_NOTE = "compile.symmetric.alias"


def _vkey(raw: str) -> tuple[int, ...]:
    parts = str(raw or "").strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else ()


@lru_cache(maxsize=4)
def _scheduled(archive_dir: str) -> tuple[tuple[int, ...], str, dict] | None:
    """`(refused_from, path, {True: direction, False: direction})` for the alias, or None.

    Read from the FIRST archived dictionary whose `legacy_key_index.deprecation_scheduled` names
    the alias — the version that scheduled it. Later archives carry the entry forward (the index
    accumulates) or move it into `deprecated:`; either way the first declaration is the schedule.
    """
    archive = Path(archive_dir)
    versions = sorted((_vkey(p.stem), p.stem.lstrip("v")) for p in archive.glob("v6.3.*.yaml")
                      if _vkey(p.stem))
    for key, version in versions:
        if key < V6327:
            continue
        index = deprecations.index_for(version, archive)
        for entry in index.get(SECTION) or ():
            if isinstance(entry, dict) and entry.get("key") == ALIAS:
                alias = {str(k).lower(): str(v) for k, v in (entry.get("alias") or {}).items()}
                mapping = {True: alias.get("true"), False: alias.get("false")}
                if set(mapping.values()) != set(VALUES):
                    raise deprecations.DeprecationDefect(
                        f"legacy_key_index.{SECTION} ({ALIAS}) in v{version} maps {alias!r}; it must "
                        f"map true and false onto exactly {list(VALUES)}")
                return _vkey(entry.get("since")), str(entry.get("path") or ""), mapping
        for entry in index.get(TAKEN_EFFECT) or ():
            if isinstance(entry, dict) and entry.get("key") == ALIAS:
                return _vkey(entry.get("since")), str(entry.get("path") or ""), dict(ALIAS_MAP)
    return None


def schedule(archive_dir: Path | str = deprecations.ARCHIVE) -> tuple[tuple[int, ...], str, dict]:
    """The alias schedule, refusing when no archive declares one at or after 6.3.27."""
    found = _scheduled(str(archive_dir))
    if found is None:
        raise deprecations.DeprecationDefect(
            f"no archived dictionary from 6.3.27 declares `legacy_key_index.{SECTION}` for "
            f"`{ALIAS}`, so the alias has no mapping and no refusal date. Rebuild the archive "
            "(`scripts/derived/schema_archive.py build`).")
    return found


def _version(doc: dict) -> tuple[int, ...]:
    return model_labels_mod._version(doc)


def applies(doc: dict) -> bool:
    version = _version(doc)
    return bool(version) and version >= V6327


def effective(spec: dict, *, archive_dir: Path | str = deprecations.ARCHIVE) -> str | None:
    """The predicate's direction: its own `direction` when legal, else the alias's mapping."""
    value = spec.get(SLOT)
    if isinstance(value, str) and value in VALUES:
        return value
    if isinstance(spec.get(ALIAS), bool):
        return schedule(archive_dir)[2][spec[ALIAS]]
    return None


def problems(doc: dict, *, archive_dir: Path | str = deprecations.ARCHIVE) -> list[str]:
    """Everything either gate refuses for `direction` / `symmetric` / `protagonist_role`. Empty
    below 6.3.27 (`later_slots` owns the `direction` refusal there)."""
    if not applies(doc):
        return []
    refused_from, alias_path, mapping = schedule(archive_dir)
    version = _version(doc)
    out: list[str] = []
    for rel, spec in model_labels_mod.relationships(doc):
        where = f"relationships.{rel}"
        has_dir, has_alias = SLOT in spec, ALIAS in spec
        value, alias = spec.get(SLOT), spec.get(ALIAS)
        if has_dir and not (isinstance(value, str) and value in VALUES):
            out.append(f"{BAD_VALUE} {where}.{SLOT} is {value!r}; the schema declares exactly "
                       f"{list(VALUES)}. An undirected predicate is written ONCE in "
                       "canonical order, so a coerced value would change which edges exist")
        if has_alias and version >= refused_from:
            out.append(f"{ALIAS_RETIRED} {where}.{ALIAS} is legal through the version before "
                       f"{'.'.join(map(str, refused_from))} only ({alias_path}; "
                       f"legacy_key_index.{SECTION}). Write `{SLOT}: "
                       f"{mapping.get(alias) if isinstance(alias, bool) else '<directed|undirected>'}` "
                       "and remove it")
        elif has_alias and not isinstance(alias, bool):
            out.append(f"{BAD_ALIAS} {where}.{ALIAS} is {alias!r}; the deprecated alias is a boolean "
                       f"(true -> {mapping[True]}, false -> {mapping[False]}). Write `{SLOT}` instead")
        elif (has_alias and isinstance(value, str) and value in VALUES
              and mapping[alias] != value):
            out.append(f"{DISAGREES} {where} declares `{SLOT}: {value}` and `{ALIAS}: "
                       f"{str(alias).lower()}`, which means `{SLOT}: {mapping[alias]}`. One "
                       f"predicate has one direction; remove `{ALIAS}` (deprecated)")
        if not has_dir and not has_alias:
            out.append(f"{MISSING} {where} declares no `{SLOT}`. From 6.3.27 every predicate states "
                       f"whether it is {' or '.join(VALUES)} by definition (the bootstrap "
                       "emits it for every predicate; compile refuses it absent, as for families)")
        direction = effective(spec, archive_dir=archive_dir)
        if direction == UNDIRECTED and spec.get(ROLE) is not None:
            out.append(f"{ROLE_ON_UNDIRECTED} {where}.{ROLE} is {spec.get(ROLE)!r} on an UNDIRECTED "
                       f"predicate: both orders are one edge, so there is no side for the protagonist "
                       f"to take and the lever moves nothing. Remove it")
    return out


def alias_notes(doc: dict, *, archive_dir: Path | str = deprecations.ARCHIVE) -> list[str]:
    """The deprecation note for every predicate whose direction the compiler DERIVED from the alias."""
    if not applies(doc):
        return []
    refused_from, _, mapping = schedule(archive_dir)
    derived = [(rel, mapping[spec[ALIAS]]) for rel, spec in model_labels_mod.relationships(doc)
               if SLOT not in spec and isinstance(spec.get(ALIAS), bool)]
    if not derived:
        return []
    listed = ", ".join(f"{rel} -> {d}" for rel, d in derived)
    return [f"{ALIAS_NOTE} `{ALIAS}` is DEPRECATED ({ADR}): {len(derived)} predicate(s) carry no "
            f"`{SLOT}`, so it was DERIVED from `{ALIAS}` ({listed}). The alias is refused from "
            f"{'.'.join(map(str, refused_from))}; the bootstrap writes `{SLOT}` instead"]


def compiled(doc: dict, spec: dict, *, archive_dir: Path | str = deprecations.ARCHIVE
             ) -> tuple[str | None, object]:
    """`(direction, symmetric)` as the ARTIFACT carries them.

    Below 6.3.27: `(None, spec.get("symmetric"))` — no `direction` key, the alias carried exactly as
    before. From 6.3.27: the effective direction, and `symmetric` KEPT beside it (core e78e5002f
    reads `symmetric` into the anchor-scan view and the agentic prompt until its direction work reads
    `direction`). An instance that writes the alias keeps its own value (byte-identity); one that
    writes only `direction` gets the alias derived from it, so a current core reading the old key
    sees the same predicate.
    """
    if not applies(doc):
        return None, spec.get(ALIAS)
    direction = effective(spec, archive_dir=archive_dir)
    alias = spec[ALIAS] if ALIAS in spec else (direction == UNDIRECTED)
    return direction, alias
