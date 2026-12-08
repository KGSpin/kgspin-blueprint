"""The MULTI-ROLE `use:` on a type anchor entry — schema v6.3.7, RETRACTED v6.3.8.

READ THIS FIRST IF YOU ARE HERE ABOUT v6.3.8. That version WITHDRAWS the
`trigger` role and the `assert.definitive` field, one version after 6.3.7 shipped
them, so the role vocabulary is `assert` alone and NO combination is supported:
the LIST spelling has nothing legal to say. The mechanism below is unchanged and
still contract-driven — what moved is the contract. A withdrawal is declared in
`role_contract.retracted:` and answered by `Retraction.loud_failure`, in the same
shape `deprecations.Deprecation.loud_failure` uses, because an author with a
week-old instance is owed the RULING and not `unknown role`. The rest of this
docstring describes the shape as 6.3.7 declared it, which is what a 6.3.7
instance is still validated against.


WHAT THE SLOT IS FOR. A ®/™/℠ mark is evidence for two different claims about
the same span: that the marked surface IS a COMMERCIAL_OFFERING (the ENTITY
claim, which the discovery flows read) and that the sentence carrying it is about
offering something (the RELATIONSHIP claim, which the fan-out flows read). Until
6.3.7 an anchor entry could make exactly one of those, so declaring both meant
declaring the token twice — and the day somebody edits one copy the two claims
silently disagree about which surfaces carry the mark.

    CEO 2026-09-11: "for fan out the span is identified as offers via any mark in
    the span then the ents are discovered as proper nouns with typing which may
    or may not need the mark."

So `use:` may be a LIST, and each declared role gets its own sub-block. The
combination vocabulary is CLOSED and lives in the dictionary's own
`role_contract:` header; this module is its one reader, exactly as
`scripts/v63/bind.py` is the one reader of `bind_contract:` and for the same
reason — the validator (at land) and the compiler (at compile) owe an author the
SAME answer about the same role name, and a vocabulary one honours and the other
does not makes "is this a legal role" depend on which command you happened to
run.

NOTHING IN THIS FILE NAMES A ROLE OR A FIELD. A name appearing here would mean
the SSOT had moved out of the schema and into the code.

THREE REFUSALS THAT DEPEND ON WHERE THE ENTRY SITS, and they are the reason
`check_entry_at` takes a path:

  a PARENT-TIER anchor (`ontology.<SPACY_TYPE>.anchors`) may not carry a
  `trigger`. A parent-tier entry flows DOWN to every child of the parent, so the
  trigger would claim sentences for a predicate on behalf of types the author
  never named.

  a RELATIONSHIP anchor may not carry the list spelling at all. It asserts no
  type, so it has no `assert` role for a `trigger` to pair with, and a predicate
  anchor that "triggers" a predicate is a tautology.

  an instance BELOW v6.3.7 may not carry it anywhere — the BUG-333 rule applied
  forwards, exactly as `bind.check_entry_at` applies it: an undeclared key must
  not travel into a compiled artifact whose version cannot explain it.

THE SCALAR SPELLING IS UNTOUCHED. `use: suppress` on an `ontology.suppress` entry
and `use: resolve` on a `protagonist.self_reference` entry are the discriminator
override `scripts/v63/adornments.py` has always read. This module is handed an
entry whose `use:` is a LIST and says nothing about any other entry, which is
what keeps every landed instance behaving after 6.3.7 exactly as it behaved
before.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import deprecations, dictionary

#: The version at which the LIST spelling becomes legal. Below it, a list `use:`
#: is an undeclared shape travelling in an artifact whose version does not define
#: it. Stated once; nothing else in this module compares versions.
SINCE = "6.3.7"
#: The CODE of a retracted-role refusal, as the entry-grammar export cites it (sprint-tuner-loop-fidelity-20261111;
#: the refusal's message is each retraction's `loud_failure`, unchanged).
RETRACTED_CODE = "validator.role.retracted"

#: The role whose sub-block names a PREDICATE, and its two field names. These are
#: the ONLY role and field names in this module, and they are named here for
#: exactly the reason `bind.ROLE_TYPES` is: `triggers()` is a convenience
#: ACCESSOR over one role's block — the fan-in of a predicate's cue sum — and a
#: function that walked the contract to infer which role that is, from which
#: field happens to be typed `REL_NAME key`, would be guessing at what the schema
#: states plainly. Everything that VALIDATES reads the contract and names
#: nothing; only these accessors name a role, and
#: `tests/test_offers_two_modes.py` holds this module to exactly these three.
TRIGGER_ROLE = "trigger"
TRIGGER_PREDICATE = "predicate"
TRIGGER_WEIGHT = "weight"


class RoleDefect(ValueError):
    """A `role_contract:` that cannot be enforced. Named, with what is wrong."""


@dataclass(frozen=True)
class Field:
    """One field of one role's sub-block, as the dictionary declares it."""
    name: str
    value: str
    required: bool
    description: str = ""
    default: object = None


