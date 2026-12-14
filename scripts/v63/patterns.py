"""Blueprint's reader of a WRITTEN-FORM PATTERN block (pack schema 7.0).

A pattern block is named for what a match means (`proper_noun_patterns`: "a token that matches is written as a
name"). Each entry is `{key, pattern, meaning, enabled}`; `pattern` is a regex in the `regex` module's syntax
(Unicode classes such as `\\p{Lu}`), the module kgspin-core declares and pins, so blueprint's gate and lints compile
exactly what core compiles.

A reader matches a text against a block WHOLE: true when ANY enabled entry matches (`regex.search`). kgspin-core owns
the engine's reader (`kgspin_core.surface.patterns.matches`); this module checks a block's shape for blueprint's lint.
"""
from __future__ import annotations

import regex

FIELDS = ("key", "pattern", "meaning", "enabled")
SECTIONS = ("vocabulary", "word_classes", "morphology", "semantics")


def problems(name: str, block: dict) -> list[str]:
    """Everything wrong with one block, each naming the entry: missing fields, a duplicate key, a non-bool `enabled`,
    a pattern that does not compile."""
    out, seen = [], set()
    entries = block.get("entries") if isinstance(block, dict) else None
    if not isinstance(entries, list):
        return [f"{name}: `entries` must be a list"]
    for i, e in enumerate(entries):
        where = f"{name}.entries[{i}]"
        if not isinstance(e, dict) or set(e) != set(FIELDS):
            out.append(f"{where}: an entry is exactly {{{', '.join(FIELDS)}}}, not {sorted(e) if isinstance(e, dict) else e!r}")
            continue
        if e["key"] in seen:
            out.append(f"{where}: duplicate key {e['key']!r}")
        seen.add(e["key"])
        if not isinstance(e["enabled"], bool):
            out.append(f"{where}: `enabled` is {e['enabled']!r}, not a boolean")
        if not (isinstance(e["meaning"], str) and e["meaning"].strip()):
            out.append(f"{where}: `meaning` is one sentence, not {e['meaning']!r}")
        try:
            regex.compile(str(e["pattern"]))
        except regex.error as exc:
            out.append(f"{where}: pattern {e['pattern']!r} does not compile with the `regex` module ({exc})")
    return out


def is_pattern_block(block) -> bool:
    return isinstance(block, dict) and isinstance(block.get("entries"), list) and all(
        isinstance(e, dict) and "pattern" in e for e in block["entries"])

