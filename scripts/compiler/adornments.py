"""The entries of a bundle's token lists, checked with kgspin-core's own rule.

An entry is a token group and the few keys that say what THAT group does. How its tokens are compared with the text is
written once for each kind of list, in the bundle's `entry_matching` block. Both rules have one reader,
`kgspin_core.capabilities.adornments`, which the engine's loader runs over the compiled bundle; this module runs it over
the source, so that `lint`, `compile` and the loader refuse the same entry with the same words. It holds no value, and
neither does the compiler: what a bundle leaves out is refused, never filled in.
"""

from __future__ import annotations

from typing import Iterator

from kgspin_core.capabilities import adornments as core

BAD_ENTRY = "validator.entry.invalid"
BAD_MATCHING = "validator.entry_matching.value"
MATCHING = "entry_matching"
STOPLIST = "stoplist"
STOPLIST_GROUPS = core.STOPLIST_GROUPS

#: a list's own key -> its kind, in the schema's `entry_adornments.sugars` and in core's tables
_KINDS = {"keywords": "keywords", "negation": "negation", "suppress": "suppress", "self_reference": "self_reference"}


def kind_of(path: tuple[str, ...]) -> str | None:
    """The kind of token list a schema or document path names, or None where the path names no such list."""
    if not path or path[0] not in ("ontology", "relationships", "protagonist"):
        return None
    if path[-1] == "anchors":
        return "relationship_anchors" if path[0] == "relationships" else "type_anchors"
    if len(path) > 1 and path[-2] == STOPLIST:
        return STOPLIST
    return _KINDS.get(path[-1])


def lists(doc: dict) -> Iterator[tuple[str, str, list]]:
    """`(dotted path, kind, entries)` of every token list the document writes."""
    def walk(node: object, path: tuple[str, ...]) -> Iterator[tuple[str, str, list]]:
        for key, value in (node.items() if isinstance(node, dict) else ()):
            here = path + (str(key),)
            if isinstance(value, list):
                kind = kind_of(here)
                if kind:
                    yield ".".join(here), kind, value
            else:
                yield from walk(value, here)
    for top in ("ontology", "relationships", "protagonist"):
        yield from walk(doc.get(top), (top,))


def normalise_entry(entry: object) -> tuple[object, dict]:
    """An entry's tokens and its other keys; a bare string is an entry of that one token."""
    if isinstance(entry, dict):
        return entry.get("tokens"), {k: v for k, v in entry.items() if k != "tokens"}
    return entry, {}


def token_problem(entry: object) -> str | None:
    """The ONE token rule (the schema's `entry list`): an entry's tokens are a literal, a list of literals or a `{ref}`
    map. Anything else would be dropped unread by the compile, so the entry would govern nothing."""
    tokens = normalise_entry(entry)[0]
    if tokens is None:
        return "entry declares no tokens"
    if isinstance(tokens, (str, dict)) or (isinstance(tokens, list) and all(isinstance(t, str) for t in tokens)):
        return None
    return f"entry tokens {tokens!r} are not a string, a list of strings or a {{ref}} map"


def problems(doc: dict) -> list[str]:
    """Every entry, and every line of `entry_matching`, that core refuses at load. A line that is not written is the
    required settings' to refuse (`scripts/compiler/required.py`)."""
    out: list[str] = []
    for where, kind, entries in lists(doc):
        for i, entry in enumerate(entries):
            if isinstance(entry, dict) and isinstance(entry.get("use"), list):
                entry = {k: v for k, v in entry.items() if k != "use"}      # `scripts/compiler/roles.py` reads the list form
            try:
                core.validate_entry(kind, entry)
            except core.AnchorEntryError as exc:
                out.append(f"{BAD_ENTRY} {where}[{i}]: {exc}")
    block = doc.get(MATCHING)
    if isinstance(block, dict) and all(
            key in (block.get(kind) or {}) for kind, keys in core.ENTRY_MATCHING.items() for key in keys):
        last_word = any(entries and where.endswith(".last_word") for where, _kind, entries in lists(doc))
        try:
            core.validate_entry_matching(block, last_word=last_word)
        except core.AnchorEntryError as exc:
            out.append(f"{BAD_MATCHING} {exc}")
    return out