@dataclass(frozen=True)
class Retraction:
    """A role, or one field of a role, that this schema version has WITHDRAWN.

    NEW IN SCHEMA v6.3.8, and the reason it is a first-class record rather than a
    prose note is the INTERVAL: the two names this version withdraws shipped in
    6.3.7 and were gone in 6.3.8. An author with a week-old instance writes a key
    that was correct when they wrote it, and a refusal saying only that the
    header does not declare it reads as a TYPO — it sends them looking for the
    correct spelling of a field that no longer exists. That is gate G-E's
    argument for `legacy_key_index.deprecated:`, and a retracted ROLE needs it at
    least as badly as a retracted key, because the role vocabulary is the one
    place in this schema where the legal set is data.

    `field` is empty for a whole role and names one field otherwise; nothing here
    knows which roles or fields exist.
    """
    role: str
    since: str
    legal_through: str
    reason: str
    ruling: str
    field: str = ""
    destination: str = ""

    @property
    def name(self) -> str:
        return f"{self.role}.{self.field}" if self.field else self.role

    @property
    def loud_failure(self) -> str:
        """The message an author who wrote this is owed, in the shape
        `deprecations.Deprecation.loud_failure` uses. The two are read side by
        side by anyone debugging a refused instance, and a second shape would
        make them look like two unrelated problems."""
        parts = [f"`{self.name}` is RETRACTED in v{self.since}. {self.reason}"]
        if self.destination:
            parts.append(f"It moves to: {self.destination}")
        else:
            parts.append("There is no destination \u2014 REMOVE it.")
        parts.append(f"(legal through v{self.legal_through}; {self.ruling})")
        return " ".join(" ".join(p.split()) for p in parts)


@dataclass(frozen=True)
class Role:
    """One legal role, with the sub-block it admits."""
    name: str
    sugar: str
    description: str
    fields: tuple[Field, ...] = ()

    def field_names(self) -> tuple[str, ...]:
        return tuple(f.name for f in self.fields)

    def required(self) -> tuple[str, ...]:
        return tuple(f.name for f in self.fields if f.required)


@dataclass
class Contract:
    """The closed role vocabulary and combinations one dictionary declares."""
    version: str = ""
    surface: str = ""
    ruling: str = ""
    roles: dict[str, Role] = field(default_factory=dict)
    #: Sorted tuples, so membership is order-free. `[trigger, assert]` and
    #: `[assert, trigger]` are the same declaration and an author who wrote the
    #: second must not be refused for it.
    combinations: tuple[tuple[str, ...], ...] = ()
    #: What this version WITHDREW, keyed by `Retraction.name` (schema v6.3.8).
    retracted: dict[str, Retraction] = field(default_factory=dict)

    def retraction_for(self, role: str, field_: str = "") -> Retraction | None:
        return self.retracted.get(f"{role}.{field_}" if field_ else role)

    def declares(self) -> bool:
        """Does this version admit the LIST spelling at all?

        Keyed on the HEADER rather than on a version floor, exactly as
        `bind.Contract.declares` is: a dictionary declares the contract or it
        does not, and a floor here would be a second opinion about which versions
        admit the shape, living in the reader rather than in the schema.
        """
        return bool(self.roles)

    def supported(self) -> str:
        return ", ".join("[" + ", ".join(c) + "]" for c in self.combinations)

    def refusal(self, uses: tuple[str, ...]) -> str:
        """The message an author who wrote an unsupported combination is owed.

        The shape is fixed and is asserted by test: it names what they wrote and
        the supported set, because a refusal that says only "unsupported" leaves
        the author to discover the set by trying things.
        """
        return (f"use: [{', '.join(uses)}] is not a combination this schema "
                f"supports (supported: {self.supported()})")


