"""The anchor object: sugar defaults, legal adornments, and EFFECTIVE rendering.

The requirement: "Adornment DEFAULTS per sugar (not only legal values)
+ the conformance tool must render EFFECTIVE adornments (literal + inherited
defaults) for any entry."

PROVISIONAL AUTHORITY. The requirement places this table in the engine capability registry,
which does not exist yet (it is the code round's first deliverable). Until it
does, the table below is transcribed from anchor-object.SPEC-v6.3.md — the
ratified source — and every cell records where it came from. Three states, kept
distinct on purpose:

    RATIFIED   the spec declares this default in words.
    NO_DEFAULT the adornment is optional with no default: absent means absent.
    UNDECLARED the spec admits the adornment but declares no default, and an
               entry that omits it has no defined behaviour. `render()` reports
               UNDECLARED rather than inventing a value, because inventing one
               here would put engine behaviour in a gate module where nobody
               would look for it.

EVERY DEFAULT IS DECLARED (2026-08-29). All eight formerly-undeclared defaults are now
declared in the anchor spec's "Declared adornment DEFAULTS" table and are
transcribed below. UNDECLARED is kept as a state, not deleted: it is how the
next admitted-but-undeclared adornment gets reported instead of guessed.

THE MIGRATION RULE, also enforced here: any legacy stoplist entry surviving
lean-start migration carries an EXPLICIT `match:` — no entry may rely on either
era's default across the migration boundary.
"""

from __future__ import annotations

from dataclasses import dataclass

RATIFIED = "ratified-default"
NO_DEFAULT = "no-default"
UNDECLARED = "UNDECLARED-in-spec"

SOURCE = "anchor-object.SPEC-v6.3.md"


@dataclass(frozen=True)
class Sugar:
    name: str
    use: str
    defaults: dict[str, str]       # adornment -> default value
    undeclared: tuple[str, ...]    # admitted, but no default declared
    legal: dict[str, tuple[str, ...] | None]  # adornment -> legal values (None = free-form)


# The discriminated union, keyed by `use:`. Attribute sets from the spec's table.
_MATCH = ("word_boundary", "exact", "compositional", "whole_surface")
#: The `match` modes an ANCHOR (`use: assert`) or a KEYWORD (`use: capture`) entry may declare — kgspin-core's
#: `_ANCHOR_MATCH` (capabilities/adornments.py:140 @ d097a0193), which refuses `whole_surface` on both at load. Until
#: the reader-alignment fix this table admitted `whole_surface` there too, so an entry passed blueprint's
#: gates and was refused by the reader (core is the reader, so blueprint follows it). `whole_surface` stays legal on
#: `stoplist` / `suppress` (use: suppress) and `self_reference`.
_ANCHOR_MATCH = ("word_boundary", "exact", "compositional")
#: The `match` modes a SUPPRESS entry (`stoplist`, `ontology.suppress`) may declare — kgspin-core's `_SUPPRESS_MATCH`
#: (capabilities/adornments.py:141 @ d097a0193), which refuses `word_boundary` there at load. Fixed in
#: the reader-alignment fix (align to core, the reader). `self_reference` (use:
#: resolve) keeps all four, as core's `resolve` does.
_SUPPRESS_MATCH = ("whole_surface", "compositional", "exact")
#: A type's `stoplist` takes one more (schema 6.3.54): `last_word` refuses THAT type to a name ending in the word, so it
#: has no meaning on `ontology.suppress`, which has no type.
_STOPLIST_MATCH = ("whole_surface", "last_word", "compositional", "exact")
_CASE = ("sensitive", "insensitive", "positional")

#: What an ABSENT adornment means where the absence is not one of the legal values (the entry-grammar export's
#: `meaning_when_absent`, from core).
ABSENT_MEANS: dict[tuple[str, str], str] = {
    ("anchors", "position"): (
        "the token is matched inside the mention's own surface at a word boundary, wherever it stands (core "
        "flow/spine_bindings.py:4882-5165, execution/anchor_match.py:337-339 @ d097a0193); with a `position` it is "
        "matched adjacent on that side"),
}

