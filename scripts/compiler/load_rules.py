"""Two shapes kgspin-core checks when it loads a compiled bundle, checked here first so no bundle is compiled that
the engine would refuse or silently skip. Both gates (`conformance` at lint, `compile`) call these.

  gliner_label_aliases                    the map DOMAIN_TYPE -> label texts, as core's
                                          `execution/gliner_label_aliases.py` checks it at load (core raises)
  sections.<name>.key_value_templates     the template records core's
                                          `execution/metadata_kv_blocks.build_kv_template_index` reads (core skips)
"""

from __future__ import annotations

# -- gliner_label_aliases: the shape core checks at load ---------------------------

ALIAS_SLOT = "gliner_label_aliases"


def declared_types(doc: dict) -> list[str]:
    """The instance's extracted DOMAIN types (`ontology.<SPACY_TYPE>.<DOMAIN_TYPE>`)."""
    return sorted(
        name for body in (doc.get("ontology") or {}).values() if isinstance(body, dict)
        for name, spec in body.items() if str(name).isupper() and isinstance(spec, dict))


def alias_problems(doc: dict) -> list[str]:
    """Every reason kgspin-core would refuse this instance's `gliner_label_aliases`
    at load, plus the schema's own `list` shape. Empty when the key is absent."""
    if ALIAS_SLOT not in doc:
        return []
    raw = doc[ALIAS_SLOT]
    if not isinstance(raw, dict):
        return [f"{ALIAS_SLOT} is {type(raw).__name__}; the schema declares a map "
                "DOMAIN_TYPE -> list of label texts"]
    types = declared_types(doc)
    known = {t.casefold(): t for t in types}
    problems: list[str] = []
    claimed: dict[str, str] = {}
    for type_id, labels in raw.items():
        type_id = str(type_id)
        where = f"{ALIAS_SLOT}.{type_id}"
        if type_id not in types:
            problems.append(f"{where}: {type_id!r} is not a declared extracted type of this "
                            f"instance {types} — the type id is the world-graph join key "
                            "and an alias must map back to one")
        if not isinstance(labels, list) or not labels:
            problems.append(f"{where} must be a non-empty list of label texts; got {labels!r}")
            continue
        for label in labels:
            text = str(label).strip() if isinstance(label, str) else ""
            if not text:
                problems.append(f"{where} carries an empty or non-text label {label!r}")
                continue
            key = text.casefold()
            prior = claimed.get(key)
            if prior is not None and prior != type_id:
                problems.append(f"{where}: label {text!r} is also claimed by {prior!r} — "
                                "a label must map to exactly one type")
            claimed.setdefault(key, type_id)
            shadowed = known.get(key)
            if shadowed is not None and shadowed != type_id:
                problems.append(f"{where}: label {text!r} spells the distinct type id "
                                f"{shadowed!r}")
    return problems



# -- sections.<SECTION_NAME>.key_value_templates (v6.3.14): core's parser's shape ---

KV_FIELD = "key_value_templates"


def kv_template_problems(doc: dict) -> list[str]:
    """Every template `execution/metadata_kv_blocks.build_kv_template_index` (core
    1496df52) would SKIP — a record that is not a mapping, a blank template or one
    without `{value}` — plus a `split` that is not a list of non-empty strings.
    Core logs and skips; an artifact carrying one reads as a declared template that
    never fires, so the compile refuses it instead."""
    problems: list[str] = []
    for name, section in sorted((doc.get("sections") or {}).items()):
        if not isinstance(section, dict) or KV_FIELD not in section:
            continue
        where = f"sections.{name}.{KV_FIELD}"
        templates = section[KV_FIELD]
        if not isinstance(templates, dict) or not templates:
            problems.append(f"{where} must be a non-empty map KEY -> template record; "
                            f"got {templates!r}")
            continue
        for key, spec in templates.items():
            at = f"{where}.{key}"
            if not str(key).strip():
                problems.append(f"{at}: the key is blank")
            if not isinstance(spec, dict):
                problems.append(f"{at} must be a mapping with `template` (and optional "
                                f"`split`); got {spec!r}")
                continue
            unknown = sorted(set(spec) - {"template", "split"})
            if unknown:
                problems.append(f"{at} unknown keys {unknown}")
            template = spec.get("template")
            if not isinstance(template, str) or "{value}" not in template:
                problems.append(f"{at}.template must be a string containing `{{value}}`; "
                                f"got {template!r}")
            split = spec.get("split")
            if split is not None and not (isinstance(split, list) and split
                                          and all(isinstance(d, str) and d for d in split)):
                problems.append(f"{at}.split must be a non-empty list of non-empty "
                                f"strings; got {split!r}")
    return problems