def contract(root: dictionary.Node) -> Contract:
    """The `role_contract:` this dictionary declares.

    REFUSES a malformed header rather than returning an empty contract, for the
    reason every reader in this package refuses: an empty contract is a
    vocabulary nobody enforces, and it presents as a clean run.
    """
    raw = root.role_contract or {}
    if not raw:
        return Contract()
    if not isinstance(raw, dict):
        raise RoleDefect(f"role_contract: is {type(raw).__name__}, not a mapping")

    entries = raw.get("roles")
    if not isinstance(entries, list) or not entries:
        raise RoleDefect(
            "role_contract.roles: declares no roles. A role vocabulary with no "
            "members would refuse every list an author could write, which is not "
            "a closed vocabulary — it is a shape nobody can use.")
    roles: dict[str, Role] = {}
    for i, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise RoleDefect(
                f"role_contract.roles[{i}] is {type(entry).__name__}, not a record")
        name = str(entry.get("role") or "").strip()
        if not name:
            raise RoleDefect(f"role_contract.roles[{i}] declares no `role:`")
        if name in roles:
            raise RoleDefect(
                f"role_contract.roles declares {name!r} twice. A duplicate reads "
                "as two roles and enforces as one.")
        description = " ".join(str(entry.get("description") or "").split())
        if not description:
            raise RoleDefect(
                f"role_contract.roles[{i}] ({name}) declares no `description:`. A "
                "role an author cannot tell apart from its neighbour is a role "
                "they will pick by guessing.")
        sugar = str(entry.get("sugar") or "").strip()
        if not sugar:
            raise RoleDefect(
                f"role_contract.roles[{i}] ({name}) declares no `sugar:`. A role "
                "with no sugar is a role no entry list can carry.")
        roles[name] = Role(name=name, sugar=sugar, description=description,
                           fields=_fields(name, entry.get("fields")))

    combos = raw.get("combinations")
    if combos is None:
        combos = []
    if not isinstance(combos, list):
        raise RoleDefect(
            f"role_contract.combinations is {type(combos).__name__}, not a list")
    # EMPTY IS LEGAL ONLY FOR A ONE-ROLE VOCABULARY, and the exception is the
    # rule rather than a hole in it. A combination is a PAIRING: with two or more
    # roles, an empty list would admit every pairing an author could write,
    # including ones with no defined meaning, and that list IS the safety
    # property of the header. With ONE role there are no pairings to admit \u2014
    # this header's own refusal already says so ("One role is the scalar spelling
    # and needs no entry here") \u2014 so demanding one would make a legal
    # vocabulary unexpressible. v6.3.8 is the first version to need it: it
    # retracts `trigger` and leaves `assert` alone.
    if not combos and len(roles) > 1:
        raise RoleDefect(
            f"role_contract.combinations: declares none, and "
            f"role_contract.roles declares {len(roles)} "
            f"({', '.join(sorted(roles))}). A role vocabulary with more than one "
            "member and no supported combinations would admit every pairing an "
            "author could write, including ones with no defined meaning — the "
            "whole safety property of the header is this list.")
    supported: list[tuple[str, ...]] = []
    for i, entry in enumerate(combos):
        if not isinstance(entry, dict):
            raise RoleDefect(
                f"role_contract.combinations[{i}] is {type(entry).__name__}, not "
                "a record")
        uses = entry.get("uses")
        if not isinstance(uses, list) or len(uses) < 2:
            raise RoleDefect(
                f"role_contract.combinations[{i}] declares `uses: {uses!r}`; a "
                "combination is a list of AT LEAST TWO roles. One role is the "
                "scalar spelling and needs no entry here.")
        unknown = [u for u in uses if u not in roles]
        if unknown:
            raise RoleDefect(
                f"role_contract.combinations[{i}] names {unknown}, which "
                f"role_contract.roles does not declare ({', '.join(sorted(roles))})")
        if not " ".join(str(entry.get("why") or "").split()):
            raise RoleDefect(
                f"role_contract.combinations[{i}] gives no `why:`. A combination "
                "with no stated meaning is one a reader has to infer from the "
                "one instance that happens to use it.")
        supported.append(tuple(sorted(str(u) for u in uses)))
    return Contract(version=str(raw.get("version") or ""),
                    surface=str(raw.get("surface") or ""),
                    ruling=" ".join(str(raw.get("ruling") or "").split()),
                    roles=roles, combinations=tuple(supported),
                    retracted=_retracted(raw.get("retracted"), roles))


