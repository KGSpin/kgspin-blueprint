"""Compile-time ref resolution (A13) against the LANDED v6 pack.

A3 gives the grammar: `<artifact>/<path...>/<list>`, lower_snake, arbitrary
depth. A13 says RESOLUTION happens at compile, "where the compiler holds the full
set" — a bundle checked on its own cannot know whether `linguistic/vocabulary/
office_titles` names anything, and guessing is how a typo ships.

So this is the compile step that holds the artifact set and turns every
`{ref: ...}` into tokens, or refuses.

FAILS LOUDLY, AND SAYS WHICH REF. A dangling ref is a compile error naming the
path that carried it, the address that failed, and — when the list exists under a
different section — where it actually lives. The near-miss case is not politeness:
the ratified dictionaries themselves shipped four section-less spellings
(`linguistic/office_titles` for `linguistic/vocabulary/office_titles`), so the
error a reader will actually hit is the one that needs an answer in it.

WHAT IT DOES NOT DO. It does not rewrite the authored bundle. Resolution produces
a COMPILED view; the authored yaml keeps its refs, because the ref is the thing
that makes one authority and not a copy. "The authored form is logic; the
compiled form is convenience" — the standing principle this follows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import loader
from . import uri as uri_mod


class RefError(ValueError):
    """A ref that does not resolve. Carries the site, not just the address."""


@dataclass
class ResolvedEntry:
    """One anchor-object entry with its tokens materialised."""

    tokens: list[str]
    adornments: dict
    source: str          # the ref it came from, or "literal"

    def to_dict(self) -> dict:
        out = dict(self.adornments)
        out["tokens"] = list(self.tokens)
        out["_source"] = self.source
        return out


@dataclass
class Resolution:
    entries: dict[str, list[ResolvedEntry]] = field(default_factory=dict)
    refs_resolved: int = 0
    literals: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


#: THE sugar names, defined once. Two copies of this list drifted apart and the
#: consequence was silent: `refs.py` resolved `self_reference` while
#: `compile_v63.py` never carried it, so a protagonist block validated cleanly
#: and then vanished between the instance and the artifact. Anything that needs
#: a subset imports the subset from here.
ONTOLOGY_SUGARS = ("anchors", "keywords", "stoplist", "negation")
PROTAGONIST_SUGARS = ("self_reference",)
#: Sugars that hang off `ontology:` ITSELF rather than off a tier. Kept
#: separate from ONTOLOGY_SUGARS on purpose: that tuple drives the
#: parent-to-child union in `compile_v63`, and a type-less list has no tier
#: to union across — folding it in there would make the compile look for
#: `ontology.<PARENT>.suppress` and `ontology.<PARENT>.<TYPE>.suppress`,
#: which the schema does not declare. `ontology.suppress` (v6.3.2, SPEC F2).
ONTOLOGY_LEVEL_SUGARS = ("suppress",)
SUGAR_FIELDS = ONTOLOGY_SUGARS + PROTAGONIST_SUGARS + ONTOLOGY_LEVEL_SUGARS


def load_pack(pack_path: str | Path) -> uri_mod.PackIndex:
    result = loader.load_repaired(pack_path)
    if result.data is None:
        raise RefError(f"{pack_path}: the pack will not load — {result.error}")
    return uri_mod.index_pack(result.data)


def resolve_document(doc: dict, pack: uri_mod.PackIndex) -> Resolution:
    """Resolve every ref in a bundle instance. Errors accumulate.

    Accumulating rather than raising on the first is deliberate: an author with
    four bad refs should learn about four, not be handed them one compile at a
    time.
    """
    resolution = Resolution()

    def walk(node: Any, path: tuple[str, ...]) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in SUGAR_FIELDS and isinstance(value, list):
                    resolved = [
                        _entry(entry, pack, resolution, path + (key,), index)
                        for index, entry in enumerate(value)
                    ]
                    resolution.entries["/".join(path + (key,))] = [
                        r for r in resolved if r is not None
                    ]
                walk(value, path + (str(key),))
        elif isinstance(node, list):
            for index, item in enumerate(node):
                walk(item, path + (str(index),))

    walk(doc, ())
    return resolution


def _entry(entry, pack, resolution, path, index) -> ResolvedEntry | None:
    where = "/".join(path) + f"[{index}]"
    adornments: dict = {}
    tokens_spec: Any = entry

    if isinstance(entry, dict):
        adornments = {k: v for k, v in entry.items() if k != "tokens"}
        tokens_spec = entry.get("tokens")

    if isinstance(tokens_spec, str):
        resolution.literals += 1
        return ResolvedEntry([tokens_spec], adornments, "literal")
    if isinstance(tokens_spec, list):
        resolution.literals += 1
        return ResolvedEntry([t for t in tokens_spec if isinstance(t, str)],
                             adornments, "literal")
    if isinstance(tokens_spec, dict) and "ref" in tokens_spec:
        address = tokens_spec["ref"]
        values, problem = uri_mod.resolve(address, pack)
        if problem is not None:
            resolution.errors.append(
                f"{where}: unresolved ref {address!r} — {problem.reason}"
            )
            return None
        if values is None:
            resolution.errors.append(
                f"{where}: ref {address!r} addresses an artifact the compiler was "
                "not given. A13 says resolution happens where the full set is "
                "held; this compile holds the linguistic pack only."
            )
            return None
        resolution.refs_resolved += 1
        return ResolvedEntry(list(values), adornments, address)

    resolution.errors.append(
        f"{where}: entry declares no usable tokens (got {tokens_spec!r})"
    )
    return None


def resolve_or_raise(doc: dict, pack: uri_mod.PackIndex) -> Resolution:
    resolution = resolve_document(doc, pack)
    if not resolution.ok:
        raise RefError(
            f"{len(resolution.errors)} unresolved ref(s):\n  "
            + "\n  ".join(resolution.errors)
        )
    return resolution
