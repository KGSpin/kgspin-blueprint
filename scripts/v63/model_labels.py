"""Schema v6.3.25's model labels — the refusals both gates share.

sprint-schema-v6325-model-labels-lorem-20261003 (CTO plan, EXECUTE; contract
the CTO home's docs/roadmap/CONTRACT-20261003-feature-wireup-fields.md section 1).

  ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.model_label   the ONE label GLiNER is asked for the type
  gliner_label_mode                                 legacy_union (absent) | plain_set
  relationships.<REL_NAME>.model_label              the label GLiREL is asked for the predicate

ONE READER FOR BOTH GATES, in the form `surface_policy` set: `Conformance` (validate) and
`compile_v63` (compile) ask this module, so an author is told one thing wherever they ask. The
VALUE SHAPES (`string`, the closed `gliner_label_mode` enum) are the dictionary's `value:` lines,
which the validator's walk already checks. What a shape cannot say is the DOCUMENT-LEVEL half,
and it is the half this module exists for. Each is a refusal, never a warning, because each is a
declaration that would otherwise read exactly like one that works:

  * `plain_set` with any declared type lacking `model_label` — core queries GLiNER once with
    exactly the set of labels, so a type without one would never be asked for (the contract's
    "never a silent fallback");
  * `relationships.*.model_label` on SOME predicates but not all — core sends the labels only
    when every predicate has one, so a partial set is a set core ignores;
  * a label that is not plain language: empty, padded, carrying an underscore, or written in
    capitals throughout — the TYPE-ID SHAPE (`COMMERCIAL_OFFERING`, `holds_position_at`) the
    labels exist to replace;
  * two types, or two predicates, with one label (compared casefolded) — a hit maps back to
    exactly one id, so a shared label has no answer;
  * a type label spelling ANOTHER declared type's id (casefolded) — the `gliner_label_aliases`
    rule, for the same reason;
  * `gliner_label_aliases` declared beside `plain_set` — the contract's plain set is ONE query
    with no second pass, so the aliases would be carried and never read.

Below 6.3.25 none of the three slots exists: `later_slots` refuses them by name, so nothing runs
here.
"""

from __future__ import annotations

import re

from . import later_slots as later_slots_mod

SLOT = "model_label"
MODE_SLOT = "gliner_label_mode"
LEGACY_UNION = "legacy_union"
PLAIN_SET = "plain_set"
V6325 = (6, 3, 25)

MISSING_UNDER_PLAIN_SET = "validator.model_label.plain_set.missing"
PARTIAL_RELATIONSHIPS = "validator.model_label.relationships.partial"
NOT_PLAIN = "validator.model_label.not_plain"
DUPLICATE = "validator.model_label.duplicate"
SPELLS_TYPE_ID = "validator.model_label.spells_type_id"
ALIASES_UNDER_PLAIN_SET = "validator.gliner_label_mode.plain_set.aliases"

#: Capitals throughout (at least two letters, no lower-case letter): `COMPANY`, `CORPORATE LEADER`.
_ALL_CAPS = re.compile(r"^[^a-z]*[A-Z][^a-z]*[A-Z][^a-z]*$")


def _version(doc: dict) -> tuple[int, ...]:
    raw = str(((doc or {}).get("identity") or {}).get("bundle_schema_version") or "")
    parts = raw.strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else ()


def types(doc: dict) -> list[tuple[str, str, dict]]:
    """`(parent, TYPE, spec)` for every declared domain type, in document order."""
    out: list[tuple[str, str, dict]] = []
    for parent, block in ((doc or {}).get("ontology") or {}).items():
        if not isinstance(block, dict):
            continue
        for name, spec in block.items():
            if name.isupper() and isinstance(spec, dict):
                out.append((parent, name, spec))
    return out


def relationships(doc: dict) -> list[tuple[str, dict]]:
    return [(name, spec) for name, spec in ((doc or {}).get("relationships") or {}).items()
            if isinstance(spec, dict)]


def declares(doc: dict) -> bool:
    return (MODE_SLOT in (doc or {})
            or any(SLOT in spec for _, _, spec in types(doc))
            or any(SLOT in spec for _, spec in relationships(doc)))