#: The fields a `retracted:` entry must carry. Same argument as
#: `deprecations.REQUIRED`: without `since` an author cannot tell which version
#: to target, and without `reason` and `ruling` they cannot tell whether the
#: withdrawal was decided or drifted into.
RETRACTED_REQUIRED = ("role", "since", "legal_through", "reason", "ruling")


def _retracted(raw: object, roles: dict[str, Role]) -> dict[str, Retraction]:
    """The `retracted:` section, or a refusal naming what is missing.

    A RETRACTED ROLE MUST NOT ALSO BE DECLARED. The two sections would then
    disagree about the same name, and which answer an author got would depend on
    which check ran first — the identical argument `bind_contract:` and
    `legacy_key_index:` both record for their own vocabularies.
    """
    if raw is None:
        return {}
    if not isinstance(raw, list):
        raise RoleDefect(
            f"role_contract.retracted is {type(raw).__name__}, not a list")
    out: dict[str, Retraction] = {}
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise RoleDefect(
                f"role_contract.retracted[{i}] is {type(entry).__name__}, not a record")
        missing = [k for k in RETRACTED_REQUIRED
                   if not str(entry.get(k) or "").strip()]
        if missing:
            raise RoleDefect(
                f"role_contract.retracted[{i}] declares no "
                f"{', '.join(repr(m) for m in missing)}. Every field is required: "
                "a withdrawal an author cannot date, attribute or understand is "
                "indistinguishable from a key somebody deleted by accident.")
        record = Retraction(
            role=str(entry["role"]).strip(),
            field=str(entry.get("field") or "").strip(),
            since=str(entry["since"]).strip(),
            legal_through=str(entry["legal_through"]).strip(),
            reason=" ".join(str(entry["reason"]).split()),
            ruling=" ".join(str(entry["ruling"]).split()),
            destination=" ".join(str(entry.get("destination") or "").split()),
        )
        if record.name in out:
            raise RoleDefect(
                f"role_contract.retracted declares {record.name!r} twice")
        if not record.field and record.role in roles:
            raise RoleDefect(
                f"role_contract declares {record.role!r} in BOTH `roles:` and "
                "`retracted:`. One name, two answers, and which an author got "
                "would depend on which check ran first.")
        if record.field and record.role in roles and \
                record.field in roles[record.role].field_names():
            raise RoleDefect(
                f"role_contract retracts {record.name!r} and "
                f"role_contract.roles[{record.role}].fields still declares "
                f"{record.field!r}. One name, two answers.")
        out[record.name] = record
    return out


def _fields(role: str, raw: object) -> tuple[Field, ...]:
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise RoleDefect(
            f"role_contract.roles[{role}].fields is {type(raw).__name__}, not a list")
    out: list[Field] = []
    seen: set[str] = set()
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise RoleDefect(
                f"role_contract.roles[{role}].fields[{i}] is "
                f"{type(entry).__name__}, not a record")
        name = str(entry.get("field") or "").strip()
        if not name:
            raise RoleDefect(
                f"role_contract.roles[{role}].fields[{i}] declares no `field:`")
        if name in seen:
            raise RoleDefect(
                f"role_contract.roles[{role}].fields declares {name!r} twice")
        seen.add(name)
        if "required" not in entry:
            raise RoleDefect(
                f"role_contract.roles[{role}].fields[{i}] ({name}) does not say "
                "whether it is `required:`. Omitting the key is an unmade "
                "decision, and this reader will not turn one into the other.")
        out.append(Field(name=name, value=str(entry.get("value") or ""),
                         required=bool(entry.get("required")),
                         description=" ".join(str(entry.get("description") or "").split()),
                         default=entry.get("default")))
    return tuple(out)


