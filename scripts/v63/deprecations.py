"""Retired keys on the v6.3 line, read from the dictionary that declares them.

WHAT A DEPRECATION IS, as distinct from the two things it keeps being confused
with:

  a KILL (`scripts/v63/migration.py`)  a key that died between v6.2 and v6.3.
        Line-wide, shared by every dictionary on the line, and every entry
        carries a destination or the ruling that deleted it.
  a RENAME (`legacy_key_index.renamed_from`)  the content survives under a new
        name, INSIDE the line, between two live v6.3 versions.
  a DEPRECATION (`legacy_key_index.deprecated`)  the content does not survive and
        there is nothing to rewrite the instance to — the field was a placeholder
        nothing read, or the mechanism it governed is gone. Also inside the line,
        also per-version: legal in the version before it, illegal from its own.

WHY THIS MODULE EXISTS AND DOES NOT HOLD A LIST. Two gates owe the author the same
answer about the same key — `scripts/v63/conformance.py` at validate and
`scripts/v63/compile_v63.py` at compile — and a deprecation that one enforces and
the other does not is worse than no deprecation at all: it makes "did this key
matter" depend on which command you happened to run. So the SSOT is the
dictionary's own `legacy_key_index.deprecated:` block, and both readers arrive
here. Nothing in this file names a key.

WHICH DICTIONARY. `for_version()` reads the ARCHIVE — `references/schemas/v<version>
.yaml` — because that is what the instance's own `bundle_schema_version` field
NAMES ("names the archived schema this file conforms to"). The archive is
byte-identical to the authored design file, asserted by the drift test in
tests/test_schema_v634_deprecations.py and by the derived-artifact gate that regenerates
it, so this is not a second opinion about the same version — it is the recorded
one. `from_index()` takes an already-loaded index instead, which is how
`Conformance` uses it: that gate was pointed at a specific dictionary by its
caller and must answer for THAT file, design or archive.

A VERSION WITH NO ARCHIVE resolves to NO deprecations rather than to an error.
An instance declaring a version this repo has never seen is already reported as a
wall of unknown keys by the conformance gate (`run_gates._dictionary_for` falls
through to the current dictionary and says so); a second, quieter failure mode
here would only make the first harder to read.

BOTH SECTIONS ARE ENFORCEABLE FROM v6.3.5. Through v6.3.4 this module read only
`deprecated:`, so the COMPILER refused a deprecated key and let a RENAMED one
through — where the fixed key list in `compile_v63` then dropped it in silence.
That is exactly how `subject_type` and `object_type` survived four versions
declared REQUIRED and carried into no artifact. `Rename` below gives a rename the
same shape a deprecation has — a key, a scope, and a loud failure — so one walker
can refuse both and the two answers cannot drift apart. The difference that
remains is the one that matters: a rename has a DESTINATION and a deprecation
does not, and the two messages say so.

THE INDEX ACCUMULATES. Each dictionary on the line carries every earlier entry
forward verbatim and appends its own, because the index is read from the version
the instance names — an entry dropped on a later version is an answer that
silently stops being given. `carried_forward()` is the check.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import loader

REPO = Path(__file__).resolve().parents[2]
ARCHIVE = REPO / "references" / "schemas"

REQUIRED = ("key", "path", "since", "legal_through", "disposition", "reason",
            "ruling")

RENAME_REQUIRED = ("key", "now", "path", "since", "legal_through", "why", "ruling")

#: Conversions a rename may declare, so `scripts/v63/migration.py` can REWRITE an
#: instance rather than only refusing it. Closed vocabulary: a conversion the
#: migration does not implement must fail here, at the declaration, and not at
#: the moment an author runs the step.
#:
#:   scalar_to_one_element_list   `k: X` under the old name becomes `now: [X]`,
#:                                and where BOTH spellings are present the scalar
#:                                is simply dropped (the list is authoritative).
#:                                where BOTH places are set and differ the step refuses.
CONVERSIONS = ("", "scalar_to_one_element_list", "move_to_path")

#: `under: "."` scopes an entry to the TOP LEVEL of the instance (6.3.48): a key that
#: moved from the top level to a child of the same name must not be read as the old
#: place where it now lives. Both path spellings the walkers use (`/key` and
#: `<name>/key`) hold exactly one slash at the top level.
TOP_LEVEL = "."


def _applies(under: str, where: str) -> bool:
    if not under:
        return True
    if under == TOP_LEVEL:
        return where.count("/") == 1
    return f"/{under}/" in where or where.endswith(f"/{under}")


def _unorphaned(text: str) -> str:
    """`text` with whitespace collapsed and without a closer whose opener was cut.

    The public copy of a dictionary drops the front of a ruling or a note that names an internal
    record (`scripts/schema/public_schema.py`), which can leave the tail of a quotation or parenthesis
    it opened: `… then is refused")`. Wrapped in the message's own brackets, that read `refused"))`. A
    `)` with no `(` before it is dropped, and so is the first `"` when the count is odd: the cut is
    always at the front, so the orphan is the earliest one. Balanced text is returned unchanged."""
    text, depth, kept = " ".join((text or "").split()), 0, []
    for ch in text:
        if ch == ")" and depth == 0:
            continue
        depth += {"(": 1, ")": -1}.get(ch, 0)
        kept.append(ch)
    text = "".join(kept)
    if text.count('"') % 2:
        text = text.replace('"', "", 1)
    return text


def _ruling_note(ruling: str) -> str:
    """The ruling as the message's closing parenthetical."""
    return f"({_unorphaned(ruling)})"


