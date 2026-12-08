"""`protagonist.self_reference[].case` at schema 6.3.48 and later: `positional` is not legal (one reader, both gates).

kgspin-core main 7bad1ff7 (BUG-979) honours `case: sensitive` on a self-reference entry and refuses `positional` at load:
no caller of the running-text matcher can supply a position (CTO ruling omgc112). CTO-20261127-b116 and b123 rule 6.3.48
amended IN PLACE to match: from 6.3.48 the field's legal values are `sensitive | insensitive` (default `insensitive`,
today's behaviour).

SCOPED, on purpose. The adornment table (`scripts/v63/adornments.py`) is version-free and its `_CASE` vocabulary is
shared by anchors, keywords, stoplist, suppress and negation, where `positional` stays legal (the zero-determiner sieve
REQUIRES it on a type stoplist). So the narrowing lives here, the way `zero_determiner.py` and `anchor_birth.py` carry
their own version rules: it applies to the `self_reference` sugar only, and only from 6.3.48, so every older archived
version (and its entry grammar) reads exactly as it did. `Conformance` and `compile_v63` both call `problems()`;
`scripts/schema/export_entry_grammar.py` renders `legal_case()` into the 6.3.48+ grammar.
"""
from __future__ import annotations

V6348 = (6, 3, 48)
KEY = "case"
SUGAR = "self_reference"
LEGAL = ("sensitive", "insensitive")
RULING = ("CTO-20261127-b116, b123 (6.3.48 amended in place); kgspin-core main 7bad1ff7 BUG-979 refuses "
          "`positional` at load (CTO omgc112)")
BAD_VALUE = "validator.self_reference.case"


def _version(raw: object) -> tuple[int, ...]:
    try:
        return tuple(int(p) for p in str(raw or "0").split("."))
    except ValueError:
        return (0,)


def applies(version: object) -> bool:
    """Does the narrowed legal set govern this schema version?"""
    return _version(version) >= V6348


def legal_case(version: object, default: tuple) -> tuple:
    """The self_reference `case` legal values at `version`: LEGAL from 6.3.48, else the version-free table's."""
    return LEGAL if applies(version) else default


def problems(doc: dict) -> list[str]:
    """One line per self_reference entry whose `case` is not legal at this instance's schema version."""
    version = (doc.get("identity") or {}).get("bundle_schema_version")
    if not applies(version):
        return []
    entries = ((doc.get("protagonist") or {}).get("self_reference") or []) if isinstance(doc.get("protagonist"), dict) else []
    out = []
    for i, e in enumerate(entries if isinstance(entries, list) else ()):
        if isinstance(e, dict) and KEY in e and e[KEY] not in LEGAL:
            out.append(f"{BAD_VALUE} protagonist.self_reference[{i}].case is {e[KEY]!r}; from schema 6.3.48 it is "
                       f"{' | '.join(LEGAL)}")
    return out