def contract_for(version: str,
                 archive_dir: Path | str = deprecations.ARCHIVE) -> Contract:
    """The contract the ARCHIVED dictionary for `version` declares.

    Reads the archive, exactly as `bind.contract_for` does and for the same
    reason: that is what the instance's own `bundle_schema_version` NAMES. A
    version with no archive resolves to a contract that declares nothing — such
    an instance is already reported as a wall of unknown keys by the conformance
    gate, and a second, quieter failure here would only make the first harder to
    read.
    """
    if not str(version or "").strip():
        return Contract()
    path = deprecations.archive_for(version, archive_dir)
    if not path.is_file():
        return Contract()
    return contract(dictionary.load(path))


# -- checking one entry ------------------------------------------------------

@dataclass
class Problem:
    """One thing wrong with one multi-role declaration."""
    level: str      # "error" | "warn"
    message: str

    def __str__(self) -> str:
        return self.message


ERROR, WARN = "error", "warn"


def declared_uses(entry: object) -> tuple[str, ...] | None:
    """The LIST `use:` an entry declares, or None if it declares the scalar.

    The discriminator between the two spellings, in one place, so no caller has
    to decide what "multi-role" means for itself.
    """
    if not isinstance(entry, dict):
        return None
    use = entry.get("use")
    if not isinstance(use, list):
        return None
    return tuple(str(u) for u in use)


def check_entry(entry: object, contract_: Contract) -> list[Problem]:
    """Every problem with the multi-role declaration on ONE entry.

    Structure first, then the combination, then the sub-blocks, in the order an
    author reads them: an entry whose combination is not supported has nothing
    useful to say about its sub-blocks, and reporting both would make the author
    fix the second one.
    """
    uses = declared_uses(entry)
    if uses is None:
        return []
    out: list[Problem] = []

    if not uses:
        return [Problem(ERROR, "use: [] declares no role. An empty list is not "
                               "the scalar spelling and it is not a combination; "
                               "write the role, or drop the key.")]
    withdrawn = [u for u in uses if contract_.retraction_for(u)]
    if withdrawn:
        return [Problem(ERROR, contract_.retraction_for(withdrawn[0]).loud_failure)]
    unknown = [u for u in uses if u not in contract_.roles]
    if unknown:
        return [Problem(
            ERROR,
            f"use names {unknown}, which this schema's `role_contract:` does not "
            f"declare (legal roles: {', '.join(sorted(contract_.roles))})")]
    if len(set(uses)) != len(uses):
        return [Problem(
            ERROR,
            f"use: [{', '.join(uses)}] names a role twice. A repeated role reads "
            "as two declarations and enforces as one.")]
    if not contract_.combinations:
        # A ONE-ROLE VOCABULARY HAS NO LEGAL LIST. Reported as its own message
        # rather than through `refusal()`, whose "supported: " would render
        # empty and read as a bug in the gate rather than as an answer.
        return [Problem(
            ERROR,
            f"use: [{', '.join(uses)}] is a LIST, and this schema supports no "
            f"role combination at all (it declares one role: "
            f"{', '.join(sorted(contract_.roles))}). The list spelling exists to "
            "declare MORE THAN ONE role; write the entry without a `use:` key, "
            "which is the same declaration it has always been.")]
    if tuple(sorted(uses)) not in contract_.combinations:
        return [Problem(ERROR, contract_.refusal(uses))]

    # A sub-block for a role the entry does NOT declare. Checked against the
    # whole vocabulary rather than against the entry's own list, because the
    # author's mistake is a role name they wrote and did not declare — and an
    # adornment that is simply not a role name is the adornment table's business
    # (`scripts/v63/adornments.py`), not this module's.
    for name in contract_.roles:
        if name in entry and name not in uses:
            out.append(Problem(
                ERROR,
                f"the entry carries a {name!r} sub-block and does not declare "
                f"{name!r} in `use:`. A role block nothing reads looks exactly "
                "like a role block something does; declare the role, or remove "
                "the block."))

    for name in uses:
        out.extend(_sub_block(entry, contract_.roles[name], contract_))
    return out