SUGARS: dict[str, Sugar] = {
    "anchors": Sugar(
        name="anchors",
        use="assert",
        defaults={"match": "word_boundary", "case": "insensitive"},
        undeclared=(),
        legal={
            "position": ("leading", "trailing", "adjacent"),
            # `replace` is RESERVED in core and refused at load (capabilities/adornments.py:81-86, :356-361 @
            # d097a0193: "NOT DRAFTED. No behaviour exists to bind").
            "surface": ("keep", "strip"),
            "role": ("delimiter",),
            "match": _ANCHOR_MATCH,
            "case": _CASE,
            # SCHEMA v6.3.6 — the seat-binding constraint (`bind`). ADMITTED
            # here with NO legal-value tuple, and that is not a gap: its legal
            # values are two CLOSED KIND VOCABULARIES declared in the
            # dictionary's own `bind_contract:` header, and a copy of them in
            # this table would be a second opinion about which kinds exist.
            # `scripts/compiler/bind.py` is the one reader and produces the refusal;
            # `conformance._entries` calls it on every anchor entry. Without this
            # line a perfectly good `bind:` would be reported as an adornment
            # `use=assert` does not admit — which is exactly what the table is
            # for, and exactly the wrong answer here.
            #
            # It is admitted on `anchors` ONLY. A `bind` on `keywords`,
            # `stoplist` or `negation` is still refused by this table, because a
            # binding constraint is about the two SEATS of an edge and those
            # sugars form no edge. That refusal is the reason `bind` is not
            # simply added to every union.
            #
            # The `anchors` sugar is shared by TYPE anchors and RELATIONSHIP
            # anchors, and a type anchor forms no edge either — but this table is
            # keyed on the SUGAR and cannot tell the two apart. That refusal
            # therefore lives where the position is known:
            # `bind.check_entry_at()`, called from `conformance._entries` with
            # the path. Recorded here so a reader of this line does not conclude
            # a `bind` on a type anchor is admitted.
            "bind": None,
            # SCHEMA v6.3.7 — the two ROLE SUB-BLOCKS of a multi-role `use:`.
            # ADMITTED here with no legal-value tuple, on exactly the argument
            # `bind` above carries: their legal FIELDS are declared in the
            # dictionary's own `role_contract:` header, and a copy of them in
            # this table would be a second opinion about what a role admits.
            # `scripts/compiler/roles.py` is the one reader and produces the refusal;
            # `conformance._entries` calls it on every anchor entry with the
            # PATH, which is what separates a domain-type anchor (where the
            # shape is legal) from the parent tier and the relationship tier
            # (where it is not). Without these two lines a perfectly good
            # `trigger:` would be reported as an adornment `use=assert` does not
            # admit — which is what the table is for, and the wrong answer here.
            "assert": None,
            "trigger": None,
            # SCHEMA v6.3.37 - ANCHOR BIRTH. ADMITTED here, as
            # this table is version-free; the version floor, `adjacent` and the `birth_max_tokens` rules are
            # `scripts/compiler/anchor_birth.py`'s, which both gates call. No default rendered (absent = false / 4 in core).
            "birth": (True, False),
            "birth_max_tokens": None,
        },
    ),
    "keywords": Sugar(
        name="keywords",
        use="capture",
        defaults={"match": "word_boundary", "case": "insensitive"},
        undeclared=(),
        legal={
            "require_proper_modifier": (True, False),
            "capture_patterns": None,
            "match": _ANCHOR_MATCH,
            "case": _CASE,
        },
    ),
    "stoplist": Sugar(
        name="stoplist",
        use="suppress",
        defaults={"match": "whole_surface", "case": "insensitive"},   # the declared defaults
        undeclared=(),
        # SCHEMA v6.3.36 - `zero_determiner` (the zero-determiner sieve). ADMITTED here, as
        # this table is version-free; its version floor, its `case: positional` requirement and its tier (a domain
        # type's stoplist only) are `scripts/compiler/zero_determiner.py`'s, which both gates call. NO DEFAULT is
        # rendered: absent reads as false in core, and a rendered `false` on every stoplist entry of every older
        # version would be a key those versions never declared.
        legal={"match": _STOPLIST_MATCH, "case": _CASE, "zero_determiner": (True, False)},
    ),
    # `ontology.suppress` (schema v6.3.2) — the TYPE-LESS veto list.
    # Same discriminator and the same union as `stoplist`, because it IS the
    # same anchor-object semantics applied at a different scope; declared as its
    # own sugar rather than aliased so a finding says which list it came from,
    # and so the migration rule (which is about MIGRATED stoplist entries crossing the
    # lean-start boundary) does not fire on a field that has no legacy to
    # migrate from.
    "suppress": Sugar(
        name="suppress",
        use="suppress",
        defaults={"match": "whole_surface", "case": "insensitive"},
        undeclared=(),
        legal={"match": _SUPPRESS_MATCH, "case": _CASE},
    ),
    "self_reference": Sugar(
        name="self_reference",
        use="resolve",
        defaults={
            "referent": "protagonist", "match": "whole_surface", "case": "insensitive",
        },
        undeclared=(),
        legal={"referent": ("protagonist",), "match": _MATCH, "case": _CASE},
    ),
    "similarity_ignore": Sugar(
        name="similarity_ignore",
        use="ignore_in_similarity",
        defaults={},
        undeclared=(),
        legal={},
    ),
    "mutations": Sugar(
        name="mutations",
        use="match_expansion",
        defaults={},
        undeclared=(),
        legal={"rule": None},
    ),
    # `negation` (use=negate) has no row in the anchor spec's union table, but
    # its two adornments now carry declared defaults: a cue with no
    # window would otherwise have no defined reach.
    "negation": Sugar(
        name="negation",
        use="negate",
        defaults={"position": "preceding", "window": 3},
        undeclared=(),
        legal={"position": ("preceding", "following"), "window": None},
    ),
}

