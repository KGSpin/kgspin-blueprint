"""A shape kgspin-core reads when it loads a compiled bundle, checked here first so no bundle is compiled that the
engine would silently skip part of. Both gates (`conformance` at lint, `compile`) call this.

  sections.<name>.key_value_templates     the template records core's
                                          `execution/metadata_kv_blocks.build_kv_template_index` reads (core skips)
"""

from __future__ import annotations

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