def _sub_block(entry: dict, role: Role,
               contract_: "Contract | None" = None) -> list[Problem]:
    """The sub-block for ONE declared role: presence, keys, required fields."""
    out: list[Problem] = []
    block = entry.get(role.name)
    missing_required = role.required()
    if block is None:
        if missing_required:
            out.append(Problem(
                ERROR,
                f"use declares {role.name!r} and the entry carries no "
                f"{role.name!r} block, which must declare "
                f"{', '.join(missing_required)}. There is no default for those "
                "and inventing one is the one thing this schema may never do."))
        # A role with no required fields falls back to its declared defaults,
        # which is today's behaviour for `assert` — so an entry that adds a
        # second role to an existing anchor does not have to restate what the
        # anchor already did.
        return out
    if not isinstance(block, dict):
        return [Problem(
            ERROR,
            f"the {role.name!r} sub-block is {_kind_of(block)}, not a map of "
            f"[{', '.join(role.field_names()) or 'no fields'}]")]
    for key in block:
        if key in role.field_names():
            continue
        withdrawn = contract_.retraction_for(role.name, key) if contract_ else None
        out.append(Problem(
            ERROR,
            withdrawn.loud_failure if withdrawn else
            f"the {role.name!r} sub-block admits "
            f"[{', '.join(role.field_names()) or 'no fields'}]; {key!r} is "
            "not one of them"))
    for name in missing_required:
        if name not in block:
            out.append(Problem(
                ERROR,
                f"the {role.name!r} sub-block declares no {name!r}, which is "
                "required"))
    return out


#: How the conformance gate spells a path to a TYPE anchor list, and the two
#: positions that are NOT one. Kept as prose-free predicates rather than as a
#: regex over the whole path, because the caller knows the position and the
#: position is the whole of what makes the shape meaningful.
def is_type_anchor(where: str) -> bool:
    """Is this slash-joined path a DOMAIN-TYPE anchors entry?

    `ontology/<PARENT>/<TYPE>/anchors[i]` — three segments after `ontology`, the
    last of which is `anchors`. The PARENT tier (`ontology/<PARENT>/anchors[i]`)
    is deliberately not one: a parent-tier entry flows down to every child, so a
    role that names a predicate there would be claiming sentences on behalf of
    types the author never named.
    """
    where = str(where or "")
    head = where.split("[", 1)[0]
    parts = [p for p in head.split("/") if p]
    if "ontology" not in parts:
        return False
    tail = parts[parts.index("ontology") + 1:]
    return len(tail) == 3 and tail[2] == "anchors"


