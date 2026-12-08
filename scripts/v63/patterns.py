"""Blueprint's reader of a WRITTEN-FORM PATTERN block (pack schema 7.0; CEO ruling F1, CTO F5).

A pattern block is named for what a match means (`proper_noun_patterns`: "a token that matches is written as a
name"). Each entry is `{key, pattern, meaning, enabled}`; `pattern` is a regex in the `regex` module's syntax
(Unicode classes such as `\\p{Lu}`), the module kgspin-core declares and pins, so blueprint's gate and lints compile
exactly what core compiles.

A reader matches a text against a block WHOLE: true when ANY enabled entry matches (`regex.search`). Code names no
entry key and holds no capital test of its own. kgspin-core owns the engine's reader
(`kgspin_core.surface.patterns.matches`); this module is the same rule for blueprint's lints and gates, reading the
pack source.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import regex

FIELDS = ("key", "pattern", "meaning", "enabled")
SECTIONS = ("vocabulary", "word_classes", "morphology", "semantics")
#: The pack whose blocks blueprint's lints read (the newest en; a candidate until it is ratified).
LINT_PACK = "linguistic/en@7.0.0"


class PatternError(ValueError):
    pass


@dataclass(frozen=True)
class PatternBlock:
    name: str
    compiled: tuple

    def matches(self, text: str) -> bool:
        return any(p.search(str(text)) for p in self.compiled)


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


def from_pack_doc(pack_doc: dict, name: str) -> PatternBlock:
    for section in SECTIONS:
        block = (pack_doc.get(section) or {}).get(name)
        if block is None:
            continue
        bad = problems(name, block)
        if bad:
            raise PatternError("; ".join(bad))
        return PatternBlock(name, tuple(regex.compile(str(e["pattern"])) for e in block["entries"] if e["enabled"]))
    raise PatternError(f"the pack carries no pattern block `{name}`")


@lru_cache(maxsize=None)
def lint_block(name: str) -> PatternBlock:
    """The block as blueprint's lints read it: from the pack source `LINT_PACK` (an unratified candidate resolves)."""
    from . import pack_list
    return from_pack_doc(pack_list.load_pack(LINT_PACK, allow_candidates=True).doc, name)
