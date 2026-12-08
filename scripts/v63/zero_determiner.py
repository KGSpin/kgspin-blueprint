"""Schema v6.3.36's zero-determiner sieve - the refusals both gates share.

sprint-lorem-bug371-levers-20261106 (CEO ruling 2026-11-06 restoring kgspin-core BUG-371's levers; CTO-20261106-lc-b119,
core's c73 keys).

  ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.stoplist[*].zero_determiner    true | false, default false

With it true, a capitalised mid-sentence occurrence of the entry's tokens escapes the entry only when no determiner
precedes it ("the Apple" is suppressed, "Apple ships" is not). It refines the positional case reading, so:

ONE READER FOR BOTH GATES, in the form `rel_mass` set: `Conformance` (validate) and `compile_v63` (compile) ask this
module. Refused:

  * `version`     the adornment on an instance below 6.3.36 (the version that declares it);
  * `case`        `zero_determiner` on an entry whose `case:` is not `positional` (absent `case:` reads as
                  `insensitive`, the sugar's default);
  * `value`       a value that is not a boolean;
  * `where`       the adornment on any list but a DOMAIN type's stoplist: the parent tier's stoplist, `ontology.suppress`,
                  anchors, keywords, negation or a relationship list (core reads it on the domain type's stoplist only).

`adornments.py` admits `zero_determiner: true | false` on the stoplist sugar (the table is version-free); the version,
the case requirement and the tier are this module's.
"""

from __future__ import annotations

KEY = "zero_determiner"
V6336 = (6, 3, 36)
RULING = ("CEO ruling 2026-11-06 (kgspin-core BUG-371 levers restored); CTO-20261106-lc-b119; "
          "sprint-lorem-bug371-levers-20261106")

BAD_VERSION = "validator.zero_determiner.version"
BAD_CASE = "validator.zero_determiner.case"
BAD_VALUE = "validator.zero_determiner.value"
BAD_WHERE = "validator.zero_determiner.where"

_LISTS = ("stoplist", "anchors", "keywords", "negation", "suppress", "self_reference")


def _version(doc: dict) -> tuple[int, ...]:
    raw = str((doc.get("identity") or {}).get("bundle_schema_version") or "0")
    try:
        return tuple(int(p) for p in raw.split("."))
    except ValueError:
        return (0,)


def _entries(doc: dict):
    """(where, entry, is_domain_stoplist) for every dict entry of every token list under `ontology` and
    `relationships`."""
    onto = doc.get("ontology") or {}
    for parent, body in sorted(onto.items()) if isinstance(onto, dict) else ():
        if not isinstance(body, dict):
            continue
        if parent == "suppress" and isinstance(body, list):
            continue
        for key, value in sorted(body.items(), key=lambda kv: str(kv[0])):
            if key in _LISTS and isinstance(value, list):
                for i, e in enumerate(value):
                    yield f"ontology.{parent}.{key}[{i}]", e, False
            elif str(key).isupper() and isinstance(value, dict):
                for lk in _LISTS:
                    for i, e in enumerate(value.get(lk) or () if isinstance(value.get(lk), list) else ()):
                        yield f"ontology.{parent}.{key}.{lk}[{i}]", e, lk == "stoplist"
    suppress = onto.get("suppress") if isinstance(onto, dict) else None
    for i, e in enumerate(suppress if isinstance(suppress, list) else ()):
        yield f"ontology.suppress[{i}]", e, False
    rels = doc.get("relationships") or {}
    for pred, body in sorted(rels.items()) if isinstance(rels, dict) else ():
        if not isinstance(body, dict):
            continue
        for lk in _LISTS:
            for i, e in enumerate(body.get(lk) or () if isinstance(body.get(lk), list) else ()):
                yield f"relationships.{pred}.{lk}[{i}]", e, False


def problems(doc: dict) -> list[str]:
    """Every refusal, one line each, keyed. Empty when no entry declares the adornment."""
    out: list[str] = []
    below = _version(doc) < V6336
    for where, entry, domain_stoplist in _entries(doc):
        if not (isinstance(entry, dict) and KEY in entry):
            continue
        value = entry[KEY]
        if below:
            out.append(f"{BAD_VERSION} {where}: `{KEY}` is declared from schema 6.3.36; this instance declares "
                       f"{(doc.get('identity') or {}).get('bundle_schema_version')!r}. Raise `bundle_schema_version` "
                       "or remove the adornment.")
            continue
        if not domain_stoplist:
            out.append(f"{BAD_WHERE} {where}: `{KEY}` is legal only on a DOMAIN type's stoplist entry "
                       "(`ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.stoplist[*]`), where core reads it.")
            continue
        if not isinstance(value, bool):
            out.append(f"{BAD_VALUE} {where}: `{KEY}` is {value!r}; it is true or false.")
            continue
        if entry.get("case", "insensitive") != "positional":
            out.append(f"{BAD_CASE} {where}: `{KEY}` refines the positional case reading, and this entry's case is "
                       f"{entry.get('case', 'insensitive (the default)')!r}; declare `case: positional` beside it.")
    return out
