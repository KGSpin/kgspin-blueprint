"""The DECLARED INGEST CHAIN on a genre: read it, and say which of three states it is in.

RULING: CEO 2026-09-11, binding — "document normalization is a DECLARED genre
feature". The genre schema gains `ingest:` (`normalizer`, `plugins`,
`text_of_record`), core's preprocess resolves the declared chain through the
engine registry, and a runner handed text with no chain provenance refuses.

WHAT PROBLEM THIS SOLVES. Normalization is the first thing that happens to a
document and was the only step in the pipeline nobody declared. Which normalizer
ran, which plugins, in which order, at which version, lived in whichever runner
invoked it — so two runs of "the same" corpus could disagree about the TEXT
before any extraction claim was made, and no ledger row would say so. Every
offset, every evidence span and every digest downstream is an assertion about one
particular string. A string with no provenance makes all of them unattributable.

THREE STATES, AND KEEPING THEM APART IS THE WHOLE JOB:

  UNDECLARED    the genre carries no `ingest:` at all. Nobody has said what
                happens to these documents. WARNS — and does not refuse, by the
                CEO's ruling, because every genre in the fleet predates the slot
                and refusing would take the fleet down to land a declaration.
  UNRESOLVABLE  the chain is declared and at least one entry is `@UNREGISTERED`:
                the names are known and the registry entries are not minted yet.
                WARNS, naming the entries. This is a DIFFERENT fact from
                undeclared and the reason it needs its own state is that the
                alternative — writing a plausible-looking fake version — produces
                a file that reads as pinned and resolves to nothing.
  PINNED        every entry is `<name>@<version>` against a real version. Clean.

A FOURTH STATE, ADDED 2026-09-28 (sprint-genre-skeletons-all-corpora-20260928):

  EMPTY         `normalizer: null` with `plugins: []` — the DECLARED EMPTY CHAIN.
                The genre exists (a skeleton, so a corpus can be bound to it) and
                no lander pulls its documents yet, so no normalizer is KNOWN. WARNS,
                with its own message: "nobody has said" (UNDECLARED) and "nobody can
                know yet" are different facts (no lander pulls the form, or several
                do and each normalizes it its own way — a genre has ONE normalizer), and naming a plausible normalizer
                instead would be the fake pin the `@UNREGISTERED` marker exists to
                prevent, one step earlier. An ABSENT normalizer is still a problem.

NOTHING IN THIS FILE NAMES A NORMALIZER OR A PLUGIN. The chains are genre
content; this module knows the SHAPE of an entry and the three states, and
nothing about which components exist — that is the engine registry's, and core
resolves against it. The same rule `scripts/v63/bind.py` keeps for kinds and
`scripts/v63/selfref.py` for closed classes.

WHY THE WARNING IS RAISED AT VALIDATION AND NOT AT "COMPILE". There is no genre
compiler in this repo — a genre is READ (by `run_gates`, by
`scripts/genre_digest.py`, and at runtime by core). So the warning is raised
where a genre is judged, which is `Conformance.check_instance`, and it therefore
lands in the gate report as a row per genre. Core's own refusal at preprocess is
core's item and is not this repo's.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

#: The version an author writes when the component is named but not yet minted
#: in the engine registry. Uppercase and unmistakable on purpose: a reader
#: skimming a genre file must not be able to mistake it for a real pin.
UNREGISTERED = "UNREGISTERED"

#: `<name>@<version>`. The name is a registry key (lower_snake, optionally dotted
#: into a family and an engine, `family.engine` — the shape the demo app's
#: normalizer registry mints, DESIGN-20261005); the version is whatever the
#: registry mints, so it is deliberately loose here — whether it is PINNED and
#: REGISTERED is `normalizer_registry.py`'s refusal, not this reader's state.
ENTRY = re.compile(r"^(?P<name>[a-z0-9_]+(?:\.[a-z0-9_]+)*)@(?P<version>\S+)$")

UNDECLARED, UNRESOLVABLE, PINNED = "undeclared", "unresolvable", "pinned"
EMPTY = "empty"

#: The one field that is not a component reference.
TEXT_OF_RECORD = "text_of_record"


@dataclass(frozen=True)
class Component:
    """One declared component and how it was spelled."""
    role: str            # "normalizer" | "plugin"
    raw: str
    name: str = ""
    version: str = ""

    @property
    def registered(self) -> bool:
        return bool(self.version) and self.version != UNREGISTERED

    @property
    def malformed(self) -> bool:
        return not self.name


@dataclass
class Chain:
    """One genre's declared ingest chain, and the state it is in."""
    state: str = UNDECLARED
    components: tuple[Component, ...] = ()
    text_of_record: str = ""
    note: str = ""
    problems: list[str] = field(default_factory=list)

    @property
    def unregistered(self) -> tuple[str, ...]:
        return tuple(c.raw for c in self.components
                     if not c.registered and not c.malformed)

    @property
    def declared(self) -> bool:
        return self.state != UNDECLARED


