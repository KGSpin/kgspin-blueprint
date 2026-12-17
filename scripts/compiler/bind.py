"""The `bind` adornment: the CLOSED kind vocabulary, read from the dictionary.

WHAT PROBLEM THIS SOLVES. Legacy produced 40 CORRECT `offers` edges on the PFE
corpus from `offers` triggers ("products include:") BOUND by dependency patterns
carried as bundle content in v0.2.5. The v6.3 line killed the slot that held the
constraint — `subject_patterns` / `object_patterns` — on the v6.2 -> v6.3
migration, and retired `enumeration_fan_out` "pending demonstrated need". The
tuning then rediscovered the trigger word by search (`includes`,
76% spray) and had nowhere to put the constraint, so the word was unusable.
Schema v6.3.6 restores the slot as `relationships.<REL_NAME>.anchors[].bind`.

WHY THE CONSTRAINT COMES BACK IN A CLOSED FORM. The old slot took RAW DEPENDENCY
PATTERNS, and that is why it was killed: a bundle carrying arbitrary dep-walk
patterns can ask the engine for a walk the engine does not implement, with no
gate anywhere able to tell. The constraint was never the problem; the open
vocabulary was. So an author names KINDS, the kinds are enumerated in the
dictionary's own `bind_contract:` header, and an unknown one is refused BY NAME.

NOTHING IN THIS FILE NAMES A KIND. If a kind name appears here, the SSOT has
moved into the code and the dictionary has become documentation. Two consumers owe an author the same answer
about the same kind (the linter and the compiler), and a vocabulary one honours and the other does not makes "is
this a legal kind" depend on which command you happened to run.

WHAT IS A REFUSAL AND WHAT IS A WARNING, and the line between them is deliberate:

  REFUSAL   an unknown kind on either seat; a seat that is not a list; a `bind`
            that is not a map; an unknown key inside `bind`. Each of these is an
            author writing something no engine will ever act on, and the failure
            mode without a refusal is the silent one — a constraint that matches
            nothing reads downstream exactly like a constraint nobody wrote.

  WARNING   `role_types: true` with no object binding. The two edits are
            legitimately orderable — a tuning round may declare the role intent
            before it has measured which object kinds carry it — and refusing
            would make that order mandatory without anyone having ruled that it
            should be. The warning says what the setting currently does, which is
            nothing.

ABSENT OR EMPTY IS UNCONSTRAINED: an anchor entry without `bind` constrains no seat.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import dictionary, schema_floor

#: The entry key this module governs, and the CODE of its where-refusal (a `bind` on a type anchor), as the
#: entry-grammar export cites them (the refusal's message is unchanged).
KEY = "bind"
WHERE_CODE = "validator.bind.where"

#: The two seats. Ordered, because every message that lists them lists them in
#: this order and a reader comparing two messages should not have to sort.
SEATS = ("subject", "object")

#: The one non-seat key `bind` admits. Named here rather than read from the
#: dictionary because it is a KEY of the slot, and keys are what the dictionary
#: skeleton already declares — `contract()` cross-checks the two, so a divergence
#: is a finding rather than a silent second opinion.
ROLE_TYPES = "role_types"


class BindDefect(ValueError):
    """A `bind_contract:` that cannot be enforced. Named, with what is wrong."""


@dataclass(frozen=True)
class Kind:
    """One legal kind on one seat, with the sentence the dictionary gives it."""
    seat: str
    kind: str
    description: str = ""


@dataclass
class Contract:
    """The closed vocabularies one dictionary version declares."""
    version: str = ""
    surface: str = ""
    ruling: str = ""
    kinds: dict[str, tuple[Kind, ...]] = field(default_factory=dict)

    def declares(self) -> bool:
        """Does this version admit `bind` at all?

        Keyed on the HEADER rather than on a version floor: a dictionary declares
        the contract or it does not. A floor here would be a second opinion about
        which versions admit the slot, living in the reader rather than in the
        schema.
        """
        return bool(self.kinds)

    def legal(self, seat: str) -> tuple[str, ...]:
        return tuple(k.kind for k in self.kinds.get(seat, ()))

    def refusal(self, seat: str, kind: object) -> str:
        """The message an author who wrote an unknown kind is owed.

        The shape is fixed and is asserted by test: `bind.<seat> kind '<what they
        wrote>' is not one of [<the legal set, in declared order>]`. It names the
        seat because the two vocabularies are different — `nsubj` is an OBJECT
        kind and not a subject kind (the object-first case) — and an
        author told only "not a legal kind" would reasonably move it to the other
        seat.
        """
        return (f"bind.{seat} kind {kind!r} is not one of "
                f"[{', '.join(self.legal(seat))}]")


def contract(root: dictionary.Node) -> Contract:
    """The `bind_contract:` this dictionary declares.

    REFUSES a malformed header rather than returning an empty contract: an empty
    contract is a vocabulary nobody enforces, and it presents as a clean run.
    """
    raw = root.bind_contract or {}
    if not raw:
        return Contract()
    if not isinstance(raw, dict):
        raise BindDefect(f"bind_contract: is {type(raw).__name__}, not a mapping")
    kinds: dict[str, tuple[Kind, ...]] = {}
    for seat in SEATS:
        entries = raw.get(seat)
        if not isinstance(entries, list) or not entries:
            raise BindDefect(
                f"bind_contract.{seat}: declares no kinds. A seat with an empty "
                "vocabulary would refuse every kind an author could write, which "
                "is not a closed vocabulary — it is a slot nobody can use.")
        seen: set[str] = set()
        row: list[Kind] = []
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise BindDefect(
                    f"bind_contract.{seat}[{i}] is {type(entry).__name__}, not a "
                    "record")
            name = str(entry.get("kind") or "").strip()
            description = " ".join(str(entry.get("description") or "").split())
            if not name:
                raise BindDefect(f"bind_contract.{seat}[{i}] declares no `kind:`")
            if not description:
                raise BindDefect(
                    f"bind_contract.{seat}[{i}] ({name}) declares no "
                    "`description:`. A kind an author cannot tell apart from its "
                    "neighbour is a kind they will pick by guessing.")
            if name in seen:
                raise BindDefect(
                    f"bind_contract.{seat} declares {name!r} twice. A duplicate "
                    "reads as two kinds and enforces as one.")
            seen.add(name)
            row.append(Kind(seat=seat, kind=name, description=description))
        kinds[seat] = tuple(row)
    return Contract(version=str(raw.get("version") or ""),
                    surface=str(raw.get("surface") or ""),
                    ruling=" ".join(str(raw.get("ruling") or "").split()),
                    kinds=kinds)


def contract_for(version: str, archive_dir: Path | str = schema_floor.ARCHIVE) -> Contract:
    """The contract the ARCHIVED dictionary for `version` declares.

    Reads the archive, because that is what the instance's own `bundle_schema_version` NAMES
    ("names the archived schema this file conforms to"). A version with no
    archive resolves to a contract that declares nothing — such an instance is
    already reported as a wall of unknown keys by the conformance gate, and a
    second, quieter failure here would only make the first harder to read.
    """
    if not str(version or "").strip():
        return Contract()
    path = schema_floor.archive_for(version, archive_dir)
    if not path.is_file():
        return Contract()
    return contract(dictionary.load(path))


def defaults(root: dictionary.Node) -> dict:
    """The `evidence_family_defaults:` this dictionary declares, family -> cell.

    The header carries its own `version:` and `surface:` alongside the families;
    both are dropped here, so what comes back is exactly the families. A family
    whose record has no numeric `value` is REFUSED rather than skipped — the
    whole point of the header is that the compiler can fill a cell from it.
    """
    raw = root.evidence_family_defaults or {}
    out: dict[str, dict] = {}
    for name, record in (raw or {}).items():
        # HEADER METADATA, not a family. `ruling:` joined in v6.3.8 (the
        # decision that made the table the roster's weights rather than one
        # family's default), and a `_`-prefixed key is prose about the header —
        # the same convention `dictionary.load` applies to a `_`-prefixed
        # top-level key. Skipped by NAME rather than by "it is not a mapping",
        # because refusing a non-mapping is the check that catches a malformed
        # family record and softening it would lose that.
        if name in HEADER_META or str(name).startswith("_"):
            continue
        if not isinstance(record, dict):
            raise BindDefect(
                f"evidence_family_defaults.{name} is {type(record).__name__}, "
                "not a record")
        value = record.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise BindDefect(
                f"evidence_family_defaults.{name} declares value "
                f"{value!r}, which is not a number. A default the compiler "
                "cannot write is a default nothing applies.")
        out[name] = dict(record)
    return out


#: Keys of `evidence_family_defaults:` that describe the HEADER rather than
#: naming a family.
HEADER_META = frozenset({"version", "surface", "ruling"})


def defaults_for(version: str,
                 archive_dir: Path | str = schema_floor.ARCHIVE) -> dict:
    """`evidence_family_defaults:` from the archived dictionary for `version`."""
    if not str(version or "").strip():
        return {}
    path = schema_floor.archive_for(version, archive_dir)
    if not path.is_file():
        return {}
    return defaults(dictionary.load(path))


# -- checking one entry ------------------------------------------------------

@dataclass
class Problem:
    """One thing wrong with one `bind` block."""
    level: str      # "error" | "warn"
    message: str

    def __str__(self) -> str:
        return self.message


ERROR, WARN = "error", "warn"


def check_block(block: object, contract_: Contract) -> list[Problem]:
    """Every problem with ONE `bind:` block, in the order an author reads them.

    Structure first, then kinds, then the role-typing warning. A block that is
    not a map has nothing to say about kinds, and reporting both would make the
    author fix the second one.
    """
    out: list[Problem] = []
    if block is None:
        return out
    if not isinstance(block, dict):
        return [Problem(ERROR, f"`bind` is {_kind_of(block)}, not a map of "
                               f"{', '.join(SEATS)} and {ROLE_TYPES}")]

    admitted = set(SEATS) | {ROLE_TYPES}
    for key in block:
        if key not in admitted:
            out.append(Problem(
                ERROR, f"`bind` admits {', '.join(sorted(admitted))}; "
                       f"{key!r} is not one of them"))

    for seat in SEATS:
        if seat not in block:
            continue
        declared = block[seat]
        if declared is None:
            continue
        if not isinstance(declared, list):
            out.append(Problem(
                ERROR, f"bind.{seat} is {_kind_of(declared)}; it is an ANY-OF "
                       "LIST of kinds (absent or empty = unconstrained)"))
            continue
        for kind in declared:
            if kind not in contract_.legal(seat):
                out.append(Problem(ERROR, contract_.refusal(seat, kind)))

    role_types = block.get(ROLE_TYPES)
    if role_types is not None and not isinstance(role_types, bool):
        out.append(Problem(
            ERROR, f"bind.{ROLE_TYPES} is {_kind_of(role_types)}; it is a "
                   "boolean (default false)"))
    elif role_types is True and not block.get("object"):
        out.append(Problem(
            WARN,
            f"bind.{ROLE_TYPES} is true but this entry declares no `bind.object`, "
            "so nothing is bound to vote on the type — the setting currently does "
            "nothing. Declare the object kinds this trigger binds through, or drop "
            f"`{ROLE_TYPES}` until you have measured them."))
    return out


def check_entry(entry: object, contract_: Contract) -> list[Problem]:
    """Every problem with the `bind` on ONE anchor entry. No `bind` = no problem."""
    if not isinstance(entry, dict) or "bind" not in entry:
        return []
    return check_block(entry.get("bind"), contract_)


#: How the conformance gate spells a path. `relationships/<rel>/anchors[3]`.
_REL_ANCHORS = "/anchors"


def is_relationship_anchor(where: str) -> bool:
    """Is this slash-joined path a RELATIONSHIP anchors entry?

    The `anchors` sugar is shared by the type tier and the relationship tier, and
    `scripts/compiler/adornments.py` is keyed on the sugar, so it cannot tell them
    apart. It does not need to: the caller knows the position, and the position
    is what makes `bind` meaningful.
    """
    where = str(where or "")
    return where.startswith("relationships/") or "/relationships/" in where


def check_entry_at(where: str, entry: object, contract_: Contract) -> list[Problem]:
    """`check_entry`, plus the rule that depends on WHERE the entry sits.

    A `bind` on a TYPE anchor is refused. A type anchor asserts that a mention IS
    a type; it forms no edge, so it has no seats to constrain, and a constraint
    with nothing to constrain is the silent-no-op failure this slot exists to end.
    """
    if not isinstance(entry, dict) or "bind" not in entry:
        return []
    if not is_relationship_anchor(where):
        return [Problem(
            ERROR,
            "`bind` is legal on a RELATIONSHIP anchor entry only. A type anchor "
            "asserts that a mention IS a type — it forms no edge, so it has no "
            "subject or object seat to constrain, and the block would do nothing.")]
    return check_entry(entry, contract_)


def entries_with_bind(doc: dict) -> list[tuple[str, dict]]:
    """`(dotted path, entry)` for every relationship anchor entry carrying `bind`.

    Relationship anchors ONLY. A `bind` on a TYPE anchor is not a constraint the
    engine can act on — a type anchor has no seats — and is reported as an
    unknown adornment by the ordinary adornment check rather than being quietly
    validated here as if it meant something.
    """
    out: list[tuple[str, dict]] = []
    for rel, spec in ((doc.get("relationships") or {}) or {}).items():
        if not isinstance(spec, dict):
            continue
        anchors = spec.get("anchors")
        if not isinstance(anchors, list):
            continue
        for i, entry in enumerate(anchors):
            if isinstance(entry, dict) and "bind" in entry:
                out.append((f"relationships.{rel}.anchors.{i}", entry))
    return out


def duplicate_token_conflicts(doc: dict) -> list[Problem]:
    """A token declared by two anchor entries of one rel with DIFFERENT binds.

    FOUND AT THE OTHER END OF THE WIRE, which is why it is here and not only
    there. kgspin-core's `NativeBundle.relationship_bind` (570de35) REFUSES such
    an artifact at load: "two entries claiming one token cannot both be honoured,
    and choosing one silently would make which constraint applied depend on
    authoring order". Core is right, and a blueprint that can emit an artifact
    core will refuse is a blueprint that has moved the failure to the slowest
    place to see it — the same argument `_refuse_bad_bind` makes for refusing at
    compile as well as at the gate, applied across the repo boundary.

    AN UNBOUND ENTRY COUNTS. It contributes "no constraint" for its tokens, and
    "no constraint" versus a constraint is exactly the disagreement core refuses
    — it is also the SILENT one, because an unconstrained match admits everything
    the constrained one was written to exclude. That is how a first draft of
    an edit was caught: `is indicated for` sat in the landed
    UNBOUND control entry and the draft put it in a bound group too.

    The comparison is on the block AS DECLARED. Two entries declaring one token
    with the SAME bind are not a conflict (core compares specs for equality), and
    neither is a token repeated inside one entry.
    """
    out: list[Problem] = []
    for rel, spec in ((doc.get("relationships") or {}) or {}).items():
        if not isinstance(spec, dict):
            continue
        anchors = spec.get("anchors")
        if not isinstance(anchors, list):
            continue
        seen: dict[str, tuple[int, object]] = {}
        for i, entry in enumerate(anchors):
            if not isinstance(entry, dict):
                continue
            block = entry.get("bind")
            for token in _entry_tokens(entry):
                key = str(token).strip().lower()
                if not key:
                    continue
                if key not in seen:
                    seen[key] = (i, block)
                    continue
                first, prior = seen[key]
                if prior == block:
                    continue
                out.append(Problem(
                    ERROR,
                    f"relationships.{rel}.anchors[{i}] declares token {token!r}, "
                    f"which anchors[{first}] declares with a DIFFERENT `bind` "
                    f"({'a bind block' if prior else 'no bind at all'} there, "
                    f"{'a bind block' if block else 'no bind at all'} here). Two "
                    "entries claiming one token cannot both be honoured, and the "
                    "unconstrained one admits everything the constrained one was "
                    "written to exclude. kgspin-core refuses this artifact at "
                    "load (NativeBundle.relationship_bind); it is refused here so "
                    "the bytes are never produced."))
        del seen
    return out


def _entry_tokens(entry: dict) -> list[str]:
    """The literal tokens one anchor entry declares, in document order.

    A `{ref: ...}` entry contributes none: its membership is the pack's, and a
    pack list colliding with a literal is the single-authority lint's business
    (`conformance._tokens`), not this one's.
    """
    raw = entry.get("tokens")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [t for t in raw if isinstance(t, str)]
    return []


def role_typed_predicates(doc: dict) -> dict[str, tuple[str, ...]]:
    """`rel -> its object_types`, for every rel with a role-typing binding.

    THE FILL SET, and the reason it is this and not "every type": a `role` weight
    on a type nothing votes for in that family is a calibration row nobody
    authored. It is the v6.3.2 placement rule ("an absent lever must stay ABSENT
    and not become `disabled`/`0.0`") applied to an evidence cell.

    A binding counts only when it can actually vote — `role_types: true` AND a
    non-empty `bind.object`. That is the same condition `check_block` warns
    about, expressed as a fact instead of as a complaint, so the warning and the
    fill cannot disagree about what a live role binding is.
    """
    out: dict[str, tuple[str, ...]] = {}
    for rel, spec in ((doc.get("relationships") or {}) or {}).items():
        if not isinstance(spec, dict):
            continue
        anchors = spec.get("anchors")
        if not isinstance(anchors, list):
            continue
        live = any(
            isinstance(e, dict) and isinstance(e.get("bind"), dict)
            and e["bind"].get(ROLE_TYPES) is True
            and isinstance(e["bind"].get("object"), list) and e["bind"]["object"]
            for e in anchors
        )
        if not live:
            continue
        types = spec.get("object_types")
        out[rel] = tuple(t for t in (types or ()) if isinstance(t, str))
    return out


def _kind_of(value: object) -> str:
    return {
        str: "a string", bool: "a boolean", int: "an integer", float: "a float",
        list: "a list", dict: "a map", type(None): "null",
    }.get(type(value), type(value).__name__)
