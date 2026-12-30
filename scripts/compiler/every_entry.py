"""What a type writes once for every entry of one of its lists (schema 6.3.55).

  ontology.<SPACY_TYPE>[.<DOMAIN_TYPE>].every_anchor     position, birth, birth_max_tokens
  ontology.<SPACY_TYPE>[.<DOMAIN_TYPE>].every_negation   window

A value stands in one of the two places: here for all the entries of the list written beside it, or on each entry that
has it. `expanded` puts the values on the entries before anything else reads the document, so that the compiled bundle
and the engine know entries only. Refused (`problems`): a value written here and on an entry; a block beside no entry,
which would say nothing. A value the entries need and neither place writes is the required settings' to refuse.
"""

from __future__ import annotations

from typing import Iterator

BLOCKS = {"every_anchor": "anchors", "every_negation": "negation"}
WRITTEN_TWICE = "validator.every_entry.written_twice"
NO_ENTRY = "validator.every_entry.no_entry"


def _bodies(doc: dict) -> Iterator[tuple[str, dict]]:
    """`(dotted path, body)` of every parent label and every type."""
    ontology = doc.get("ontology")
    for parent, body in (ontology.items() if isinstance(ontology, dict) else ()):
        if isinstance(body, dict):
            yield f"ontology.{parent}", body
            for name, spec in body.items():
                if str(name).isupper() and isinstance(spec, dict):
                    yield f"ontology.{parent}.{name}", spec


def problems(doc: dict) -> list[str]:
    out: list[str] = []
    for where, body in _bodies(doc):
        for block, name in BLOCKS.items():
            shared, entries = body.get(block), body.get(name)
            if not isinstance(shared, dict):
                continue
            if not entries or not shared:
                out.append(f"{NO_ENTRY} {where}.{block} says nothing: "
                           + (f"{where}.{name} has no entry" if not entries else "it is empty") + ". Take it out")
            for i, entry in enumerate(entries if isinstance(entries, list) else ()):
                out += [f"{WRITTEN_TWICE} {where}.{name}[{i}].{key} is written on the entry and in {where}.{block}; "
                        "write it in one of the two" for key in shared if isinstance(entry, dict) and key in entry]
    return out


def expanded(doc: dict) -> dict:
    """The document with each block's values on the entries of its list, and without the blocks."""
    def body_of(body: dict) -> dict:
        out = {k: v for k, v in body.items() if k not in BLOCKS}
        for block, name in BLOCKS.items():
            shared = body.get(block)
            if isinstance(shared, dict) and isinstance(body.get(name), list):
                out[name] = [{**(e if isinstance(e, dict) else {"tokens": e}), **shared} for e in body[name]]
        return out

    ontology = doc.get("ontology")
    if not any(block in body for _, body in _bodies(doc) for block in BLOCKS):
        return doc
    return {**doc, "ontology": {parent: body_of({
        name: body_of(spec) if str(name).isupper() and isinstance(spec, dict) else spec for name, spec in body.items()})
        if isinstance(body, dict) else body for parent, body in ontology.items()}}