#: use -> sugar, FIRST declaration wins.
#:
#: Two sugars now share the `suppress` discriminator (`stoplist` and the v6.3.2
#: type-less `suppress`), and this map is consulted only when an entry overrides
#: `use:` EXPLICITLY. A dict comprehension would have made the LAST declaration
#: win, silently relabelling every explicit `use: suppress` stoplist entry the
#: day the second sugar was added — a behaviour change nobody asked for, hidden
#: in an ordering. First-wins keeps today's resolution exactly as it was; the two
#: unions are identical, so nothing depends on the choice except its stability.
USE_TO_SUGAR: dict[str, Sugar] = {}
for _sugar in SUGARS.values():
    USE_TO_SUGAR.setdefault(_sugar.use, _sugar)
del _sugar


@dataclass
class Adornment:
    value: object
    origin: str  # RATIFIED | "literal" | UNDECLARED


@dataclass
class EffectiveEntry:
    tokens: object
    sugar: str
    use: str
    adornments: dict[str, Adornment]
    problems: list[str]

    def render(self) -> str:
        """One line per entry, the way a reviewer needs to read it."""
        shown = ", ".join(
            f"{k}={a.value!r}" if a.origin != UNDECLARED else f"{k}=<UNDECLARED>"
            for k, a in sorted(self.adornments.items())
        )
        marks = "".join(
            {"literal": "", RATIFIED: "*", UNDECLARED: "!"}[a.origin]
            for a in self.adornments.values()
        )
        return f"[{self.sugar}/{self.use}] tokens={self.tokens!r} {{{shown}}} {marks}"


def normalise_entry(entry: object) -> tuple[object, dict]:
    """Bare-string sugar: "Foo" == {tokens: "Foo"} with the sugar's defaults."""
    if isinstance(entry, str):
        return entry, {}
    if isinstance(entry, dict):
        adornments = {k: v for k, v in entry.items() if k != "tokens"}
        return entry.get("tokens"), adornments
    return entry, {}


def _readable_tokens(tokens: object) -> bool:
    if isinstance(tokens, str):
        return True
    if isinstance(tokens, list):
        return all(isinstance(t, str) for t in tokens)
    return isinstance(tokens, dict)                     # a token map: its `ref` is checked where refs are


LAST_WORD_POSITIONAL = ("match: last_word is not legal beside case: positional: a word inside a name says nothing by its "
                        "capital (use insensitive or sensitive)")


def _last_word_positional(entry: dict) -> bool:
    return entry.get("match") == "last_word" and entry.get("case") == "positional"


