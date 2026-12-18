"""Schema v6.3.49's relationship fields (EXPERIMENTAL) — what the compiler writes for them.

  relationships.<REL>.fields       one key per field (when, tense, version, amount, title), each a boolean

A field set `true` is one the predicate may carry; one set `false` it may not, as when the key is left out (the
key is still written, so the compiled `experimental_fields` lists it). The schema declares
the fields and marks each experimental; the walk of the schema refuses an undeclared field and a value that is not
a boolean, so this module refuses nothing of its own.

THE COMPILED ENTRY. `relationships.<REL>.fields` holds one entry per field set `true`, in the order the schema
declares the fields: `{experimental: <the field's own schema marker>}`. The marker is copied from the schema, never
written by a bundle, so the engine stamps on each field entry it emits exactly what the schema says of that field.
When a field graduates (its marker is deleted in a new schema version) its entry reads `{experimental: false}`.
"""

from __future__ import annotations

from . import dictionary

SLOT = "fields"


def field_specs(schema: dictionary.Node) -> dict[str, dictionary.Node]:
    """The schema's relationship fields, by name, in declared order (`relationships.<REL_NAME>.fields.<FIELD>`)."""
    rel = (schema.children.get("relationships") or dictionary.Node("", (), "group")).wildcard_child()
    block = rel.children.get(SLOT) if rel is not None else None
    return dict(block.children) if block is not None else {}


def compiled(block: object, schema: dictionary.Node) -> dict[str, dict]:
    """The compiled `relationships.<REL>.fields` of one predicate's instance block."""
    if not isinstance(block, dict):
        return {}
    return {name: {dictionary.EXPERIMENTAL: spec.experimental}
            for name, spec in field_specs(schema).items() if block.get(name) is True}