@dataclass(frozen=True)
class Deprecation:
    key: str
    path: str
    since: str
    legal_through: str
    disposition: str
    reason: str
    ruling: str
    why: str = ""
    #: Optional parent scope, honoured exactly as `renamed_from.under` is. A
    #: RENAME needs it (the whole reason `window_tokens` was renamed is that a
    #: dead pipeline knob claims the same name elsewhere, and the gate must not
    #: hand that one the licensing-cue destination). A DEPRECATION normally does
    #: not: it kills the name, and the answer is correct wherever the name turns
    #: up. Declared here so a future scoped deprecation is expressible rather
    #: than requiring a second mechanism.
    under: str = ""

    @property
    def loud_failure(self) -> str:
        """The message a gate owes an author who declares this key.

        Gate G-E: "declaring a killed key must fail compile naming its
        disposition, never fail silently." `unknown key 'hub_eligible'` is true
        and useless — it reads as a typo, and the author's next move is to look
        for the correct spelling of a field that no longer exists.
        """
        reason = " ".join((self.reason or "").split())
        # THE MIGRATION SENTENCE IS CONDITIONAL, and it has to be. It named a
        # command unconditionally until 2026-09-12, when v6.3.8 deprecated two
        # keys on a line whose `domain_version` and `bundle_schema_version` had
        # diverged four hops earlier — `migration.step_to` refuses a step that
        # lands on a version with no entry, and `migration` itself refuses an
        # instance whose domain version is not the step's `frm`. So the advice
        # sent an author to a command that cannot run on their file, which is
        # worse than no advice: they conclude the gate is broken rather than that
        # the key is gone. Imported lazily because `migration` imports THIS
        # module; a top-level import would be a cycle.
        try:
            from . import migration as _migration
            _migration.step_to(self.since)
            how = (f"`python -m scripts.v63.migration --to {self.since}` "
                   "strips it")
        except Exception:
            how = ("this repo declares no migration step landing on "
                   f"v{self.since}, so remove it by hand or through the "
                   "generator that emits the instance")
        return (
            f"`{self.key}` is DEPRECATED in v{self.since}. "
            f"{self.disposition}, reason: {reason} "
            f"There is no destination — REMOVE the key "
            f"(legal through v{self.legal_through}; {how}). "
            f"{_ruling_note(self.ruling)}"
        )

    def applies_at(self, where: str) -> bool:
        """Does this entry answer for a key found at `where`?

        `where` is the conformance gate's slash-joined path through the instance.
        An unscoped entry answers everywhere; a scoped one only under its parent,
        the same test `Conformance._renamed` makes.
        """
        return _applies(self.under, where)


class DeprecationDefect(ValueError):
    """A `deprecated:` entry that cannot be enforced. Named, with what is missing."""


@dataclass(frozen=True)
class Rename:
    """A key whose CONTENT survives under a new name, inside the v6.3 line."""
    key: str
    now: str
    path: str
    since: str
    legal_through: str
    why: str
    ruling: str
    under: str = ""
    #: How an instance is rewritten, if this rename can be applied mechanically.
    #: Empty means "the emitting generator already writes the new name" — which
    #: was true of the 6.3.3 rename and is the reason the field is optional.
    conversion: str = ""

    @property
    def loud_failure(self) -> str:
        """The message a gate owes an author who declares this key.

        Carries the DESTINATION, which is the whole difference from a
        deprecation: `unknown key 'subject_type'` sends an author looking for a
        spelling, and the answer they need is "the array is the only spelling".
        """
        why = _unorphaned(self.why)
        fix = (f"`python -m scripts.v63.migration --to {self.since}` rewrites it"
               if self.conversion else "the emitting generator writes the new name")
        return (
            f"`{self.key}` is RENAMED in v{self.since}. It went to: `{self.now}` "
            f"(same field, same meaning, new name; legal through "
            f"v{self.legal_through}; {fix}). {_ruling_note(self.ruling)}"
            + (f" {why}" if why else ""))

    def applies_at(self, where: str) -> bool:
        """Does this entry answer for a key found at `where`? See `Deprecation`."""
        return _applies(self.under, where)


