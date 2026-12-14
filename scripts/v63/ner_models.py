"""Declared, pinned NER models (schema v6.3.29) — the one reader both gates share.

    python -m scripts.v63.ner_models check-registry
    python -m scripts.v63.ner_models check INSTANCE.yaml [...]

THREE THINGS, one module, so `Conformance` (validate), `compile_v63` (compile) and the genre gate
are told one thing wherever an author asks (the `seeding_floor` / `co_member` form):

  1. THE REGISTRY, `references/ner_models.yaml` (the `references/normalizers.yaml` precedent): the
     models a bundle or genre may pin, each with its artifact hash, language, permitted roles, the
     label set read from the model itself, its load overrides and their hash, and its licence and
     attribution notice. `registry_problems` refuses an entry that is not fully pinned, and above all
     one with no `license` or no `attribution_notice` (every model the registry names must carry its licence terms).

  2. THE DECLARATION — the bundle's top-level `ner_models` and a genre's `ner_models_override`, the
     same shape: `{merge: vote | priority, models: [entry, ...]}`. `declaration_problems` refuses:

       ner_models.unregistered          `name@version` is not in the registry
       ner_models.version_unpinned      a range, `latest`, `3.8` — not MAJOR.MINOR.PATCH
       ner_models.artifact_sha256       missing, or not the registry entry's
       ner_models.language              not the registry entry's
       ner_models.roles                 not a non-empty subset of [syntax, ner] AND of the entry's roles
       ner_models.load_overrides        not the registry entry's (value, or an override it does not list)
       ner_models.overrides_sha256      missing, or not the registry entry's
       ner_models.registry_entry        the pinned registry entry is itself defective (no licence ...)
       ner_models.label_map             incomplete; an unknown model label; a target outside the parent
                                        vocabulary that the model does not register; a
                                        target `OTHER`; a map on an entry with no `ner` role
       ner_models.dangling_parent       a target that is not a parent of the domain's ontology
       ner_models.syntax                zero, or two or more, `syntax` models for one language
       ner_models.merge                 absent with two or more `ner` models, or not vote | priority
       ner_models.duplicate             one model declared twice
       ner_models.missing               a v6.3.29+ bundle with no `ner_models` (kgspin-core refuses an
                                        artifact without the block: there is no in-code default model)

  3. THE RESERVED PARENT `OTHER` — no NER model may type into it, so every sub-type must name a
     non-NER typing mechanism. `other_problems` refuses:

       ontology.OTHER.no_typing_mechanism   a sub-type with none of: anchors (own or the OTHER
                                            parent's), `structured_fields`, a relationship seat
                                            (`subject_types` / `object_types`), `agentic_only: true`
       ontology.OTHER.gliner_alias          a `gliner_label_aliases` key that is an OTHER sub-type
                                            (GLiNER is NER)
       ontology.OTHER.model_label           a `model_label` on an OTHER sub-type (the plain_set
                                            analogue of the alias; `model_labels` exempts OTHER
                                            sub-types from plain_set's every-type-has-a-label rule)
       ontology.<P>.<T>.<slot>.outside_other   `agentic_only` / `structured_fields` on a type that is
                                            not under OTHER (a declaration that moves nothing)

THE PARENT VOCABULARY IS VERSION-GATED and READ FROM THE REGISTRY: the 18 en_core_web_sm labels at
every version, the reserved `OTHER` (and any `ruled` row; none today) from 6.3.29. This module names no
parent and no model: which exist is registry content.

MODEL PARENTS ARE DERIVED, NEVER WRITTEN: a parent beyond that static set is
legal only when a declared `ner` model REGISTERS the label (its registry `labels`) and the declaration's
`label_map` targets it — `model_parents`, over the domain set and every eligible genre override. `OTHER`
and `drop` are never derived. A bundle that declares no such model admits no such parent.

Below 6.3.29 nothing here applies: `later_slots` refuses `ner_models` by name, and `parent_vocabulary`
returns the base set — every landed instance validates and compiles exactly as before.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "references" / "ner_models.yaml"
GENRES = REPO / "references" / "genres"

SLOT = "ner_models"
GENRE_SLOT = "ner_models_override"
OTHER = "OTHER"
DROP = "drop"
ROLES = ("syntax", "ner")
MERGES = ("vote", "priority")
AGENTIC_ONLY = "agentic_only"
STRUCTURED_FIELDS = "structured_fields"
V6329 = (6, 3, 29)
RULING = "NER models are declared and pinned in references/ner_models.yaml"

#: A PINNED version: exactly MAJOR.MINOR.PATCH (the normalizer registry's rule).
PINNED = re.compile(r"^\d+\.\d+\.\d+$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
NAME = re.compile(r"^[a-z][a-z0-9_]*$")
LANGUAGE = re.compile(r"^[a-z]{2}$")
#: The fields a DECLARATION entry may carry. Licence and notice are the REGISTRY's, copied by the
#: compiler — an instance never restates them, so it can never disagree with them.
ENTRY_FIELDS = ("name", "version", "artifact_sha256", "language", "roles", "load_overrides",
                "overrides_sha256", "label_map")
REQUIRED_FIELDS = ("name", "version", "artifact_sha256", "language", "roles", "load_overrides",
                   "overrides_sha256")
#: The registry fields copied into the compiled artifact, after the declaration's own.
CARRIED_REGISTRY_FIELDS = ("artifact_url", "artifact_kind", "labels", "license", "attribution_notice",
                           "attribution_notice_sha256")
#: Registry fields carried only from a schema version on, so every compiled artifact below it keeps its bytes
#: (`scripts/ci/reproduce_bundles.py` recompiles each landed bundle; the newest checked-in compiled artifact that
#: carries `ner_models` is 6.3.42). `label_kinds`: {label: {kind: entity | metadata, definition}} over every label
#: of the model, read by the bootstrap; carried when the registry entry has it. No new schema version: 6.3.46 is the
#: newest archived version and no checked-in compiled artifact is at it.
V6346 = (6, 3, 46)
VERSIONED_CARRIED_REGISTRY_FIELDS = (("label_kinds", V6346),)


def overrides_sha256(overrides: object) -> str:
    """The digest the registry header names; kgspin-core's loader computes the same one."""
    return hashlib.sha256(json.dumps(overrides, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def canonical_digest(block: object) -> str:
    return hashlib.sha256(json.dumps(block, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def _version_of(raw: object) -> tuple[int, ...]:
    parts = str(raw or "").strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else ()


def version(doc: dict) -> tuple[int, ...]:
    return _version_of(((doc or {}).get("identity") or {}).get("bundle_schema_version"))


# ---------------------------------------------------------------------------------------------
# 1. the registry
# ---------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _load(path: str) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def registry(path: Path | str = REGISTRY) -> dict:
    return _load(str(path))


def entries(path: Path | str = REGISTRY) -> dict[tuple[str, str], dict]:
    return {(str(e.get("name")), str(e.get("version"))): e
            for e in registry(path).get("models") or [] if isinstance(e, dict)}


def parent_vocabulary(at: tuple[int, ...] | str | None = None, *,
                      path: Path | str = REGISTRY) -> frozenset[str]:
    """The closed parent tier at schema version `at` (None = the newest the registry knows)."""
    if isinstance(at, str):
        at = _version_of(at)
    vocab = registry(path).get("parent_vocabulary") or {}
    out = set((vocab.get("base") or {}).get("parents") or [])
    for row in list(vocab.get("ruled") or []) + list(vocab.get("reserved") or []):
        since = _version_of(row.get("since"))
        if at is None or (since and at >= since):
            out.add(str(row.get("parent")))
    return frozenset(out)


def reserved_parents(path: Path | str = REGISTRY) -> frozenset[str]:
    vocab = registry(path).get("parent_vocabulary") or {}
    return frozenset(str(r.get("parent")) for r in vocab.get("reserved") or [])


def _model_parents(labels: object, label_map: object) -> set[str]:
    """The parents ONE `ner` entry derives — the targets of its `label_map` that are labels the
    model itself registers. `drop` and `OTHER` (the reserved parent) are never derived."""
    own = {str(x) for x in labels or []} if isinstance(labels, list) else set()
    if not isinstance(label_map, dict):
        return set()
    return {str(t) for t in label_map.values() if str(t) not in (DROP, OTHER) and str(t) in own}


def model_parents(block: object, *, registry_path: Path | str = REGISTRY) -> frozenset[str]:
    """Every parent a `ner_models` declaration (or a compiled block with `by_genre`) derives, read WITHOUT
    validating it — `declaration_problems` still refuses a malformed block. Labels are the REGISTRY's for
    the pinned `name@version`; an unregistered entry derives nothing. Absent block: none. A target already
    in the static vocabulary (base, ruled, reserved) is not a derived parent (core's `_model_parents`)."""
    if not isinstance(block, dict):
        return frozenset()
    known = entries(registry_path)
    static = parent_vocabulary(None, path=registry_path)
    by_genre = block.get("by_genre") if isinstance(block.get("by_genre"), dict) else {}
    sets = [block] + [g for g in by_genre.values() if isinstance(g, dict)]
    out: set[str] = set()
    for one in sets:
        for entry in one.get("models") or []:
            if not (isinstance(entry, dict) and "ner" in (entry.get("roles") or [])):
                continue
            reg = known.get((str(entry.get("name")), str(entry.get("version"))))
            if reg is not None:
                out |= _model_parents(reg.get("labels"), entry.get("label_map"))
    return frozenset(out - static)


def declared_model_parents(doc: dict, *, registry_path: Path | str = REGISTRY,
                           genres_dir: Path = GENRES) -> frozenset[str]:
    """The parents a BUNDLE's declared models derive: its own `ner_models` and the
    `ner_models_override` of every genre of record that lists its domain (each replaces the domain
    set for that genre's documents, so its models are this bundle's models too)."""
    if not isinstance(doc, dict):
        return frozenset()
    out = set(model_parents(doc.get(SLOT), registry_path=registry_path))
    identity = doc.get("identity") if isinstance(doc.get("identity"), dict) else {}
    domain = str(identity.get("domain") or identity.get("name") or "")
    if domain:
        for _name, _path, gdoc in eligible_overrides(domain, genres_dir):
            out |= model_parents(gdoc.get(GENRE_SLOT), registry_path=registry_path)
    return frozenset(out)


def entry_problems(entry: dict) -> list[str]:
    """Every defect of ONE registry entry (refused at the registry and at every bundle pinning it)."""
    who = f"{entry.get('name')}@{entry.get('version')}"
    out: list[str] = []
    if not NAME.match(str(entry.get("name") or "")):
        out.append(f"{who}: name is not lower_snake")
    if not PINNED.match(str(entry.get("version") or "")):
        out.append(f"{who}: version is not pinned (MAJOR.MINOR.PATCH)")
    if not SHA256.match(str(entry.get("artifact_sha256") or "")):
        out.append(f"{who}: artifact_sha256 is not 64 lowercase hex")
    if not str(entry.get("artifact_url") or "").startswith("https://"):
        out.append(f"{who}: artifact_url is not an https URL")
    if not LANGUAGE.match(str(entry.get("language") or "")):
        out.append(f"{who}: language is not an ISO 639-1 code")
    roles = entry.get("roles")
    if not (isinstance(roles, list) and roles and set(roles) <= set(ROLES) and len(set(roles)) == len(roles)):
        out.append(f"{who}: roles {roles!r} is not a non-empty subset of {list(ROLES)}")
    labels = entry.get("labels")
    if "ner" in (roles or []) and not (isinstance(labels, list) and labels
                                         and all(isinstance(x, str) and x for x in labels)
                                         and len(set(labels)) == len(labels)):
        out.append(f"{who}: a `ner` model needs its label set, read from the model")
    overrides = entry.get("load_overrides")
    if not isinstance(overrides, dict):
        out.append(f"{who}: load_overrides is not a mapping (write {{}} for none)")
    elif entry.get("overrides_sha256") != overrides_sha256(overrides):
        out.append(f"{who}: overrides_sha256 is not the digest of its load_overrides")
    if not str(entry.get("license") or "").strip():
        out.append(f"{who}: no `license` — mandatory on every registry entry")
    notice = entry.get("attribution_notice")
    if not (isinstance(notice, str) and notice.strip()):
        out.append(f"{who}: no `attribution_notice` — mandatory on every registry entry "
                   "(every model the registry names must carry its licence terms)")
    elif entry.get("attribution_notice_sha256") != hashlib.sha256(notice.encode("utf-8")).hexdigest():
        out.append(f"{who}: attribution_notice does not hash to attribution_notice_sha256 "
                   "(the notice must travel verbatim)")
    return out


def registry_problems(path: Path | str = REGISTRY) -> list[str]:
    doc = registry(path)
    out: list[str] = []
    seen: set[tuple[str, str]] = set()
    for entry in doc.get("models") or []:
        key = (str(entry.get("name")), str(entry.get("version")))
        if key in seen:
            out.append(f"{key[0]}@{key[1]}: listed twice")
        seen.add(key)
        out.extend(entry_problems(entry))
    vocab = doc.get("parent_vocabulary") or {}
    base = (vocab.get("base") or {}).get("parents") or []
    if not base:
        out.append("parent_vocabulary.base.parents is empty")
    for row in list(vocab.get("ruled") or []) + list(vocab.get("reserved") or []):
        if not (row.get("parent") and _version_of(row.get("since")) and row.get("ruling")):
            out.append(f"parent_vocabulary row {row!r}: a parent joins with `since` and a `ruling`, "
                       "never by an author")
    return out


# ---------------------------------------------------------------------------------------------
# 2. the declaration (bundle `ner_models`, genre `ner_models_override`)
# ---------------------------------------------------------------------------------------------

#: schema 6.3.48: `ner_models.dependency_roles` is a key of the declaration
DEPENDENCY_ROLES_FROM = (6, 3, 48)


def ontology_parents(doc: dict) -> set[str]:
    return {str(k) for k, v in ((doc or {}).get("ontology") or {}).items()
            if str(k).isupper() and isinstance(v, dict)}


def declaration_problems(block: object, *, where: str, at: tuple[int, ...] | None,
                         parents: set[str] | None = None,
                         registry_path: Path | str = REGISTRY) -> list[str]:
    """Every refusal for one declaration. `parents` = the domain ontology's parents, for the
    dangling-parent check (None for a genre judged without a domain)."""
    if not isinstance(block, dict):
        return [f"ner_models.shape {where} is {type(block).__name__}; the schema declares "
                f"{{merge: {' | '.join(MERGES)}, models: [model records]}}"]
    out: list[str] = []
    keys = ("merge", "models") + (("dependency_roles",) if at and tuple(at) >= DEPENDENCY_ROLES_FROM else ())
    for key in block:
        if key not in keys:
            out.append(f"ner_models.shape {where}.{key}: unknown key ({' | '.join(keys)})")
    models = block.get("models")
    if not (isinstance(models, list) and models):
        return out + [f"ner_models.shape {where}.models must be a non-empty list of model records"]
    known = entries(registry_path)
    vocab = parent_vocabulary(at, path=registry_path)
    reserved = reserved_parents(registry_path)
    syntax_by_language: dict[str, list[str]] = {}
    ner_count = 0
    seen: set[str] = set()
    for i, entry in enumerate(models):
        at_ = f"{where}.models[{i}]"
        if not isinstance(entry, dict):
            out.append(f"ner_models.shape {at_} is not a mapping")
            continue
        name, ver = str(entry.get("name") or ""), str(entry.get("version") or "")
        who = f"{at_} ({name}@{ver})"
        for key in entry:
            if key not in ENTRY_FIELDS:
                out.append(f"ner_models.shape {who}: unknown field `{key}` — licence and notice are "
                           "the registry's, copied by the compiler")
        missing = [f for f in REQUIRED_FIELDS if f not in entry]
        if missing:
            out.append(f"ner_models.shape {who}: missing {missing} — every pin is explicit")
        if name in seen:
            out.append(f"ner_models.duplicate {who}: declared twice")
        seen.add(name)
        if not PINNED.match(ver):
            out.append(f"ner_models.version_unpinned {who}: version {ver!r} is not pinned "
                       "(MAJOR.MINOR.PATCH; never a range or `latest`)")
            continue
        reg = known.get((name, ver))
        if reg is None:
            out.append(f"ner_models.unregistered {who}: not in {Path(registry_path).name} — "
                       f"registered: {sorted(f'{n}@{v}' for n, v in known)}")
            continue
        for defect in entry_problems(reg):
            out.append(f"ner_models.registry_entry {who}: {defect}")
        if entry.get("artifact_sha256") != reg.get("artifact_sha256"):
            out.append(f"ner_models.artifact_sha256 {who}: {entry.get('artifact_sha256')!r} is not the "
                       f"registry's {reg.get('artifact_sha256')!r}")
        if entry.get("language") != reg.get("language"):
            out.append(f"ner_models.language {who}: {entry.get('language')!r} is not the registry's "
                       f"{reg.get('language')!r}")
        roles = entry.get("roles")
        if not (isinstance(roles, list) and roles and len(set(roles)) == len(roles)
                and set(roles) <= set(ROLES) and set(roles) <= set(reg.get("roles") or [])):
            out.append(f"ner_models.roles {who}: {roles!r} is not a non-empty subset of {list(ROLES)} "
                       f"and of the registry's {reg.get('roles')!r}")
            roles = [r for r in roles or [] if r in ROLES] if isinstance(roles, list) else []
        overrides = entry.get("load_overrides")
        if overrides != reg.get("load_overrides"):
            extra = sorted(set(overrides or {}) - set(reg.get("load_overrides") or {})) \
                if isinstance(overrides, dict) else []
            out.append(f"ner_models.load_overrides {who}: {overrides!r} is not the registry's "
                       f"{reg.get('load_overrides')!r}"
                       + (f" (not listed by the registry: {extra})" if extra else ""))
        if entry.get("overrides_sha256") != reg.get("overrides_sha256"):
            out.append(f"ner_models.overrides_sha256 {who}: {entry.get('overrides_sha256')!r} is not the "
                       f"registry's {reg.get('overrides_sha256')!r}")
        if "syntax" in roles:
            syntax_by_language.setdefault(str(entry.get("language")), []).append(name)
        label_map = entry.get("label_map")
        if "ner" not in roles:
            if label_map:
                out.append(f"ner_models.label_map {who}: an entry without the `ner` role carries no "
                           "label_map (it emits no labels)")
            continue
        ner_count += 1
        if not isinstance(label_map, dict):
            out.append(f"ner_models.label_map {who}: a `ner` entry declares a label_map naming every "
                       f"label of the model {reg.get('labels')!r} (map a label to `drop` to drop it)")
            continue
        labels = list(reg.get("labels") or [])
        absent = [x for x in labels if x not in label_map]
        unknown = sorted(str(x) for x in label_map if x not in labels)
        if absent:
            out.append(f"ner_models.label_map {who}: incomplete — {absent} not mapped. Every label of "
                       "the model appears; dropping one is explicit (`drop`), never a silent default")
        if unknown:
            out.append(f"ner_models.label_map {who}: {unknown} are not labels of {name}@{ver} "
                       f"(registered labels {labels})")
        for label, target in label_map.items():
            target = str(target)
            if target == DROP:
                continue
            if target in reserved:
                out.append(f"ner_models.label_map {who}: {label} -> {target} — `{target}` is the "
                           "reserved parent no NER model may type into")
            elif target not in vocab and target not in labels:
                out.append(f"ner_models.label_map {who}: {label} -> {target} — not in the closed parent "
                           f"vocabulary at this schema version {sorted(vocab)} and not a label {name}@{ver} "
                           "registers")
            elif parents is not None and target not in parents:
                out.append(f"ner_models.dangling_parent {who}: {label} -> {target} — the domain's "
                           f"ontology declares no `{target}` parent {sorted(parents)}; map it to `drop` "
                           "or declare the parent")
    for language, names in sorted(syntax_by_language.items()):
        if len(names) != 1:
            out.append(f"ner_models.syntax {where}: language {language!r} has {len(names)} `syntax` "
                       f"models {names}; exactly one owns tokenization, sentences and the dep parse")
    languages = {str(e.get("language")) for e in models if isinstance(e, dict)}
    for language in sorted(languages - set(syntax_by_language)):
        out.append(f"ner_models.syntax {where}: language {language!r} has no `syntax` model; exactly "
                   "one is declared per language")
    merge = block.get("merge")
    if merge is None and ner_count >= 2:
        out.append(f"ner_models.merge {where}: {ner_count} `ner` models and no `merge` — declare "
                   f"{' | '.join(MERGES)}")
    elif merge is not None and merge not in MERGES:
        out.append(f"ner_models.merge {where}: {merge!r} is not {' | '.join(MERGES)}")
    return out


def bundle_problems(doc: dict, *, registry_path: Path | str = REGISTRY) -> list[str]:
    """The bundle's `ner_models` (6.3.29+: REQUIRED) and the OTHER rules. Empty below 6.3.29."""
    at = version(doc)
    if not at or at < V6329:
        return []
    out: list[str] = []
    if SLOT not in doc:
        out.append(f"ner_models.missing a schema {'.'.join(map(str, at))} bundle declares `ner_models` — "
                   "kgspin-core refuses an artifact without the block (no in-code default model). The "
                   "back-compat shape is en_core_web_sm with roles [syntax, ner] and merge: vote")
    else:
        out.extend(declaration_problems(doc[SLOT], where=SLOT, at=at, parents=ontology_parents(doc),
                                        registry_path=registry_path))
    out.extend(other_problems(doc, registry_path=registry_path))
    return out


# ---------------------------------------------------------------------------------------------
# 3. the reserved parent
# ---------------------------------------------------------------------------------------------

def _seat_types(doc: dict) -> set[str]:
    out: set[str] = set()
    for rel in ((doc or {}).get("relationships") or {}).values():
        if isinstance(rel, dict):
            for key in ("subject_types", "object_types"):
                out.update(str(t) for t in rel.get(key) or [])
    return out


def other_problems(doc: dict, *, registry_path: Path | str = REGISTRY) -> list[str]:
    at = version(doc)
    if not at or at < V6329:
        return []
    out: list[str] = []
    reserved = reserved_parents(registry_path)
    ontology = (doc or {}).get("ontology") or {}
    seats = _seat_types(doc)
    other_types: set[str] = set()
    for parent, body in ontology.items():
        if not (str(parent).isupper() and isinstance(body, dict)):
            continue
        parent_anchors = body.get("anchors") or []
        for name, spec in body.items():
            if not (str(name).isupper() and isinstance(spec, dict)):
                continue
            where = f"ontology.{parent}.{name}"
            if parent not in reserved:
                for slot in (AGENTIC_ONLY, STRUCTURED_FIELDS):
                    if slot in spec:
                        out.append(f"{where}.{slot}.outside_other: `{slot}` is declared only under the "
                                   f"reserved parent(s) {sorted(reserved)} — elsewhere NER types the type "
                                   "and the declaration moves nothing")
                continue
            other_types.add(str(name))
            if "model_label" in spec:
                out.append(f"ontology.OTHER.model_label {where}.model_label: GLiNER is NER, and `{name}` sits "
                           f"under the reserved parent `{parent}` — it is never asked of GLiNER, so it carries "
                           "no model_label (plain_set does not require one here)")
            agentic = spec.get(AGENTIC_ONLY)
            if AGENTIC_ONLY in spec and not isinstance(agentic, bool):
                out.append(f"{where}.{AGENTIC_ONLY}: {agentic!r} is not a boolean")
            fields = spec.get(STRUCTURED_FIELDS)
            if STRUCTURED_FIELDS in spec:
                out.extend(_structured_field_problems(fields, f"{where}.{STRUCTURED_FIELDS}"))
            mechanisms = {
                "anchors": bool(spec.get("anchors") or parent_anchors),
                STRUCTURED_FIELDS: bool(fields) and isinstance(fields, list),
                "a relationship seat (subject_types / object_types)": name in seats,
                f"{AGENTIC_ONLY}: true": agentic is True,
            }
            if not any(mechanisms.values()):
                out.append(
                    f"ontology.OTHER.no_typing_mechanism {where}: `{name}` sits under the reserved parent "
                    f"`{parent}`, which no NER model can type, and declares no other typing mechanism. "
                    "Declare at least one of: (1) non-empty `anchors` (the parent's count); (2) "
                    f"`{STRUCTURED_FIELDS}` (a genre record field that seats the type); (3) an ent/rel "
                    "rule — the type in a relationship's `subject_types` or `object_types`; (4) "
                    f"`{AGENTIC_ONLY}: true`")
    aliases = (doc or {}).get("gliner_label_aliases")
    if isinstance(aliases, dict):
        for type_id in sorted(set(map(str, aliases)) & other_types):
            out.append(f"ontology.OTHER.gliner_alias gliner_label_aliases.{type_id}: GLiNER is NER, and "
                       f"`{type_id}` sits under the reserved parent (refused)")
    return out


def _structured_field_problems(fields: object, where: str) -> list[str]:
    if not (isinstance(fields, list) and fields):
        return [f"{where}: a non-empty list of {{genre, field}} records"]
    out = []
    genres = {p.name.split(".GENRE-")[0] for p in GENRES.glob("*.GENRE-*.yaml")}
    for i, rec in enumerate(fields):
        if not (isinstance(rec, dict) and set(rec) == {"genre", "field"}
                and all(isinstance(rec[k], str) and rec[k].strip() for k in rec)):
            out.append(f"{where}[{i}]: {rec!r} is not {{genre: <genre name>, field: <record field path>}}")
        elif rec["genre"] not in genres:
            out.append(f"{where}[{i}]: genre {rec['genre']!r} is not a genre of record {sorted(genres)}")
    return out


# ---------------------------------------------------------------------------------------------
# genres and the effective set
# ---------------------------------------------------------------------------------------------

def genre_problems(genre_doc: dict, *, at: tuple[int, ...] | None = None, parents: set[str] | None = None,
                   registry_path: Path | str = REGISTRY) -> list[str]:
    """A genre's `ner_models_override`. The genre gate judges it WITHOUT a domain (`parents` None, the
    newest parent vocabulary); a domain compile passes its own version and parents, so a dangling
    parent is refused there. Absent = nothing to check."""
    if not isinstance(genre_doc, dict) or GENRE_SLOT not in genre_doc:
        return []
    out = declaration_problems(genre_doc[GENRE_SLOT], where=GENRE_SLOT, at=at, parents=parents,
                               registry_path=registry_path)
    block = genre_doc[GENRE_SLOT]
    if isinstance(block, dict) and "merge" not in block:
        out.append(f"ner_models.merge {GENRE_SLOT}: an override declares its own `merge`")
    if not str(((genre_doc.get("identity") or {}).get("version")) or "").strip():
        out.append(f"ner_models.genre_version {GENRE_SLOT}: a genre that declares an override declares "
                   "`identity.version` — changing the override is a genre version bump")
    return out


def _resolve(block: dict, registry_path: Path | str, at: tuple[int, ...] = ()) -> dict:
    known = entries(registry_path)
    carried = CARRIED_REGISTRY_FIELDS + tuple(k for k, since in VERSIONED_CARRIED_REGISTRY_FIELDS if at >= since)
    models = []
    for entry in block.get("models") or []:
        reg = known[(str(entry["name"]), str(entry["version"]))]
        resolved = {k: entry[k] for k in ENTRY_FIELDS if k in entry}
        resolved.setdefault("label_map", {})
        resolved.update({k: reg[k] for k in carried if k in reg})
        models.append(resolved)
    out: dict = {"models": models}
    if "merge" in block:
        out["merge"] = block["merge"]
    return out


def eligible_overrides(domain: str, genres_dir: Path = GENRES) -> list[tuple[str, Path, dict]]:
    """(genre name, path, document) for every genre of record that lists `domain` as eligible and
    declares an override. Candidates (`genres/candidates/`) are not of record."""
    out = []
    for path in sorted(genres_dir.glob("*.GENRE-*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if GENRE_SLOT in doc and domain in (doc.get("eligible_domains") or []):
            out.append((str((doc.get("identity") or {}).get("name") or path.name.split(".")[0]), path, doc))
    return out


def parent_problems(doc: dict, *, registry_path: Path | str = REGISTRY,
                    genres_dir: Path = GENRES) -> list[str]:
    """The parent tier's key domain, for the COMPILE (validate reports it as the key-domain check of the
    walk, so `Conformance` does not call this — one finding per defect). From 6.3.29 only: below it the
    compiler never checked a parent, and every landed instance must compile to the bytes it did."""
    at = version(doc)
    if not at or at < V6329:
        return []
    vocab = parent_vocabulary(at, path=registry_path)
    derived = declared_model_parents(doc, registry_path=registry_path, genres_dir=genres_dir)
    return [f"ontology.parent_vocabulary ontology.{p}: not a parent of the closed vocabulary at this schema "
            f"version {sorted(vocab)} (references/ner_models.yaml) and no declared NER model derives it "
            f"(derived: {sorted(derived)}) — a new parent is a ruling or a registered model's label"
            for p in sorted(ontology_parents(doc) - vocab - derived)]


def effective(doc: dict, *, registry_path: Path | str = REGISTRY,
              genres_dir: Path = GENRES) -> tuple[dict | None, list[str]]:
    """The compiled `ner_models` block and every refusal on the way. None below 6.3.29.

    `{merge, models: [resolved], by_genre: {genre: {merge, models, genre_version, genre_sha256}},
    digest}`. `models` is the DOMAIN set, used for every document whose bound genre declares no
    override (an unlisted domain/genre pair runs, so the domain set is the default, not a fallback
    from a failed lookup). `by_genre` carries only genres that override it, each REPLACING the domain
    set wholesale (no entry-by-entry merge across two files). `digest` is sha256 over
    the canonical JSON of the other three keys — the bundle digest covers it by construction."""
    at = version(doc)
    if not at or at < V6329:
        return None, []
    problems = (parent_problems(doc, registry_path=registry_path, genres_dir=genres_dir)
                + bundle_problems(doc, registry_path=registry_path))
    if SLOT not in doc or problems:
        return None, problems
    block = _resolve(doc[SLOT], registry_path, at)
    domain = str((doc.get("identity") or {}).get("domain") or (doc.get("identity") or {}).get("name"))
    parents = ontology_parents(doc)
    by_genre: dict[str, dict] = {}
    for name, path, gdoc in eligible_overrides(domain, genres_dir):
        where = f"genre {name} ({path.name}) {GENRE_SLOT}"
        found = genre_problems(gdoc, at=at, parents=parents, registry_path=registry_path)
        if found:
            problems.extend(f"{where}: {p}" for p in found)
            continue
        resolved = _resolve(gdoc[GENRE_SLOT], registry_path, at)
        resolved["genre_version"] = str((gdoc.get("identity") or {}).get("version"))
        resolved["genre_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        by_genre[name] = resolved
    if problems:
        return None, problems
    block["by_genre"] = by_genre
    block["digest"] = canonical_digest({k: block[k] for k in ("merge", "models", "by_genre") if k in block})
    return block, []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check-registry")
    check = sub.add_parser("check")
    check.add_argument("paths", nargs="+", type=Path)
    args = ap.parse_args(argv)
    if args.cmd == "check-registry":
        found = registry_problems()
        print("ok      references/ner_models.yaml" if not found else "REFUSED references/ner_models.yaml")
        for p in found:
            print(f"    {p}")
        return 1 if found else 0
    from . import schema_floor

    failed = 0
    for path in args.paths:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(doc, dict) or not isinstance(doc.get("identity") or {}, dict):
            failed += 1
            print(f"REFUSED  {path}\n    not a bundle or genre file: the document (and its `identity`) must be a mapping")
            continue
        if "genre_schema_version" in (doc.get("identity") or {}):
            found = genre_problems(doc)
        else:
            older = schema_floor.refusal("ner_models", doc)
            found = [older] if older else effective(doc)[1]
        failed += bool(found)
        print(f"{'REFUSED' if found else 'ok     '}  {path}")
        for p in found:
            print(f"    {p}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