def _component(role: str, raw: object) -> Component:
    text = str(raw or "").strip()
    match = ENTRY.match(text)
    if match is None:
        return Component(role=role, raw=text)
    return Component(role=role, raw=text, **match.groupdict())


def read(document: object) -> Chain:
    """The chain a genre declares. Never raises; a malformed block is a problem
    on the chain, because a genre that cannot be read still has to be reported."""
    if not isinstance(document, dict):
        return Chain()
    block = document.get("ingest")
    if block is None:
        return Chain()
    if not isinstance(block, dict):
        return Chain(state=UNRESOLVABLE, problems=[
            f"`ingest:` is {type(block).__name__}, not a map of normalizer, "
            "plugins and text_of_record"])

    problems: list[str] = []
    components: list[Component] = []

    normalizer = block.get("normalizer")
    if "normalizer" in block and normalizer is None and block.get("plugins") == []:
        text_of_record = str(block.get(TEXT_OF_RECORD) or "").strip()
        problems = [] if text_of_record else [
            f"`ingest:` declares no `{TEXT_OF_RECORD}:`, even for an empty chain."]
        return Chain(state=EMPTY, text_of_record=text_of_record,
                     note=" ".join(str(block.get("note") or "").split()),
                     problems=problems)
    if normalizer is None:
        problems.append(
            "`ingest:` declares no `normalizer:`. A document has one text of "
            "record, so it has exactly one normalizer; a chain of plugins with "
            "nothing to run them is not a declaration.")
    else:
        components.append(_component("normalizer", normalizer))

    plugins = block.get("plugins")
    if plugins is None:
        problems.append(
            "`ingest:` declares no `plugins:`. An EMPTY LIST is the declaration "
            "that the normalizer runs alone; absent is not — the two are "
            "different facts and only one of them is a decision.")
    elif not isinstance(plugins, list):
        problems.append(f"`ingest.plugins` is {type(plugins).__name__}, not a list")
    else:
        components.extend(_component("plugin", p) for p in plugins)

    for component in components:
        if component.malformed:
            problems.append(
                f"`ingest` {component.role} {component.raw!r} is not "
                f"`<name>@<version>`. A component with no version is a component "
                f"nobody can resolve, and `@{UNREGISTERED}` is how an author says "
                "'named, not yet minted' without writing a version that looks real.")

    text_of_record = str(block.get(TEXT_OF_RECORD) or "").strip()
    if not text_of_record:
        problems.append(
            f"`ingest:` declares no `{TEXT_OF_RECORD}:`. Every stored offset, "
            "span and digest is an assertion about one string; this is the field "
            "that says whether that string is persisted or recomputed.")

    chain = Chain(state=PINNED, components=tuple(components),
                  text_of_record=text_of_record,
                  note=" ".join(str(block.get("note") or "").split()),
                  problems=problems)
    if problems or chain.unregistered:
        chain.state = UNRESOLVABLE
    return chain


def notices(document: object, *, where: str = "genre") -> list[str]:
    """The warnings one genre earns for its chain, in the order an author reads.

    A LIST AND NOT A BOOLEAN, because "this genre has not declared" and "this
    genre has declared and three of its five components are unminted" are two
    different pieces of work for two different people.
    """
    chain = read(document)
    if not chain.declared:
        return [
            f"{where}: NO DECLARED INGEST CHAIN. `ingest:` is absent, so nothing "
            "in this repo says which normalizer and which plugins turn a document "
            "of this form into the text of record — and every offset, span and "
            "digest downstream is an assertion about a string with no provenance. "
            "Declare `ingest: {normalizer, plugins, text_of_record}`. A WARNING and not a refusal for now: every genre in the "
            "fleet predates the slot."
        ]
    out = list(chain.problems)
    if chain.state == EMPTY:
        out.append(
            f"{where}: the ingest chain is DECLARED EMPTY — `normalizer: null`, "
            "`plugins: []`. No normalizer is declared for this document form: "
            "no lander pulls it yet, or the landers that do have not converged on "
            "one (the note says which). Core's preprocess has nothing to resolve."
            + (f" Note: {chain.note}" if chain.note else ""))
        return out
    if chain.unregistered:
        out.append(
            f"{where}: the ingest chain is DECLARED and NOT RESOLVABLE — "
            f"{len(chain.unregistered)} component(s) carry `@{UNREGISTERED}`: "
            f"{', '.join(chain.unregistered)}. Core's preprocess resolves the "
            "chain through the engine registry and will not find these. The names "
            "are the declaration; the versions arrive when the owning lane "
            "registers them."
            + (f" Note: {chain.note}" if chain.note else ""))
    return out