def renames_from_index(index: dict | None) -> list[Rename]:
    """Every rename declared by an already-loaded `legacy_key_index:`.

    REFUSES a malformed entry, exactly as `from_index` does and for the same
    reason. Also refuses a `conversion:` nobody implements: a declaration whose
    conversion is a typo would present as a rename the migration silently
    declines to apply, which is the shape of failure this line keeps hitting.
    """
    raw = (index or {}).get("renamed_from") or []
    out: list[Rename] = []
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise DeprecationDefect(
                f"legacy_key_index.renamed_from[{i}] is {type(entry).__name__}, "
                "not a record")
        missing = [f for f in RENAME_REQUIRED if not str(entry.get(f) or "").strip()]
        if missing:
            raise DeprecationDefect(
                f"legacy_key_index.renamed_from[{i}] "
                f"({entry.get('key') or 'unnamed'}) is missing {missing}. A rename "
                "an author cannot act on is not a rename.")
        conversion = str(entry.get("conversion") or "")
        if conversion not in CONVERSIONS:
            raise DeprecationDefect(
                f"legacy_key_index.renamed_from[{i}] ({entry['key']}) declares "
                f"conversion {conversion!r}, which no migration step implements "
                f"(known: {[c for c in CONVERSIONS if c]}).")
        out.append(Rename(
            key=str(entry["key"]), now=str(entry["now"]), path=str(entry["path"]),
            since=str(entry["since"]), legal_through=str(entry["legal_through"]),
            why=str(entry["why"]), ruling=str(entry["ruling"]),
            under=str(entry.get("under") or ""), conversion=conversion))
    return out


def renames_for_version(version: str, archive_dir: Path | str = ARCHIVE) -> list[Rename]:
    """Every key an instance declaring `version` must write under its new name."""
    if not str(version or "").strip():
        return []
    return renames_from_index(index_for(version, archive_dir))


def from_index(index: dict | None) -> list[Deprecation]:
    """Every deprecation declared by an already-loaded `legacy_key_index:`.

    REFUSES on a malformed entry rather than skipping it. A skipped entry is a
    deprecation the dictionary claims and no gate enforces, which is the exact
    shape of failure this module was written to prevent — and it would present as
    a clean gate run.
    """
    raw = (index or {}).get("deprecated") or []
    out: list[Deprecation] = []
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise DeprecationDefect(
                f"legacy_key_index.deprecated[{i}] is {type(entry).__name__}, "
                "not a record")
        missing = [f for f in REQUIRED if not str(entry.get(f) or "").strip()]
        if missing:
            raise DeprecationDefect(
                f"legacy_key_index.deprecated[{i}] "
                f"({entry.get('key') or 'unnamed'}) is missing {missing}. A "
                "deprecation an author cannot act on is not a deprecation.")
        out.append(Deprecation(
            key=str(entry["key"]),
            path=str(entry["path"]),
            since=str(entry["since"]),
            legal_through=str(entry["legal_through"]),
            disposition=str(entry["disposition"]).strip(),
            reason=str(entry["reason"]),
            ruling=str(entry["ruling"]),
            why=str(entry.get("why") or ""),
            under=str(entry.get("under") or ""),
        ))
    return out


def archive_for(version: str, archive_dir: Path | str = ARCHIVE) -> Path:
    return Path(archive_dir) / f"v{version}.yaml"


def index_for(version: str, archive_dir: Path | str = ARCHIVE) -> dict:
    """The `legacy_key_index:` of the archived dictionary this version names."""
    path = archive_for(version, archive_dir)
    if not path.is_file():
        return {}
    data = loader.load_repaired(path).data or {}
    index = data.get("legacy_key_index")
    return index if isinstance(index, dict) else {}


def for_version(version: str, archive_dir: Path | str = ARCHIVE) -> list[Deprecation]:
    """Every key an instance declaring `version` may not carry."""
    if not str(version or "").strip():
        return []
    return from_index(index_for(version, archive_dir))


def by_key(entries: list[Deprecation]) -> dict[str, Deprecation]:
    return {entry.key: entry for entry in entries}


def carried_forward(earlier: dict, later: dict) -> list[str]:
    """Index entries `earlier` declares that `later` dropped.

    Both arguments are `legacy_key_index:` blocks. Checked over BOTH sections,
    because a rename and a deprecation are lost the same way: the index is read
    from the version the instance names, so dropping an entry on a later version
    is not a tidy-up, it is an answer that stops being given with no failure
    anywhere to notice it.
    """
    lost = []
    for section in ("renamed_from", "deprecated"):
        before = {str(e.get("key")) for e in (earlier.get(section) or [])
                  if isinstance(e, dict)}
        after = {str(e.get("key")) for e in (later.get(section) or [])
                 if isinstance(e, dict)}
        lost.extend(f"{section}.{key}" for key in sorted(before - after))
    return lost
