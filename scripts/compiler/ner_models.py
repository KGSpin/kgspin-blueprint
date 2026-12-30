"""What a bundle says about NER models' labels (`ner_models`), the model registry, and the reserved parent `OTHER`.

The FLOW names the models a run uses (`dependencies.syntax_model`, a step's `models`). The bundle names none: it says
what the labels mean for its own types. One module, so `Conformance` (validate) and `compile` (compile) are told one
thing wherever an author asks (the `seeding_floor` / `co_member` form):

  1. THE REGISTRY, `references/ner_models.yaml` (the `references/normalizers.yaml` precedent): the models this
     repository's flows name, each with its artifact hash, language, permitted roles, the label set read from the model
     itself, its load overrides and their hash, and its licence and attribution notice. `entry_problems` refuses an
     entry that is not fully pinned, and above all one with no `license` or no `attribution_notice` (every model the
     registry names must carry its licence terms).

  2. THE BLOCK — the bundle's top-level `ner_models`, `{label_map, merge, dependency_roles}`. `declaration_problems`
     refuses:

       ner_models.shape                 not a mapping, or an unknown key; `models` is refused saying the flow names them
       ner_models.label_map             absent or not a mapping; a label no registered model emits; some but not all
                                        labels of a model; a target outside the parent vocabulary that no registered
                                        model emits; a target `OTHER`
       ner_models.dangling_parent       a target that is not a parent of the domain's ontology
       ner_models.merge                 not vote | priority (kgspin-core refuses a run whose step names two or more
                                        models when the bundle writes no `merge`)
       ner_models.missing               a bundle with no `ner_models` (kgspin-core refuses a detector's labels it has
                                        no map for)

  3. THE RESERVED PARENT `OTHER` — no NER model may type into it, so every sub-type must name a
     non-NER typing mechanism. `other_problems` refuses:

       ontology.OTHER.no_typing_mechanism   a sub-type with none of: anchors (own or the OTHER
                                            parent's), `structured_fields`, a relationship seat
                                            (`subject_types` / `object_types`), `agentic_only: true`
       ontology.OTHER.model_label           a `model_label` on an OTHER sub-type (the plain_set
                                            analogue of the alias; `model_labels` exempts OTHER
                                            sub-types from plain_set's every-type-has-a-label rule)
       ontology.<P>.<T>.<slot>.outside_other   `agentic_only` / `structured_fields` on a type that is
                                            not under OTHER (a declaration that moves nothing)

THE PARENT VOCABULARY IS READ FROM THE REGISTRY: the 18 base labels, the reserved `OTHER`, and any `ruled` row (none
today). This module names no parent and no model: which exist is registry content.

MODEL PARENTS ARE DERIVED, NEVER WRITTEN: a parent beyond that static set is legal only when a registered `ner` model
emits the label and the bundle's `label_map` names it and maps to it — `declared_model_parents`. `OTHER` and `drop` are
never derived. A bundle whose map names no such label admits no such parent.
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from . import loader

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "references" / "ner_models.yaml"
GENRES = REPO / "references" / "genres"

SLOT = "ner_models"
OTHER = "OTHER"
DROP = "drop"
ROLES = ("syntax", "ner")
MERGES = ("vote", "priority")
AGENTIC_ONLY = "agentic_only"
STRUCTURED_FIELDS = "structured_fields"
RULING = "NER models are declared and pinned in references/ner_models.yaml"

#: A PINNED version: exactly MAJOR.MINOR.PATCH (the normalizer registry's rule).
PINNED = re.compile(r"^\d+\.\d+\.\d+$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
NAME = re.compile(r"^[a-z][a-z0-9_]*$")
LANGUAGE = re.compile(r"^[a-z]{2}$")
#: The keys of a bundle's `ner_models`.
DECLARATION_KEYS = ("label_map", "merge", "dependency_roles")


def overrides_sha256(overrides: object) -> str:
    """The digest the registry header names; kgspin-core's loader computes the same one."""
    return hashlib.sha256(json.dumps(overrides, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------------------------
# 1. the registry
# ---------------------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _load(path: str) -> dict:
    return loader.parse(Path(path).read_text(encoding="utf-8")) or {}


def registry(path: Path | str = REGISTRY) -> dict:
    return _load(str(path))


def entries(path: Path | str = REGISTRY) -> dict[tuple[str, str], dict]:
    return {(str(e.get("name")), str(e.get("version"))): e
            for e in registry(path).get("models") or [] if isinstance(e, dict)}


def parent_vocabulary(path: Path | str = REGISTRY) -> frozenset[str]:
    """The closed parent tier: the base parents, every `ruled` row and every `reserved` row."""
    vocab = registry(path).get("parent_vocabulary") or {}
    out = set((vocab.get("base") or {}).get("parents") or [])
    for row in list(vocab.get("ruled") or []) + list(vocab.get("reserved") or []):
        out.add(str(row.get("parent")))
    return frozenset(out)


def reserved_parents(path: Path | str = REGISTRY) -> frozenset[str]:
    vocab = registry(path).get("parent_vocabulary") or {}
    return frozenset(str(r.get("parent")) for r in vocab.get("reserved") or [])


def label_sets(path: Path | str = REGISTRY) -> dict[str, tuple[str, ...]]:
    """`{name@version: its labels}` for every registered `ner` model."""
    return {f"{name}@{version}": tuple(str(x) for x in e.get("labels") or [])
            for (name, version), e in entries(path).items() if "ner" in (e.get("roles") or [])}


def declared_model_parents(doc: dict, *, registry_path: Path | str = REGISTRY) -> frozenset[str]:
    """The parents a bundle's `label_map` derives: its targets that a registered model emits, that the map itself
    names, and that the static vocabulary (base, ruled, reserved) lacks. Read WITHOUT validating the block —
    `declaration_problems` still refuses a malformed one."""
    block = doc.get(SLOT) if isinstance(doc, dict) else None
    label_map = block.get("label_map") if isinstance(block, dict) else None
    if not isinstance(label_map, dict):
        return frozenset()
    emitted = {label for labels in label_sets(registry_path).values() for label in labels}
    named = {str(label) for label in label_map}
    return frozenset({str(t) for t in label_map.values() if str(t) in emitted and str(t) in named}
                     - {DROP, OTHER} - parent_vocabulary(registry_path))


def entry_problems(entry: dict) -> list[str]:
    """Every defect of ONE registry entry."""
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


# ---------------------------------------------------------------------------------------------
# 2. the bundle's `ner_models`
# ---------------------------------------------------------------------------------------------


def ontology_parents(doc: dict) -> set[str]:
    return {str(k) for k, v in ((doc or {}).get("ontology") or {}).items()
            if str(k).isupper() and isinstance(v, dict)}


def declaration_problems(block: object, *, where: str = SLOT, parents: set[str] | None = None,
                         registry_path: Path | str = REGISTRY) -> list[str]:
    """Every refusal for one block. `parents` = the domain ontology's parents, for the dangling-parent check."""
    if not isinstance(block, dict):
        return [f"ner_models.shape {where} is {type(block).__name__}; the schema declares a map of "
                f"{list(DECLARATION_KEYS)}"]
    out: list[str] = []
    for key in block:
        if key == "models":
            out.append(f"ner_models.shape {where}.models: a bundle names no model; the flow does "
                       "(`dependencies.syntax_model`, and `models` on the detection step)")
        elif key not in DECLARATION_KEYS:
            out.append(f"ner_models.shape {where}.{key}: unknown key ({' | '.join(DECLARATION_KEYS)})")
    merge = block.get("merge")
    if merge is not None and merge not in MERGES:
        out.append(f"ner_models.merge {where}: {merge!r} is not {' | '.join(MERGES)}")
    label_map = block.get("label_map")
    if not (isinstance(label_map, dict) and label_map):
        return out + [f"ner_models.label_map {where}.label_map: a map of every label the detectors give to a parent "
                      "of this ontology, or to `drop`"]
    sets = label_sets(registry_path)
    emitted = {label for labels in sets.values() for label in labels}
    vocab, reserved = parent_vocabulary(registry_path), reserved_parents(registry_path)
    unknown = sorted(str(x) for x in label_map if x not in emitted)
    if unknown:
        out.append(f"ner_models.label_map {where}.label_map: {unknown} are not labels of any model in "
                   f"{Path(registry_path).name}")
    for model, labels in sorted(sets.items()):
        absent = [x for x in labels if x not in label_map]
        if absent and len(absent) < len(labels):
            out.append(f"ner_models.label_map {where}.label_map: incomplete for {model} — {absent} not mapped. Every "
                       "label of a model appears; dropping one is explicit (`drop`), never a silent default")
    for label, target in label_map.items():
        target = str(target)
        if target == DROP:
            continue
        if target in reserved:
            out.append(f"ner_models.label_map {where}.label_map: {label} -> {target} — `{target}` is the "
                       "reserved parent no NER model may type into")
        elif target not in vocab and not (target in emitted and target in label_map):
            out.append(f"ner_models.label_map {where}.label_map: {label} -> {target} — not in the closed parent "
                       f"vocabulary at this schema version {sorted(vocab)} and not a label of this map that a "
                       "registered model emits")
        elif parents is not None and target not in parents:
            out.append(f"ner_models.dangling_parent {where}.label_map: {label} -> {target} — the domain's "
                       f"ontology declares no `{target}` parent {sorted(parents)}; map it to `drop` "
                       "or declare the parent")
    return out


def bundle_problems(doc: dict, *, registry_path: Path | str = REGISTRY) -> list[str]:
    """The bundle's `ner_models` (REQUIRED) and the OTHER rules."""
    out: list[str] = []
    if SLOT not in doc:
        out.append("ner_models.missing a bundle writes `ner_models.label_map`: what each label the flow's detectors "
                   "give means for its types")
    else:
        out.extend(declaration_problems(doc[SLOT], where=SLOT, parents=ontology_parents(doc),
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
                           "no model_label")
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
    return out


def _structured_field_problems(fields: object, where: str) -> list[str]:
    if not (isinstance(fields, list) and fields):
        return [f"{where}: a non-empty list of {{genre, field}} records"]
    out = []
    genres = {p.name.removesuffix(".GENRE.yaml") for p in GENRES.glob("*.GENRE.yaml")}
    for i, rec in enumerate(fields):
        if not (isinstance(rec, dict) and set(rec) == {"genre", "field"}
                and all(isinstance(rec[k], str) and rec[k].strip() for k in rec)):
            out.append(f"{where}[{i}]: {rec!r} is not {{genre: <genre name>, field: <record field path>}}")
        elif rec["genre"] not in genres:
            out.append(f"{where}[{i}]: genre {rec['genre']!r} is not a genre of record {sorted(genres)}")
    return out


# ---------------------------------------------------------------------------------------------
# the compiled block
# ---------------------------------------------------------------------------------------------

def parent_problems(doc: dict, *, registry_path: Path | str = REGISTRY) -> list[str]:
    """The parent tier's key domain, for the COMPILE (validate reports it as the key-domain check of the
    walk, so `Conformance` does not call this — one finding per defect)."""
    vocab = parent_vocabulary(registry_path)
    derived = declared_model_parents(doc, registry_path=registry_path)
    return [f"ontology.parent_vocabulary ontology.{p}: not a parent of the closed vocabulary at this schema "
            f"version {sorted(vocab)} (references/ner_models.yaml) and no label of `ner_models.label_map` derives it "
            f"(derived: {sorted(derived)}) — a new parent is a registry change or a registered model's label"
            for p in sorted(ontology_parents(doc) - vocab - derived)]


def effective(doc: dict, *, registry_path: Path | str = REGISTRY) -> tuple[dict | None, list[str]]:
    """The compiled `ner_models` block, `{label_map, merge}` as written, and every refusal on the way. Core's list
    layer adds `dependency_roles`."""
    problems = parent_problems(doc, registry_path=registry_path) + bundle_problems(doc, registry_path=registry_path)
    if SLOT not in doc or problems:
        return None, problems
    return {k: doc[SLOT][k] for k in ("label_map", "merge") if k in doc[SLOT]}, []