def plain_problem(where: str, label: object) -> str | None:
    """Why `label` is not a plain-language label, or None."""
    if not isinstance(label, str):
        return f"{NOT_PLAIN} {where} is {type(label).__name__}; a label is a string"
    if not label.strip():
        return f"{NOT_PLAIN} {where} is empty"
    if label != label.strip() or "  " in label:
        return f"{NOT_PLAIN} {where} {label!r} carries surrounding or doubled whitespace"
    if "_" in label:
        return (f"{NOT_PLAIN} {where} {label!r} carries an underscore — the type-id shape the label "
                "replaces; write the words the model reads (`holds position at`, not `holds_position_at`)")
    if _ALL_CAPS.match(label):
        return (f"{NOT_PLAIN} {where} {label!r} is written in capitals throughout — the type-id shape "
                "the label replaces; write it as plain language (`product`, not `PRODUCT`)")
    return None


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for the three slots. Empty below 6.3.25 (`later_slots`
    owns that refusal) and on an instance that declares none of them."""
    if not declares(doc):
        return []
    if not _version(doc):
        raw = ((doc or {}).get("identity") or {}).get("bundle_schema_version")
        return [f"identity.bundle_schema_version {raw!r} is not a dotted numeric version, so whether "
                f"`{SLOT}` / `{MODE_SLOT}` are declared at it cannot be decided"]
    if _version(doc) < V6325:
        return []
    out: list[str] = []
    declared_types = types(doc)
    type_ids = {name.casefold(): name for _, name, _ in declared_types}

    # -- types --------------------------------------------------------------
    seen: dict[str, str] = {}
    for parent, name, spec in declared_types:
        if SLOT not in spec:
            continue
        where = f"ontology.{parent}.{name}.{SLOT}"
        bad = plain_problem(where, spec[SLOT])
        if bad:
            out.append(bad)
            continue
        key = spec[SLOT].casefold()
        if key in seen:
            out.append(f"{DUPLICATE} {where} {spec[SLOT]!r} is also the label of {seen[key]}; a GLiNER "
                       "hit maps back to exactly one type, so two types cannot share a label")
        else:
            seen[key] = name
        other = type_ids.get(key)
        if other is not None and other != name:
            out.append(f"{SPELLS_TYPE_ID} {where} {spec[SLOT]!r} spells the id of another declared type "
                       f"({other})")

    current = (doc or {}).get(MODE_SLOT, LEGACY_UNION)
    if current == PLAIN_SET:
        # Schema v6.3.29: a sub-type of a RESERVED parent (OTHER) is never asked of GLiNER — no NER model
        # types into it (`scripts/v63/ner_models.py` refuses a `model_label` there) — so plain_set's
        # completeness rule does not reach it (Q4).
        from . import ner_models as ner_models_mod
        reserved = ner_models_mod.reserved_parents() if _version(doc) >= ner_models_mod.V6329 else frozenset()
        missing = [f"{parent}.{name}" for parent, name, spec in declared_types
                   if SLOT not in spec and parent not in reserved]
        if missing:
            out.append(f"{MISSING_UNDER_PLAIN_SET} {MODE_SLOT} is plain_set and {len(missing)} declared "
                       f"type(s) carry no {SLOT}: {', '.join(missing)}. Under plain_set GLiNER is asked "
                       "for exactly the declared labels, once, so a type without one is never asked for")
        if later_slots_mod.ALIAS_SLOT in (doc or {}):
            out.append(f"{ALIASES_UNDER_PLAIN_SET} {MODE_SLOT} is plain_set and the instance also declares "
                       f"`{later_slots_mod.ALIAS_SLOT}`; plain_set is ONE query with no second pass, so the "
                       "aliases would be carried and never read. Remove them, or keep legacy_union")

    # -- relationships ------------------------------------------------------
    rels = relationships(doc)
    labelled = [name for name, spec in rels if SLOT in spec]
    if labelled and len(labelled) != len(rels):
        unlabelled = [name for name, spec in rels if SLOT not in spec]
        out.append(f"{PARTIAL_RELATIONSHIPS} {len(labelled)} of {len(rels)} predicates declare {SLOT}; "
                   f"these do not: {', '.join(unlabelled)}. GLiREL is sent the labels only when EVERY "
                   "predicate has one, so a partial set would be carried and never read")
    seen = {}
    for name, spec in rels:
        if SLOT not in spec:
            continue
        where = f"relationships.{name}.{SLOT}"
        bad = plain_problem(where, spec[SLOT])
        if bad:
            out.append(bad)
            continue
        key = spec[SLOT].casefold()
        if key in seen:
            out.append(f"{DUPLICATE} {where} {spec[SLOT]!r} is also the label of {seen[key]}; a GLiREL "
                       "result maps back to exactly one predicate, so two predicates cannot share a label")
        else:
            seen[key] = name
    return out
