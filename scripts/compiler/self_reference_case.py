"""`protagonist.self_reference[].case`: `positional` is not legal (one reader, both gates).

kgspin-core honours `case: sensitive` on a self-reference entry and refuses `positional` at load: no caller of the
running-text matcher can supply a position, so the field's legal values are `sensitive | insensitive` (default
`insensitive`).

SCOPED, on purpose. The adornment table (`scripts/compiler/adornments.py`) has one `_CASE` vocabulary, shared by
anchors, keywords, stoplist, suppress and negation, where `positional` stays legal (the zero-determiner sieve REQUIRES
it on a type stoplist). So the narrowing lives here and applies to the `self_reference` sugar only. `Conformance` and
`compile` both call `problems()`; the entry grammar (`references/schemas/v6.3.53.entry-grammar.json`) lists the same
values.
"""
from __future__ import annotations

KEY = "case"
SUGAR = "self_reference"
LEGAL = ("sensitive", "insensitive")
RULING = "a self-reference `case` is sensitive or insensitive; core refuses `positional` at load"
BAD_VALUE = "validator.self_reference.case"


def problems(doc: dict) -> list[str]:
    """One line per self_reference entry whose `case` is not legal."""
    entries = ((doc.get("protagonist") or {}).get("self_reference") or []) if isinstance(doc.get("protagonist"), dict) else []
    out = []
    for i, e in enumerate(entries if isinstance(entries, list) else ()):
        if isinstance(e, dict) and KEY in e and e[KEY] not in LEGAL:
            out.append(f"{BAD_VALUE} protagonist.self_reference[{i}].case is {e[KEY]!r}; it is {' | '.join(LEGAL)}")
    return out
