"""Schema v6.3.25's model labels — the refusals both gates share.

  ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.model_label   the ONE label GLiNER is asked for the type
  relationships.<REL_NAME>.model_label              the label GLiREL is asked for the predicate

ONE READER FOR BOTH GATES, in the form `surface_policy` set: `Conformance` (validate) and
`compile` (compile) ask this module, so an author is told one thing wherever they ask. The
VALUE SHAPE (`string`) is the dictionary's `value:` line,
which the validator's walk already checks. What a shape cannot say is the DOCUMENT-LEVEL half,
and it is the half this module exists for. Each is a refusal, never a warning, because each is a
declaration that would otherwise read exactly like one that works:

  * `relationships.*.model_label` on SOME predicates but not all — core sends the labels only
    when every predicate has one, so a partial set is a set core ignores;
  * a label that is not plain language: empty, padded, carrying an underscore, or written in
    capitals throughout — the TYPE-ID SHAPE (`COMMERCIAL_OFFERING`, `holds_position_at`) the
    labels exist to replace;
  * two types, or two predicates, with one label (compared casefolded) — a hit maps back to
    exactly one id, so a shared label has no answer;
  * a type label spelling ANOTHER declared type's id (casefolded), for the same reason.

A type with no `model_label` is legal: the zero-shot model is not asked about it.
"""

from __future__ import annotations

import re

SLOT = "model_label"

PARTIAL_RELATIONSHIPS = "validator.model_label.relationships.partial"
NOT_PLAIN = "validator.model_label.not_plain"
DUPLICATE = "validator.model_label.duplicate"
SPELLS_TYPE_ID = "validator.model_label.spells_type_id"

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
    return (any(SLOT in spec for _, _, spec in types(doc))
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
    """Everything either gate refuses for the two slots. Empty on an instance that declares none of them."""
    if not declares(doc):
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