def check_entry_at(where: str, entry: object, contract_: Contract,
                   *, declared: bool = True) -> list[Problem]:
    """`check_entry`, plus the two rules that depend on WHERE the entry sits."""
    # A RETRACTED ROLE BLOCK IS REFUSED WHETHER OR NOT THE ENTRY DECLARES A
    # `use:` LIST, and this check runs FIRST for that reason. `check_entry`
    # returns early on an entry with no list — so an entry carrying a bare
    # `trigger: {...}` and no `use:` reached no role check at all, and the
    # adornment table admits `trigger` by name (it defers the vocabulary to this
    # module, exactly as it defers `bind`'s kinds to `bind.py`). The two
    # deferrals met in the middle and the key passed. That hole is harmless while
    # the role is legal and is the whole question once it is not: the instance
    # this sprint edits carries the block, and an author who deletes `use:` and
    # leaves the block behind must not be told their instance is clean.
    out_retracted: list[Problem] = []
    if isinstance(entry, dict) and declared:
        for name in sorted(contract_.retracted):
            record = contract_.retracted[name]
            if record.field:
                block = entry.get(record.role)
                if isinstance(block, dict) and record.field in block:
                    out_retracted.append(Problem(ERROR, record.loud_failure))
            elif record.role in entry:
                out_retracted.append(Problem(ERROR, record.loud_failure))
    if out_retracted:
        return out_retracted

    uses = declared_uses(entry)
    if uses is None:
        return []
    if not declared:
        return [Problem(
            ERROR,
            f"a LIST `use:` is NEW IN v{SINCE}; this instance declares an earlier "
            "version, which does not define the shape. An undeclared shape must "
            "not travel into a compiled artifact whose version cannot explain "
            "it.")]
    if not is_type_anchor(where):
        return [Problem(
            ERROR,
            "a LIST `use:` is legal on a DOMAIN-TYPE anchor entry only "
            "(`ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.anchors`). A parent-tier entry "
            "flows down to every child of the parent, so a role naming a "
            "predicate there claims sentences on behalf of types the author never "
            "named; a relationship anchor asserts no type, so it has no `assert` "
            "role for a second role to pair with.")]
    return check_entry(entry, contract_)


def entries_with_roles(doc: dict) -> list[tuple[str, dict]]:
    """`(dotted path, entry)` for every TYPE anchor entry with a LIST `use:`.

    Domain-type anchors only, for the reason `check_entry_at` refuses the other
    two positions. An entry somewhere else is reported there rather than being
    quietly collected here as if it meant something.
    """
    out: list[tuple[str, dict]] = []
    for parent, body in ((doc.get("ontology") or {}) or {}).items():
        if not isinstance(body, dict):
            continue
        for type_name, spec in body.items():
            if not (str(type_name).isupper() and isinstance(spec, dict)):
                continue
            anchors = spec.get("anchors")
            if not isinstance(anchors, list):
                continue
            for i, entry in enumerate(anchors):
                if declared_uses(entry) is not None:
                    out.append(
                        (f"ontology.{parent}.{type_name}.anchors.{i}", entry))
    return out


def triggers(doc: dict) -> list[tuple[str, str, object]]:
    """`(path, predicate, weight)` for every declared trigger role in a document.

    THE FAN-IN OF THE CUE SUM. A trigger contributes its weight to a predicate's
    per-sentence score exactly as a `cues.tokens[]` entry does, so anything that
    reasons about a predicate's cue vocabulary has to see both — and seeing both
    means asking one function rather than each caller re-walking the ontology.
    """
    out: list[tuple[str, str, object]] = []
    for where, entry in entries_with_roles(doc):
        block = entry.get(TRIGGER_ROLE)
        if not isinstance(block, dict):
            continue
        predicate = block.get(TRIGGER_PREDICATE)
        if not isinstance(predicate, str):
            continue
        out.append((where, predicate, block.get(TRIGGER_WEIGHT)))
    return out


def unresolved_predicates(doc: dict) -> list[Problem]:
    """A trigger naming a predicate this instance does not declare.

    A DOCUMENT-LEVEL check, because it is a fact about two blocks: the entry is
    in `ontology:` and the predicate it names would be in `relationships:`, and
    `check_entry` is handed one entry with the rest of the document nowhere in
    sight. A trigger pointing at nothing contributes to nothing and reads exactly
    like a trigger that works.
    """
    declared = set((doc.get("relationships") or {}) or {})
    out: list[Problem] = []
    for where, predicate, _ in triggers(doc):
        if predicate in declared:
            continue
        out.append(Problem(
            ERROR,
            f"{where}.{TRIGGER_ROLE}.{TRIGGER_PREDICATE} names {predicate!r}, "
            f"which this instance "
            f"does not declare as a relationship "
            f"({', '.join(sorted(declared)) or 'it declares none'})"))
    return out


def _kind_of(value: object) -> str:
    return {
        str: "a string", bool: "a boolean", int: "an integer", float: "a float",
        list: "a list", dict: "a map", type(None): "null",
    }.get(type(value), type(value).__name__)
