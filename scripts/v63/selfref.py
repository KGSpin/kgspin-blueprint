"""The SELF-REFERENCE SHAPE RULE: what a `protagonist.self_reference` token may be.

RULING: CEO 2026-09-11, amending 2026-09-10. A `self_reference` token is an
ANCHOR HEAD NOUN — lowercase, closed-class — optionally preceded by function
words or a possessive, or a bare pronoun or possessive. The determiner clause the
first rule carried is WITHDRAWN: `the company` is now refused as REDUNDANT with
`company`, because the qualifier at match time already admits the determiner
forms. What survives is the CEO's actual concern, which the determiner clause was
only ever a proxy for: no proper noun, roster name, officer name or registrant
name ever enters this list.

WHAT THE PROXY COST, and why the amendment is a bug fix rather than a preference.
kgspin-core's four-row AAPL table (BUG-395) measures financial-v6.3.6 — which
carried the bare `company` — at 6 officer seats and 10/35 gold, and
financial-v6.3.7, with the bare tokens dropped to satisfy the determiner clause,
at ZERO officers and 6/35. The detectors bear the bare surface `Company` (436
mentions) as well as `the Company` (411); with only the determiner form declared
the bare surface matched nothing, took the COMPANY whole-surface veto, and was
excluded from every seat.

WHAT PROBLEM THE RULE STILL SOLVES, and why it is a refusal rather than a lint.
The sugar carries `use: resolve`, and the schema's own `surface_why` for the slot
records that "resolve OUTRANKS suppress". A token here is therefore not merely
spared by candidate cleaning — every mention matching it is RESOLVED TO THE
FILER. Put a proper noun on the list and you have not labelled one company as the
protagonist; you have relabelled every mention of that company, in every document
the bundle ever processes, with no evidence path able to outvote it. Legacy
carried `products` and `devices` on this list.

NOTHING IN THIS FILE NAMES A TOKEN. The closed classes and the three refusal
vocabularies live in `references/contracts/self-reference-shape.yaml`, and this
module is their one reader — the rule `scripts/v63/bind.py` states for
`bind_contract:` and `scripts/v63/deprecations.py` for `legacy_key_index:`, here
for the same reason: three consumers owe an author the same answer about the same
token (the validator at land, the compiler at compile, core at load), and a list
one honours and another does not makes "is this legal" depend on which command
you ran. If a token name appears below, the SSOT has moved into the code.

THE PACK WINS WHEN IT CAN, and for three of the classes it already does.
`office_titles`, `corporate_suffixes` and `function_words` are LANDED pack blocks
and the contract declares them by `pack_path:` with no copy at all — so this rule
cannot drift from the lists the ontology tier and the compiler are already using.
`determiners` is STAGED and blocked (PACK-PROPOSAL-determiners.md) and
`anaphora_tokens` is declared by the pack schema and unpopulated, so those two
keep contract values until ratification moves the authority with no code change.

    A CLASS WHOSE VOCABULARY DID NOT RESOLVE IS NOT CLEAN. Every refusal class
    declares whether it was CHECKABLE on this run, and one that was not is
    reported BY NAME, once per document. A refusal class nobody could check,
    reported silently as passed, is the failure mode the whole contract is
    written against.

SEVEN REFUSAL CLASSES, and the line between them is what this module is careful
about — six that can fire here and one that never can, named anyway:

  CAPITALISED (always)      A declared token that is not lowercase. New under the
                            9/11 amendment and deliberately absent from the 9/10
                            rule, which could not afford it: the schema v6.3.6
                            dictionary's own example is `the Company`. The
                            matcher is case-insensitive, so a capital in a
                            DECLARED token now carries no information and its
                            only remaining use is smuggling a proper noun past a
                            shape test.

  REDUNDANT (always)        A token whose non-head words are all articles,
                            demonstratives or pack function words. `the company`
                            is what `company` already matches.

  NON-FUNCTION RESIDUE      A multi-word token whose non-head words are neither
  (always)                  function words nor possessives. `apple company`,
                            `we company`.

  OFFICE TITLE (with the    A token that IS an office title. `director` on a
  pack)                     resolve list relabels every board member in every
                            filing as the registrant.

  TYPE-FORM MARKER (with    A corporate legal-form marker — the pack's
  the pack)                 `corporate_suffixes` six. See `_anchor_collisions`
                            for why this is NOT keyed on the instance's own
                            anchors, and for the WARNING that reports the cost.

  ROSTER (with a roster)    A token that IS a name on the master roster, with a
                            leading determiner stripped. Shape cannot separate
                            `the company` from `The Coca-Cola Company`; only a
                            roster can.

  REGISTRANT NAME (never    Declared, never checkable here, reported by name on
  here)                     every document. A bundle is authored once and run
                            against every filer; the registrant arrives at run
                            time. Core's to enforce at load.

THE MATCH SEMANTICS ARE IMPLEMENTED HERE TOO (`qualifies`), which is unusual for
a repo that matches nothing at run time. The reason is in the contract's own
header: the 9/11 amendment moves work out of the declared token and into core's
matcher, and a rule split across two repos with only one half written down drifts
the first time either half is touched. `qualifies` makes the written paragraph
executable, and `tests/test_self_reference_shape.py` runs the contract's six
examples through it, so the prose is checkable rather than merely careful.

WHAT PREDATES THE RULING. Seven financial records and one tech record were landed
before the amendment. The contract's `predates_the_ruling:` block is a RATCHET
keyed on identity AND on the exact token set — so an instance that predates the
rule keeps exactly the tokens it had and gains none — and every entry must carry
a `ruling:`, because "an unattributed entry is a suppression, not a ratchet"
(`scripts/flowast/gate.py:load_baseline`, adopted).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import adornments, uri as uri_mod

REPO = Path(__file__).resolve().parents[2]

#: The hand-authored contract. Outside `.claude/generated-paths` deliberately —
#: the same arrangement `schema-src/bundle-schema-manifest.yaml` has, and for the
#: same reason: a no-hand-edits rule with nowhere to write is a rule people route
#: around.
CONTRACT = REPO / "references" / "contracts" / "self-reference-shape.yaml"

#: The sugar this rule governs. One name, because one slot carries `use: resolve`.
SUGAR = "self_reference"

ERROR, WARN = "error", "warn"

#: The refusal classes, named. A CLOSED set, and the names are the ones the
#: contract's `refusals:` block declares — a class in the contract this module
#: does not know about is a refusal nobody runs, and `contract()` says so.
CLASSES = ("capitalised", "redundant_determiner", "non_function_residue",
           "office_title", "type_form_marker", "master_roster",
           "registrant_name")

#: Classes whose vocabulary comes from the pack alone (no values in the contract).
PACK_ONLY = ("office_title", "type_form_marker")

#: Whitespace-collapsing, the only normalisation applied before a token is
#: judged. Case folding is separate and is applied to the COMPARISON, never to
#: the token a message quotes: an author who wrote `The Company` must read `The
#: Company` back, or the message is about a string they did not type.
_WS = re.compile(r"\s+")

#: A word boundary for the anchor match. Not `\b`: the surfaces this runs against
#: carry possessive clitics and punctuation, and `\b` would split `Company's`
#: into an anchor and a residue the caller then has to re-join.
_WORD = re.compile(r"[^\W\d_]+(?:[.'’-][^\W\d_]+)*", re.UNICODE)


class SelfRefDefect(ValueError):
    """A shape contract that cannot be enforced. Named, with what is wrong."""


@dataclass(frozen=True)
class WordClass:
    """One closed class, and the things the rule needs to know about it."""
    name: str
    values: tuple[str, ...]
    may_lead: bool
    may_stand_alone: bool
    makes_redundant: bool = False
    admits_residue: bool = False
    pack_path: str = ""
    source: str = ""          # "contract" | "pack:<path>"


@dataclass(frozen=True)
class Refusal:
    """One refusal class: whether it could be checked, and against what."""
    name: str
    level: str = ERROR
    checkable: str = ""
    pack_path: str = ""
    values: frozenset = frozenset()
    resolved: bool = False
    warn_on_instance_anchors: tuple[str, ...] = ()
    pack_list_path: str = ""


@dataclass(frozen=True)
class Grandfather:
    """One record that predates the ruling, and exactly what it may keep."""
    name: str
    domain_version: str
    tokens: frozenset
    ruling: str
    retire_when: str = ""

    @property
    def key(self) -> tuple[str, str]:
        return (self.name, self.domain_version)


@dataclass
class Contract:
    """The shape contract one file declares."""
    version: int = 0
    ruling: str = ""
    classes: dict[str, WordClass] = field(default_factory=dict)
    refusals: dict[str, Refusal] = field(default_factory=dict)
    clitics: tuple[str, ...] = ()
    examples: tuple[dict, ...] = ()
    #: `match_semantics.residue_classes[*].pack_path` — where the residue
    #: vocabulary lives. Declared in the contract and read from the pack, never
    #: copied: the same block the compiler inlines into every artifact.
    residue_pack_paths: tuple[str, ...] = ()
    function_words: frozenset = frozenset()
    function_words_resolved: bool = False
    #: The landed pack, kept so `_instance_anchor_tokens` can resolve a `{ref:}`
    #: anchor. NOT for judging a token — every vocabulary a token is judged
    #: against is already bound onto `classes` / `refusals` by `resolve_classes`,
    #: and a second path from the pack into the rule would be a second opinion.
    pack_index: object = None
    roster_path: str = ""
    roster: frozenset = frozenset()
    roster_checked: bool = False
    grandfathered: dict[tuple[str, str], Grandfather] = field(default_factory=dict)

    def declares(self) -> bool:
        """Does this contract admit the rule at all?

        Keyed on there being classes, exactly as `bind.Contract.declares` is
        keyed on the header: a contract declares the rule or it does not, and a
        version floor here would be a second opinion living in the reader.
        """
        return bool(self.classes)

    @property
    def leading(self) -> frozenset:
        return frozenset(v for c in self.classes.values() if c.may_lead
                         for v in c.values)

    @property
    def standing(self) -> frozenset:
        return frozenset(v for c in self.classes.values() if c.may_stand_alone
                         for v in c.values)

    @property
    def redundant_leaders(self) -> frozenset:
        """Words whose presence in front of a head noun adds nothing.

        The classes the contract declares `makes_redundant`, UNION the residue
        vocabulary — a word the qualifier will tolerate in front of the bare head
        anyway adds nothing to a DECLARED token, which is where `a` and `an`
        came from while the residue was `function_words`.

        MINUS, EXPLICITLY, every class the contract declares
        `makes_redundant: false`. That subtraction was not needed until
        2026-09-12 and is load-bearing from that day: the residue class became
        `definite_determiners`, which CONTAINS the seven possessive determiners,
        and the union alone then refused the CEO's own `our business` as
        redundant with a bare `business` — advising an author to declare
        `business`, which the contract says in as many words would "resolve every
        mention of anybody's business to the filer".

        THE CLASS DECLARATION IS THE AUTHORITY and the union is a convenience.
        `possessive_determiners.makes_redundant: false` has been in the contract
        since v1 with its reason attached ("a possessive determiner is DEICTIC —
        it is the half of `our business` that does the self-referring"); this
        restores it to meaning something when the residue widens underneath it.
        Nothing here names a word.
        """
        out = {v for c in self.classes.values() if c.makes_redundant
               for v in c.values}
        never = {v for c in self.classes.values() if not c.makes_redundant
                 for v in c.values}
        return frozenset((out | set(self.function_words)) - never)

    @property
    def token_residue_words(self) -> frozenset:
        """What may appear among a DECLARED TOKEN's non-head words.

        The pack's `function_words` UNION every class that declares
        `admits_residue:` — today the possessive determiners. An author writing
        `our business` chose a closed-class deictic deliberately, and the shape
        rule admits it.

        NOT THE SAME SET AS `match_residue_words`, and the contract's
        `why_admits_residue:` is written about exactly that. Conflating the two
        is what would make this repo declare a wider rule than the engine
        implements — the drift the whole `match_semantics:` block exists to stop.
        """
        return frozenset(
            set(self.function_words)
            | {v for c in self.classes.values() if c.admits_residue
               for v in c.values})

    @property
    def match_residue_words(self) -> frozenset:
        """What may appear outside the anchor in a QUALIFYING SURFACE.

        EXACTLY what the artifact inlines, because that is exactly what core's
        matcher has: `SelfReferenceAnchorMatcher` is built from the artifact's
        `function_words` block and core holds no word list of its own. A
        possessive in a surface is therefore NOT admitted today, `our Company's`
        does not qualify, and both facts are recorded in the contract's example
        table with the measurement behind them.

        The STAGED `determiners` block is declared as a residue class and does
        not resolve. Ratify it and this set widens on both sides at once.
        """
        return self.function_words

    def refusal_shape(self, token: str, reason: str) -> str:
        """The message an author who wrote an illegal token is owed.

        The shape is fixed and asserted by test: the token is quoted AS WRITTEN,
        the class that refused it is named, the consequence is stated, and the
        contract is cited. It does not list a closed class — thirty-eight tokens
        in a refusal message is a wall an author scrolls past.
        """
        return (
            f"self_reference token {token!r} is REFUSED: {reason} "
            f"`use: resolve` outranks suppress, so a token here resolves EVERY "
            f"matching mention to the filer. A token is a LOWERCASE head noun, "
            f"optionally preceded by definite determiners, or a bare "
            f"pronoun or possessive. Contract: {CONTRACT.relative_to(REPO)}"
        )

    def refusal_roster(self, token: str, matched: str) -> str:
        """The message for a token that is a name on the master roster."""
        return (
            f"self_reference token {token!r} is REFUSED: with its leading "
            f"determiner stripped it is {matched!r}, a name on the master "
            f"roster. The shape is legal and the referent is not — a roster name "
            f"here resolves every mention of THAT entity to the filer."
        )


@dataclass
class Problem:
    """One thing wrong with one token, or one class the rule could not check."""
    level: str
    message: str
    token: str = ""
    klass: str = ""

    def __str__(self) -> str:
        return self.message


# -- reading the contract ----------------------------------------------------

def _class_from(name: str, raw: object) -> WordClass:
    if not isinstance(raw, dict):
        raise SelfRefDefect(
            f"closed_classes.{name} is {type(raw).__name__}, not a record")
    values = raw.get("values")
    if not isinstance(values, list) or not values:
        raise SelfRefDefect(
            f"closed_classes.{name} declares no `values:`. A class with an empty "
            "vocabulary refuses every token an author could write, which is not "
            "a closed class — it is a rule nobody can satisfy.")
    seen: list[str] = []
    for i, value in enumerate(values):
        if not isinstance(value, str) or not value.strip():
            raise SelfRefDefect(
                f"closed_classes.{name}.values[{i}] is {value!r}, not a word")
        word = value.strip().lower()
        if word in seen:
            raise SelfRefDefect(
                f"closed_classes.{name} declares {word!r} twice. A duplicate "
                "reads as two members and enforces as one.")
        seen.append(word)
    may_lead = bool(raw.get("may_lead"))
    may_alone = bool(raw.get("may_stand_alone"))
    if not may_lead and not may_alone:
        raise SelfRefDefect(
            f"closed_classes.{name} may neither lead nor stand alone, so no "
            "token could ever use it. A class with no position is a class with "
            "no effect.")
    return WordClass(
        name=name, values=tuple(seen), may_lead=may_lead,
        may_stand_alone=may_alone,
        makes_redundant=bool(raw.get("makes_redundant")),
        admits_residue=bool(raw.get("admits_residue")),
        pack_path=str(raw.get("pack_path") or ""),
        source="contract",
    )


def _refusals_from(raw: object) -> dict[str, Refusal]:
    """The declared refusal classes, REFUSING a set this module cannot run.

    Checked in BOTH directions. A class in the contract that this module has no
    code for is a refusal an author reads in a file and nobody ever applies; a
    class this module implements and the contract does not declare is a refusal
    with no authority behind it. Either way the file and the code disagree about
    what the rule is, and the file is what a reviewer reads.
    """
    if not isinstance(raw, dict) or not raw:
        raise SelfRefDefect(
            "the contract declares no `refusals:`. The rule would accept every "
            "shape it does not happen to mis-parse, which is not a rule.")
    unknown = sorted(set(raw) - set(CLASSES))
    if unknown:
        raise SelfRefDefect(
            f"the contract declares refusal class(es) {unknown} that "
            "scripts/v63/selfref.py does not implement. A refusal nobody runs "
            "reads as protection and provides none.")
    missing = sorted(set(CLASSES) - set(raw))
    if missing:
        raise SelfRefDefect(
            f"the contract declares no {missing} refusal class(es), which this "
            "module implements. A refusal with no authority behind it is a "
            "refusal an author cannot appeal.")
    out: dict[str, Refusal] = {}
    for name, body in raw.items():
        if not isinstance(body, dict):
            raise SelfRefDefect(
                f"refusals.{name} is {type(body).__name__}, not a record")
        if not str(body.get("why") or "").strip():
            raise SelfRefDefect(
                f"refusals.{name} gives no `why:`. A refusal class an author "
                "cannot read the reasoning for is a rule they route around.")
        out[name] = Refusal(
            name=name,
            level=str(body.get("level") or ERROR),
            checkable=str(body.get("checkable") or ""),
            pack_path=str(body.get("pack_path") or ""),
            warn_on_instance_anchors=tuple(
                str(t) for t in (body.get("also_warn_on_instance_anchors") or ())),
            pack_list_path=str(body.get("pack_list_path") or ""),
        )
    return out


def _grandfather_from(i: int, raw: object) -> Grandfather:
    if not isinstance(raw, dict):
        raise SelfRefDefect(
            f"predates_the_ruling[{i}] is {type(raw).__name__}, not a record")
    name = str(raw.get("name") or "").strip()
    version = str(raw.get("domain_version") or "").strip()
    ruling = " ".join(str(raw.get("ruling") or "").split())
    if not name or not version:
        raise SelfRefDefect(
            f"predates_the_ruling[{i}] declares no `name:`/`domain_version:`. An "
            "entry that does not say WHICH record it covers covers every record.")
    if not ruling:
        raise SelfRefDefect(
            f"predates_the_ruling[{i}] ({name} {version}) declares no `ruling:`. "
            "An unattributed entry is a suppression, not a ratchet.")
    tokens = raw.get("tokens")
    if not isinstance(tokens, list) or not tokens:
        raise SelfRefDefect(
            f"predates_the_ruling[{i}] ({name} {version}) lists no `tokens:`. An "
            "entry with no token set is a licence to carry any token, which is "
            "the opposite of a ratchet.")
    return Grandfather(
        name=name, domain_version=version,
        tokens=frozenset(str(t).strip().lower() for t in tokens),
        ruling=ruling,
        retire_when=" ".join(str(raw.get("retire_when") or "").split()),
    )


def contract(path: Path | str = CONTRACT) -> Contract:
    """The shape contract declared at `path`.

    REFUSES a malformed contract rather than returning an empty one, for the
    reason `bind.contract` gives: an empty contract is a rule nobody enforces,
    and it presents as a clean run.
    """
    path = Path(path)
    if not path.is_file():
        return Contract()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise SelfRefDefect(f"{path.name} is {type(raw).__name__}, not a mapping")
    classes_raw = raw.get("closed_classes")
    if not isinstance(classes_raw, dict) or not classes_raw:
        raise SelfRefDefect(
            f"{path.name} declares no `closed_classes:`. The rule has nothing to "
            "check against.")
    classes = {name: _class_from(name, body)
               for name, body in classes_raw.items()}
    if not any(c.may_lead for c in classes.values()):
        raise SelfRefDefect(
            f"{path.name} declares no class that may LEAD a phrase, so a token "
            "with a possessive in front of its head is unreachable.")
    if not any(c.may_stand_alone for c in classes.values()):
        raise SelfRefDefect(
            f"{path.name} declares no class that may STAND ALONE, so the bare "
            "possessive / pronoun shape is unreachable.")
    if not any(c.admits_residue for c in classes.values()):
        raise SelfRefDefect(
            f"{path.name} declares no class that ADMITS RESIDUE, so the "
            "qualifier could never accept a possessive outside the anchor and "
            "the contract's own `our Company's` example is unreachable.")

    grandfathered: dict[tuple[str, str], Grandfather] = {}
    for i, entry in enumerate(raw.get("predates_the_ruling") or []):
        record = _grandfather_from(i, entry)
        if record.key in grandfathered:
            raise SelfRefDefect(
                f"predates_the_ruling declares {record.name} "
                f"{record.domain_version} twice. A duplicate reads as two "
                "entries and enforces as one.")
        grandfathered[record.key] = record

    roster_raw = raw.get("master_roster") or {}
    roster_path = str((roster_raw or {}).get("path") or "").strip()
    roster, checked = _load_roster(roster_path)

    semantics = raw.get("match_semantics") or {}
    if not isinstance(semantics, dict) or not semantics.get("qualification"):
        raise SelfRefDefect(
            f"{path.name} declares no `match_semantics.qualification:`. The "
            "9/11 amendment moves the determiner's work into the matcher, so a "
            "contract that does not write the matcher's rule down has given the "
            "work away and kept no record of it.")
    residue_paths = tuple(
        str((entry or {}).get("pack_path") or "").strip()
        for entry in (semantics.get("residue_classes") or ())
        if isinstance(entry, dict) and (entry or {}).get("pack_path"))
    if not residue_paths:
        raise SelfRefDefect(
            f"{path.name} declares no `match_semantics.residue_classes` with a "
            "`pack_path:`. The residue vocabulary would then be the closed "
            "classes alone, and every function word a document puts next to an "
            "anchor would disqualify the surface — a qualifier that admits "
            "nothing is the determiner clause back again.")

    return Contract(
        version=int(raw.get("version") or 0),
        ruling=" ".join(str(raw.get("ruling") or "").split()),
        classes=classes,
        refusals=_refusals_from(raw.get("refusals")),
        clitics=tuple(str(c) for c in (semantics.get("clitics") or ())),
        examples=tuple(e for e in (semantics.get("examples") or ())
                       if isinstance(e, dict)),
        residue_pack_paths=residue_paths,
        roster_path=roster_path,
        roster=roster,
        roster_checked=checked,
        grandfathered=grandfathered,
    )


def _load_roster(path: str) -> tuple[frozenset, bool]:
    """The master roster, and whether it was actually read.

    Two return values rather than one, because "the roster is empty" and "there
    is no roster" are different facts and only one of them is evidence — the
    argument `land_instance.py` makes for reporting a first landing as a first
    landing rather than as a clean diff.

    Accepts a JSON list of names, or a JSON object whose keys are names (the
    shape `master_data.adapters.<TYPE>.path` points at), or a newline-delimited
    text file. Anything else is a defect rather than an empty roster.
    """
    if not path:
        return frozenset(), False
    resolved = (REPO / path) if not Path(path).is_absolute() else Path(path)
    if not resolved.is_file():
        return frozenset(), False
    text = resolved.read_text(encoding="utf-8")
    if resolved.suffix == ".json":
        try:
            doc = json.loads(text)
        except ValueError as exc:
            raise SelfRefDefect(f"master roster {path} is not JSON ({exc})")
        if isinstance(doc, dict):
            names = list(doc)
        elif isinstance(doc, list):
            names = [n.get("name") if isinstance(n, dict) else n for n in doc]
        else:
            raise SelfRefDefect(
                f"master roster {path} is a {type(doc).__name__}; a roster is a "
                "list of names or a map keyed by name")
    else:
        names = text.splitlines()
    return frozenset(
        _normalise(n) for n in names if isinstance(n, str) and n.strip()
    ), True


def resolve_classes(contract_: Contract, pack_index) -> Contract:
    """Bind every vocabulary this rule needs to the landed pack.

    TWO JOBS, and they are different. For the CLOSED CLASSES the pack is an
    OVERRIDE that does not exist yet: a determiner list is a fact about English
    and belongs in the pack (SPEC §D judgement 2), so each class declares the
    `pack_path:` it goes to and this is how the authority moves there without a
    code change — the day `word_classes.determiners` is ratified, every class
    declaring that path is read FROM IT and the contract's copy stops being
    consulted. A class whose path does not resolve keeps the contract's values
    and says so in `source`.

    For the REFUSAL VOCABULARIES the pack is the ONLY source. `office_titles`,
    `corporate_suffixes` and `function_words` are landed blocks the ontology tier
    and the compiler already read; the contract deliberately keeps no copy, so a
    second opinion about which words are office titles cannot exist. A class
    whose path does not resolve is `resolved=False` and is reported NOT CHECKED
    by name — never silently passed.
    """
    if pack_index is None or not contract_.declares():
        return contract_
    out: dict[str, WordClass] = {}
    for name, cls in contract_.classes.items():
        values = None
        if cls.pack_path:
            resolved, problem = uri_mod.resolve(cls.pack_path, pack_index)
            if problem is None and resolved:
                values = tuple(sorted({str(v).strip().lower() for v in resolved}))
        out[name] = (
            WordClass(name=cls.name, values=values, may_lead=cls.may_lead,
                      may_stand_alone=cls.may_stand_alone,
                      makes_redundant=cls.makes_redundant,
                      admits_residue=cls.admits_residue,
                      pack_path=cls.pack_path, source=f"pack:{cls.pack_path}")
            if values else cls
        )

    refusals: dict[str, Refusal] = {}
    for name, refusal in contract_.refusals.items():
        values, ok = refusal.values, refusal.resolved
        if refusal.pack_path:
            resolved, problem = uri_mod.resolve(refusal.pack_path, pack_index)
            if problem is None and resolved:
                values = frozenset(str(v).strip().lower() for v in resolved)
                ok = True
        refusals[name] = Refusal(
            name=refusal.name, level=refusal.level, checkable=refusal.checkable,
            pack_path=refusal.pack_path, values=values, resolved=ok,
            warn_on_instance_anchors=refusal.warn_on_instance_anchors)

    words: set[str] = set()
    resolved_any = False
    for pack_path in contract_.residue_pack_paths:
        values, problem = uri_mod.resolve(pack_path, pack_index)
        if problem is None and values:
            words.update(str(v).strip().lower() for v in values)
            resolved_any = True

    return Contract(
        version=contract_.version, ruling=contract_.ruling, classes=out,
        refusals=refusals, clitics=contract_.clitics,
        examples=contract_.examples,
        residue_pack_paths=contract_.residue_pack_paths,
        function_words=frozenset(words),
        function_words_resolved=resolved_any,
        pack_index=pack_index,
        roster_path=contract_.roster_path, roster=contract_.roster,
        roster_checked=contract_.roster_checked,
        grandfathered=contract_.grandfathered)


def resolve_against_pack(contract_: Contract, pack_path: Path | str) -> Contract:
    """`resolve_classes` for a caller holding a pack PATH rather than an index.

    One helper rather than two call sites building an index, because the compiler
    refuses before it has loaded a pack for resolution and the point of the
    refusal's position is that it fires before any bytes exist.
    """
    from . import refs  # local: refs imports uri, and uri is already imported
    try:
        return resolve_classes(contract_, refs.load_pack(pack_path))
    except (OSError, ValueError):
        # A pack that will not load is the COMPILER's finding, reported by its
        # own machinery with the path in it. Here it means the pack-backed
        # classes go unchecked, and `check_document` says which ones by name.
        return contract_


# -- the match semantics core implements -------------------------------------

#: Blocks the >= 6.3.44 pack line retires (pack schema 7.0). A refusal or residue path naming one there is a refusal.
RETIRED_AT_PACK_LIST = ("corporate_suffixes", "corporate_legal_suffixes")


def _merged_pack_doc(packs) -> dict:
    """One pack-shaped document over every block of the declared packs, for `uri.index_pack`.

    `corporate_legal_forms` is projected to the strings a matcher compares: each ENABLED entry's form and aliases
    (the compiled block carries enabled entries only, and so does this). Block names are unique across a pack list
    (pack_list refusal 1), so merging cannot shadow one block with another.
    """
    from . import pack_list
    return pack_list.merged_pack_doc(packs)


def resolve_against_pack_list(contract_: Contract, pins: list[str], bundle_schema_version: str, *,
                              allow_candidates: bool = False, root=None) -> Contract:
    """`resolve_classes` for a bundle at schema >= 6.3.44, which pins a pack LIST (FLEET-ADR-110).

    The vocabularies resolve against every block of the declared packs (as `resolve_against_pack` resolves against
    the whole pack file). A refusal reads its `pack_list_path` when it declares one. STRICTER than the single-pack
    path, by ruling (CTO-20261113-b4): on this line a refusal vocabulary or the match-time residue that does not
    resolve, or that still names a retired block, is a REFUSAL (`SelfRefDefect`), never a WARN with the class NOT
    CHECKED. Closed classes whose block is still pending ratification (`determiners`, `anaphora_tokens`) keep the
    contract's own values, as on the single-pack path: a pending block is not a renamed one.
    """
    from dataclasses import replace

    from . import pack_list
    if not pack_list.uses_pack_list(bundle_schema_version):
        raise SelfRefDefect(f"resolve_against_pack_list is the >= 6.3.44 path; schema {bundle_schema_version} pins "
                            "one pack (resolve_against_pack)")
    kw = {"allow_candidates": allow_candidates}
    if root is not None:
        kw["root"] = root
    try:
        packs = [pack_list.load_pack(p, **kw) for p in pins]
    except pack_list.PackListError as exc:
        raise SelfRefDefect(f"the pack list did not resolve: {exc}") from exc
    renamed = {}
    for name, ref in contract_.refusals.items():
        path = ref.pack_list_path or ref.pack_path
        if path and path.rsplit("/", 1)[-1] in RETIRED_AT_PACK_LIST:
            raise SelfRefDefect(f"refusal {name!r} reads {path!r}, a block the >= 6.3.44 pack line retires; declare "
                                "its `pack_list_path:` in the contract")
        renamed[name] = replace(ref, pack_path=path) if path != ref.pack_path else ref
    for path in contract_.residue_pack_paths:
        if path.rsplit("/", 1)[-1] in RETIRED_AT_PACK_LIST:
            raise SelfRefDefect(f"residue path {path!r} names a block the >= 6.3.44 pack line retires")
    listed = replace(contract_, refusals=renamed)
    out = resolve_classes(listed, uri_mod.index_pack(_merged_pack_doc(packs)))
    missing = [f"refusal {n!r} ({out.refusals[n].pack_path})" for n in PACK_ONLY
               if n in out.refusals and not out.refusals[n].resolved]
    if contract_.residue_pack_paths and not out.function_words_resolved:
        missing.append(f"residue {list(contract_.residue_pack_paths)}")
    if missing:
        raise SelfRefDefect("on the >= 6.3.44 pack line these vocabularies did not resolve against "
                            f"{list(pins)}: {', '.join(missing)}. A refusal class that cannot run is a refusal here, "
                            "not a NOT CHECKED warning.")
    return out


def _words(surface: str) -> list[str]:
    return _WORD.findall(str(surface or ""))


def _strip_clitics(word: str, clitics) -> str:
    for clitic in clitics:
        if clitic and word.lower().endswith(clitic.lower()) and \
                len(word) > len(clitic):
            return word[: -len(clitic)]
    return word


def qualifies(surface: str, token: str, contract_: Contract) -> bool:
    """Does `surface` qualify as a self-reference under the declared `token`?

    THE MATCHER'S RULE, implemented here so the contract's paragraph is
    executable. Core owns the production implementation; this one exists so that
    `match_semantics.examples` in the contract is a table somebody runs rather
    than a table somebody wrote.

    The token anchors case-insensitively at a word boundary ANYWHERE in the
    surface, and the surface qualifies iff every word outside the anchor is a
    function word, a possessive determiner, or a possessive clitic hanging off
    the anchor itself.
    """
    tokens = [w.lower() for w in _words(token)]
    if not tokens:
        return False
    words = _words(surface)
    lowered = [_strip_clitics(w, contract_.clitics).lower() for w in words]
    admitted = contract_.match_residue_words
    for start in range(len(lowered) - len(tokens) + 1):
        if lowered[start:start + len(tokens)] != tokens:
            continue
        residue = lowered[:start] + lowered[start + len(tokens):]
        if all(word in admitted for word in residue):
            return True
    return False


# -- checking ----------------------------------------------------------------

def _normalise(token: str) -> str:
    return _WS.sub(" ", str(token or "").strip()).lower()


def tokens_of(entries: object) -> list[str]:
    """Every literal token in a `self_reference:` entry list, in document order.

    A `{ref: ...}` entry contributes nothing here and is not an error: a ref
    addresses a pack list, whose membership is the pack's contract and not this
    instance's. `refs.resolve_document` has already checked that it resolves.
    """
    out: list[str] = []
    for entry in (entries if isinstance(entries, list) else []):
        raw = adornments.normalise_entry(entry)[0]
        if isinstance(raw, str):
            out.append(raw)
        elif isinstance(raw, list):
            out.extend(t for t in raw if isinstance(t, str))
    return out


def _in_vocabulary(contract_: Contract, klass: str, *candidates: str) -> bool:
    """Is any candidate spelling in a pack-backed refusal vocabulary?

    CANDIDATES rather than one value, because `chief executive officer` is one
    office title spelled in three words and `officer` is another. A check on the
    head alone would miss the first; a check on the whole token alone would miss
    `the chief executive officer`.

    A class whose vocabulary did not resolve answers False HERE and is reported
    NOT CHECKED, BY NAME, by `_not_checked` — never silently passed.
    """
    refusal = contract_.refusals.get(klass)
    if refusal is None or not refusal.resolved:
        return False
    return any(c in refusal.values for c in candidates if c)


def check_token(token: str, contract_: Contract) -> Problem | None:
    """The one refusal this token earns, or None.

    ONE problem and not a list, deliberately: a token that fails the shape test
    has nothing to say about the roster, and reporting both would make an author
    fix the second one.

    ORDER IS THE MESSAGE, and it is the order an author can act on:

      1. CAPITALISATION, before anything else. `The Company` is refused by the
         shape rule too, and an author told to drop the determiner would fix that
         and be refused again for the capital. One message, the first defect.
      2. The PACK VOCABULARIES against the WHOLE token, before the shape test, so
         `chief executive officer` is told it is an office title rather than told
         its non-head words are not function words — which is true, useless, and
         would send the author to `officer`.
      3. The SHAPE: a bare word that designates nothing, a residue that is not
         closed-class, a determiner form the qualifier already admits.
      4. The pack vocabularies against the HEAD, which only a legal shape reaches.
      5. The ROSTER, which is the only class that can separate a common noun from
         an issuer name and the only one that needs a file to do it.
    """
    raw = _WS.sub(" ", str(token or "").strip())
    if not raw:
        return Problem(ERROR, f"self_reference token {token!r} is empty", token)

    from . import patterns
    if any(patterns.lint_block("proper_noun_patterns").matches(w) for w in raw.split(" ")):
        return Problem(ERROR, contract_.refusal_shape(
            token,
            "it is not lowercase. The matcher is case-insensitive, so a capital "
            "in a DECLARED token buys nothing — its only effect is to let a "
            "proper noun wear a common noun's shape."),
            token, "capitalised")

    normalised = raw.lower()
    words = normalised.split(" ")
    head, rest = words[-1], words[:-1]

    office = contract_.refusal_shape(
        token,
        "it is an OFFICE TITLE. A title on a resolve list relabels every person "
        "holding that office, in every filing, as the registrant.")
    marker = contract_.refusal_shape(
        token,
        "it is a CORPORATE LEGAL-FORM MARKER. A legal form is what every company "
        "in the corpus has in common, so it designates the filer only by "
        "accident of which one is mentioned.")

    if _in_vocabulary(contract_, "office_title", normalised):
        return Problem(ERROR, office, token, "office_title")
    if _in_vocabulary(contract_, "type_form_marker", normalised):
        return Problem(ERROR, marker, token, "type_form_marker")

    standing = contract_.standing
    if not rest:
        if head in contract_.redundant_leaders and head not in standing:
            return Problem(ERROR, contract_.refusal_shape(
                token,
                "a bare article, demonstrative or function word designates "
                "nothing on its own."),
                token, "non_function_residue")
    else:
        stray = [w for w in rest if w not in contract_.token_residue_words]
        if stray:
            return Problem(ERROR, contract_.refusal_shape(
                token,
                f"the non-head word(s) {stray!r} are not in the residue class "
                "the contract declares (the definite determiners, since "
                "2026-09-12) and are not possessives, so the token is a name "
                "rather than a closed-class designation of the filer."),
                token, "non_function_residue")
        if all(w in contract_.redundant_leaders for w in rest):
            return Problem(ERROR, contract_.refusal_shape(
                token,
                f"it is REDUNDANT with the bare head noun {head!r}. Since "
                "2026-09-11 the token is an ANCHOR: it matches at a word "
                "boundary anywhere in a surface, and the surface qualifies when "
                "its residue is definite determiners and possessive clitics, so "
                f"{head!r} already matches this and every other determiner form "
                f"of it. Declare {head!r} instead."),
                token, "redundant_determiner")

    if not (not rest and head in standing):
        # A bare pronoun or possessive is the second admitted shape and is not a
        # head noun, so the head-noun vocabularies have nothing to say about it.
        if _in_vocabulary(contract_, "office_title", head):
            return Problem(ERROR, office, token, "office_title")
        if _in_vocabulary(contract_, "type_form_marker", head):
            return Problem(ERROR, marker, token, "type_form_marker")

    if contract_.roster_checked and contract_.roster:
        bare = " ".join(rest[1:] + [head]) if (
            rest and rest[0] in contract_.leading) else normalised
        for candidate in (normalised, bare):
            if candidate and candidate in contract_.roster:
                return Problem(ERROR,
                               contract_.refusal_roster(token, candidate),
                               token, "master_roster")
    return None


def _identity(doc: dict) -> tuple[str, str]:
    identity = (doc.get("identity") or {}) if isinstance(doc, dict) else {}
    return (str(identity.get("name") or "").strip(),
            str(identity.get("domain_version") or "").strip())


def _instance_anchor_tokens(doc: dict, types: tuple[str, ...],
                            contract_: Contract) -> set[str]:
    """Every anchor token declared on the named types of one instance.

    REFS ARE RESOLVED, and that is the whole value of the walk. Every anchor on
    the financial instance's COMPANY and COMMERCIAL_OFFERING is a `{ref: ...}`
    into the pack, so a walk that collected literals only would return the empty
    set, report no collision, and be indistinguishable from a walk that found
    nothing to report — an instrument that cannot fail, reporting clean.
    `tests/test_self_reference_shape.py` asserts the collision it finds today
    rather than asserting the absence of one.

    When the pack did not resolve, the ref contributes nothing and the caller's
    notice says the class went unchecked.
    """
    out: set[str] = set()
    if not isinstance(doc, dict) or not types:
        return out
    wanted = {t.upper() for t in types}

    def collect(raw) -> None:
        if isinstance(raw, str):
            out.add(_normalise(raw))
        elif isinstance(raw, list):
            out.update(_normalise(t) for t in raw if isinstance(t, str))
        elif isinstance(raw, dict) and raw.get("ref") and \
                contract_.pack_index is not None:
            values, problem = uri_mod.resolve(str(raw["ref"]),
                                              contract_.pack_index)
            if problem is None and values:
                out.update(_normalise(v) for v in values if isinstance(v, str))

    def walk(node) -> None:
        if not isinstance(node, dict):
            return
        for key, body in node.items():
            if not isinstance(body, dict):
                continue
            if key.upper() in wanted:
                for entry in (body.get("anchors") or []):
                    collect(adornments.normalise_entry(entry)[0])
            walk(body)

    walk(doc.get("ontology") or {})
    return {t for t in out if t}


def check_document(doc: dict, contract_: Contract) -> list[Problem]:
    """Every problem with one instance's `protagonist.self_reference` block.

    An instance with no protagonist has nothing to check and is NOT a finding
    here — `compile_v63` already warns that a bundle without one has no referent
    to resolve to, and a second complaint from a different module about the same
    absence is noise.

    THE NOT-CHECKED NOTICES ARE PART OF THE ANSWER. Three refusal classes cannot
    always run: the roster class needs a roster, the two pack-backed classes need
    a resolved pack, and the registrant-name class can never run in this repo at
    all. Each one that did not run is named, once, at WARN. `land_instance.py`
    refuses on any finding, so `conformance` drops warnings on the way out and
    the compiler surfaces them — which is where a warning is a warning.
    """
    if not contract_.declares() or not isinstance(doc, dict):
        return []
    protagonist = doc.get("protagonist")
    if not isinstance(protagonist, dict):
        return []
    tokens = tokens_of(protagonist.get(SUGAR))
    if not tokens:
        return []

    allowed = frozenset()
    record = contract_.grandfathered.get(_identity(doc))
    if record is not None:
        allowed = record.tokens

    out: list[Problem] = []
    for token in tokens:
        problem = check_token(token, contract_)
        if problem is None:
            continue
        if _normalise(token) in allowed:
            continue
        out.append(problem)

    out.extend(_not_checked(contract_))
    out.extend(_anchor_collisions(doc, tokens, contract_))
    return out


def _not_checked(contract_: Contract) -> list[Problem]:
    """One WARN per refusal class that could not run on this document."""
    out: list[Problem] = []
    for name in PACK_ONLY:
        refusal = contract_.refusals.get(name)
        if refusal is not None and not refusal.resolved:
            out.append(Problem(
                WARN,
                f"the {name!r} refusal class was NOT CHECKED: its vocabulary "
                f"lives at {refusal.pack_path!r} and the pack did not resolve "
                "it on this run. A token that IS an office title or a corporate "
                "legal-form marker passes here.",
                klass=name))
    if not contract_.function_words_resolved:
        out.append(Problem(
            WARN,
            "the match-time RESIDUE VOCABULARY was NOT RESOLVED: "
            f"{list(contract_.residue_pack_paths)} did not resolve against the "
            "pack on this run, so the redundancy refusal saw only the "
            "contract's own articles and demonstratives. A determiner form "
            "spelled with a function word the pack carries and the contract "
            "does not passes here.",
            klass="redundant_determiner"))
    if not contract_.roster_checked:
        out.append(Problem(
            WARN,
            "the master-roster refusal class was NOT CHECKED: "
            f"{CONTRACT.relative_to(REPO)} declares no `master_roster.path`, so "
            "a token with a legal shape that IS an issuer name passes here. "
            "Shape cannot separate the two; only a roster can.",
            klass="master_roster"))
    out.append(Problem(
        WARN,
        "the 'registrant_name' refusal class was NOT CHECKED and cannot be, in "
        "this repo: a bundle is authored once and run against every filer, so "
        "the registrant and its aliases arrive at RUN TIME. Core enforces this "
        "class at load. Named rather than dropped — a refusal class that exists "
        "in the ruling and nowhere in the file is a class everybody assumes "
        "somebody else is doing.",
        klass="registrant_name"))
    return out


def _anchor_collisions(doc: dict, tokens: list[str],
                       contract_: Contract) -> list[Problem]:
    """WARN for a declared token that is also a type anchor of this instance.

    THE GATE-DESIGN GAP, reported rather than tuned away. The sprint plan's class
    is "any token that is a type anchor of COMPANY/COMMERCIAL_OFFERING (e.g.
    `inc`, `corp`)". Keyed on the instance's resolved anchors it refuses
    `company`, because the financial instance's COMPANY anchor list IS the pack's
    `corporate_legal_suffixes` and that block contains `Company` — the head noun
    the 9/11 amendment exists to restore. A vocabulary lint built on token shape
    cannot tell `Inc` from `Company` when one list holds both.

    So the REFUSAL is keyed on `corporate_suffixes` (the plan's own examples, and
    no common head noun), and the residual collision is reported HERE, by token,
    on every compile. The CTO sees the class rather than being told it is clean.
    Today it fires on exactly one token, and that token is deliberate.
    """
    refusal = contract_.refusals.get("type_form_marker")
    if refusal is None or not refusal.warn_on_instance_anchors:
        return []
    anchors = _instance_anchor_tokens(
        doc, refusal.warn_on_instance_anchors, contract_)
    if not anchors:
        return []
    hits = sorted({_normalise(t) for t in tokens} & anchors)
    if not hits:
        return []
    return [Problem(
        WARN,
        f"self_reference token(s) {hits} are ALSO declared type anchors of "
        f"{list(refusal.warn_on_instance_anchors)} on this instance. Not "
        "refused: the anchor list that carries them is the pack's legal-suffix "
        "block, which holds the head noun this rule exists to admit alongside "
        "the markers it exists to refuse, so a refusal keyed on it would refuse "
        "the CEO's own token. Reported so the residual class is visible rather "
        "than assumed clean.",
        klass="type_form_marker")]