def render(entry: object, sugar_name: str) -> EffectiveEntry:
    """Render one entry's EFFECTIVE adornments: literal + inherited defaults."""
    problems: list[str] = []
    sugar = SUGARS.get(sugar_name)
    if sugar is None:
        return EffectiveEntry(entry, sugar_name, "?", {}, [f"no sugar named {sugar_name!r}"])

    tokens, literal = normalise_entry(entry)
    if tokens is None:
        problems.append("entry declares no tokens")
    elif not _readable_tokens(tokens):
        # The ONE token rule (the schema's `entry list`): an entry's tokens are a literal, a list of literals or a
        # `{ref}` map. Anything else would be dropped unread by the compile, so the entry would govern nothing.
        problems.append(f"entry tokens {tokens!r} are not a string, a list of strings or a {{ref}} map")

    # An entry may override the discriminator explicitly.
    #
    # SCHEMA v6.3.7 — `use:` MAY BE A LIST. The list is the MULTI-ROLE spelling
    # and it is not a discriminator override: an entry declaring
    # `use: [assert, trigger]` is still an `anchors` entry and is still governed
    # by the `anchors` union, with the roles adding sub-blocks on top. So this
    # table says nothing about which roles are legal or which combinations are
    # supported — that is `role_contract:` in the dictionary and
    # `scripts/compiler/roles.py` is its one reader. What this table must NOT do is
    # report the list as "not a declared discriminator", which is what it did
    # before the shape existed and which would be the wrong answer about a
    # perfectly good entry.
    declared_use = literal.get("use", sugar.use)
    multi_role = isinstance(declared_use, list)
    use = "+".join(str(u) for u in declared_use) if multi_role else declared_use
    if not multi_role and use != sugar.use and use not in USE_TO_SUGAR:
        problems.append(f"use: {use!r} is not a declared discriminator")
    # The sugar the entry was written under governs, unless the entry overrides
    # `use:` explicitly — only then does the union for that use take over. Going
    # through USE_TO_SUGAR unconditionally would silently swap in whichever
    # sugar happens to share the discriminator.
    union = (sugar if ("use" not in literal or multi_role)
             else USE_TO_SUGAR.get(use, sugar))

    effective: dict[str, Adornment] = {}
    for key, value in literal.items():
        if key == "use":
            continue
        legal = union.legal.get(key, "MISSING")
        if legal == "MISSING":
            problems.append(
                f"adornment {key!r} is not admitted by use={use!r} "
                f"(admitted: {', '.join(sorted(union.legal)) or 'none'})"
            )
        elif legal is not None and value not in legal:
            problems.append(
                f"{key}={value!r} is not legal for use={use!r} "
                f"(legal: {', '.join(str(v) for v in legal)})"
            )
        effective[key] = Adornment(value, "literal")
    if _last_word_positional(literal):
        problems.append(LAST_WORD_POSITIONAL)

    for key, default in union.defaults.items():
        effective.setdefault(key, Adornment(default, RATIFIED))
    for key in union.undeclared:
        effective.setdefault(key, Adornment(None, UNDECLARED))

    return EffectiveEntry(tokens, sugar_name, use, effective, problems)


def a17_violations(entries: list, sugar_name: str) -> list[str]:
    """A migrated stoplist entry must carry an EXPLICIT match adornment."""
    if sugar_name != "stoplist":
        return []
    out = []
    for entry in entries:
        _, literal = normalise_entry(entry)
        if "match" not in literal:
            out.append(
                f"stoplist entry {entry!r} relies on a default `match:` across the "
                "migration boundary — the migration rule requires it explicit"
            )
    return out


# -- the compile-side refusal of reader-refused values -----------------------------------------------------------

#: the adornments whose LEGAL VALUES the compile enforces from this table, because kgspin-core refuses an illegal one at
#: load (capabilities/adornments.py `_ANCHOR_MATCH` / `_SUPPRESS_MATCH` / RESERVED_SURFACES @ d097a0193). Conformance
#: has always enforced the whole table at validate (`render`); until then the compile enforced none of it, so an
#: entry validate refused still compiled to bytes core could not load.
COMPILE_ENFORCED = ("match", "surface")
BAD_VALUE = "validator.adornment.value"


def _sugar_lists(doc: dict):
    """(where, sugar name, entries) for every entry list the table governs at the ontology and relationship tiers."""
    onto = doc.get("ontology") or {}
    if isinstance(onto.get("suppress"), list):
        yield "ontology.suppress", "suppress", onto["suppress"]
    for parent, body in sorted(onto.items()) if isinstance(onto, dict) else ():
        if not isinstance(body, dict):
            continue
        for sugar in ("anchors", "keywords", "stoplist"):
            if isinstance(body.get(sugar), list):
                yield f"ontology.{parent}.{sugar}", sugar, body[sugar]
        for name, spec in sorted(body.items(), key=lambda kv: str(kv[0])):
            if str(name).isupper() and isinstance(spec, dict):
                for sugar in ("anchors", "keywords", "stoplist"):
                    if isinstance(spec.get(sugar), list):
                        yield f"ontology.{parent}.{name}.{sugar}", sugar, spec[sugar]
    for pred, body in sorted((doc.get("relationships") or {}).items()):
        if isinstance(body, dict) and isinstance(body.get("anchors"), list):
            yield f"relationships.{pred}.anchors", "anchors", body["anchors"]


def compile_refusals(doc: dict) -> list[str]:
    """Every `match` / `surface` value an entry declares that this table (equal to the reader's) does not admit."""
    out = []
    for where, sugar_name, entries in _sugar_lists(doc):
        legal = SUGARS[sugar_name].legal
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                continue
            for key in COMPILE_ENFORCED:
                if key in entry and key in legal and legal[key] is not None and entry[key] not in legal[key]:
                    out.append(f"{BAD_VALUE} {where}[{i}].{key} is {entry[key]!r}; `{sugar_name}` admits "
                               f"{' | '.join(map(str, legal[key]))}, and kgspin-core refuses any other at load")
            if _last_word_positional(entry):
                out.append(f"{BAD_VALUE} {where}[{i}]: {LAST_WORD_POSITIONAL}")
    return out
