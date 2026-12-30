"""The WEIGHTED CUE SET and the TYPE-SIGNATURE invariant — schema v6.3.7.

WHAT THE SLOT IS FOR. `relationships.<REL>.anchors` asks "does this exact string
appear". It is the wrong question for `offers`: measured on the five-filing bed
at kgspin-core 23efc17 with financial-v6.3.8, 37 of the 63 missed `offers` edges
are colon lists whose lead-in is simply not the phrase `products include`, and
the same `include` entry that catches the rest also seats geography as a product
in accounting prose. So 6.3.7 declares a second question —

    2026-09-11: "weight multiple anchors as a means not exact phrase so
    product and include are 2 anchors that together regardless of order in the
    same sentence seem like high confidence of offers as the rel."

— an ORDER-FREE weighted vocabulary, summed per sentence against a threshold.

TWO CHECKS LIVE HERE AND THEY FAIL DIFFERENTLY.

  THE SHAPE of one `cues:` block: a threshold that is a number, records that are
  records, weights that are weights, and no token declared twice. Entry-level,
  and it is what `conformance._entries` is to an anchor list.

  THE INVARIANTS that are facts about the WHOLE DOCUMENT, which no per-block
  check can see:

    UNSATISFIABLE — a cue set whose total available mass is below its own
    threshold. Nothing can ever claim a span for that predicate, and a sieve that
    never fires reads downstream exactly like a sieve nobody wrote. This is the
    ACTS-ADMITS defect of the v6.3.3 lever content, in the other direction.

    AMBIGUOUS TYPE SIGNATURE — two predicates BOTH flagged `type_signature: true`
    that admit the same (subject type, object type) pair. The ent-first path
    triangulates the predicate FROM the pair, so two claimants make the answer
    depend on authoring order. The compiler REFUSES, naming both predicates and
    the pair, with `reason_code=ambiguous_type_signature`. It never guesses.

NOTHING IN THIS FILE NAMES A TOKEN, A WEIGHT OR A PREDICATE. The vocabulary is
bundle CONTENT and arrives with a receipt in the instance that carries it; a
default vocabulary here would be a gate module authoring content (RCA
2026-08-10).

THE TRIGGER ROLES SUM IN. A `trigger:` role on a type anchor (schema v6.3.7,
`scripts/compiler/roles.py`) contributes its weight to the named predicate's sentence
score exactly as a `cues.tokens[]` record does. Every reachability question here
therefore asks `roles.triggers()` as well as the block, or it would report a cue
set as unsatisfiable while the mark satisfies it on its own.

    AND THE SCHEMA'S SUM IS OVER MATCHES, NOT DECLARATIONS. The ®/™ mark is
    declarable both ways at once, and the design of record declares it both ways
    deliberately ("the mark, as a cue (same entry as 2.1 via ref)"). One ® in a
    sentence is one piece of evidence however many declarations match it, so the
    two contribute ONCE. `available_mass` below adds them anyway and says why:
    it is used for a REFUSAL, and over-counting is the direction that cannot
    produce a false one.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from . import roles as roles_mod

#: The keys a `cues:` block admits. CLOSED — an unknown key is a declaration
#: nothing reads that looks exactly like one something does.
BLOCK_KEYS = ("threshold", "tokens")
#: The largest threshold kgspin-core loads (it refuses a threshold above 100, or at or below 0, at load).
THRESHOLD_MAX = 100

#: The keys one cue RECORD admits, and which of them is required.
#:
#: `weight` is required outright: there is no defensible default and a number
#: invented here would be a calibration claim nobody made.
#:
#: THE CUE ITSELF HAS TWO SPELLINGS FROM v6.3.8 AND EXACTLY ONE PER RECORD —
#: a literal `token:`, or a `ref:` naming a pack list whose resolved surfaces are
#: the cue. The ref spelling is what the retracted `trigger` role leaves behind:
#: the ®/™/℠ mark is a cue like any other, its surfaces are a LANGUAGE FACT the
#: pack owns, and a domain that re-typed them here would be the second copy of a
#: list this repo has already paid for twice. Neither is required ALONE, which is
#: why `RECORD_REQUIRED` no longer names `token` and `_one_cue_spelling` exists
#: instead: "exactly one of two" is not expressible as a required-keys tuple, and
#: a tuple that pretended otherwise would refuse every ref record by name.
RECORD_KEYS = ("token", "ref", "stem", "weight")
RECORD_REQUIRED = ("weight",)

#: The two spellings of the cue itself. Exactly one per record.
CUE_SPELLINGS = ("token", "ref")
#: The CODES of the record refusals, as the entry-grammar export cites them (the
#: messages are unchanged): exactly one of CUE_SPELLINGS, and every RECORD_REQUIRED key.
SPELLING_CODE = "validator.cues.spelling"
REQUIRED_CODE = "validator.cues.required"
#: The record keys a reader DEFAULTS when absent, and the reader's cite (defaults belong to the grammar
#: and are exported). `weight` has NO default: both readers refuse a record without one (RECORD_REQUIRED here; core
#: execution/_cue_claim.py:320, `_number`).
RECORD_DEFAULTS = {"stem": False}
RECORD_DEFAULTS_CITE = "kgspin-core execution/_cue_claim.py:349 @ d097a0193 (`stem = entry.get(\"stem\", False)`)"
#: A BARE TERM (a string, not a record) is no cue entry in either reader — there is no cue-token sugar.
BARE_TERM_REFUSED_CITE = ("blueprint scripts/compiler/cues.py `_record` (a non-record is refused); kgspin-core "
                          "execution/_cue_claim.py:320 @ d097a0193 (\"is not a mapping with `token` and `weight`\")")


#: The formation flag that carries the cross-predicate invariant, and the one
#: that needs a companion. Named here because this module is the reader of BOTH
#: and the dictionary is where their meaning is declared.
TYPE_SIGNATURE = "type_signature"
POSSESSIVE = "possessive_is_rel_marker"
SUBJECT_COREFERENCE = "subject_coreference"
#: Schema v6.3.10: the word that also arms the THIRD-PARTY possessive
#: fixed point. "Company" is the predicate's own `subject_types`, never a type
#: name, which is why a predicate with none cannot carry it.
ANY_COMPANY = "any_company"
#: The words that RESOLVE a subject self-reference, so the possessive marker has
#: something to mark. `any_company` is a superset of `protagonist` in core.
RESOLVING_REFERENTS = ("protagonist", ANY_COMPANY)

#: `subject_coreference` is one of two WORDS, or a type name, or a list of type names from either ontology tier;
#: `any_company` (removed in 6.3.11) is refused by name.
COREFERENCE_WORDS = ("protagonist", "disabled")

#: The `reason_code` a refused ambiguous signature carries, verbatim. It is the
#: string kgspin-core ledgers and the string a reader asserts on,
#: so it is declared once and formatted into the message rather than typed twice.
AMBIGUOUS_REASON_CODE = "ambiguous_type_signature"

ERROR, WARN = "error", "warn"


@dataclass
class Problem:
    """One thing wrong with one cue set, or with the document's flags."""
    level: str      # "error" | "warn"
    message: str

    def __str__(self) -> str:
        return self.message


def declares(doc: dict) -> bool:
    """Does this document carry a `cues:` block on any predicate?"""
    return bool(blocks(doc))


def blocks(doc: dict) -> list[tuple[str, object]]:
    """`(rel name, block)` for every predicate declaring `cues:`."""
    out: list[tuple[str, object]] = []
    for rel, spec in ((doc.get("relationships") or {}) or {}).items():
        if isinstance(spec, dict) and "cues" in spec:
            out.append((str(rel), spec.get("cues")))
    return out


# -- the shape of one block --------------------------------------------------

def check_block(block: object) -> list[Problem]:
    """Every problem with ONE `cues:` block, in the order an author reads them."""
    if block is None:
        return []
    if not isinstance(block, dict):
        return [Problem(ERROR, f"`cues` is {_kind_of(block)}, not a map of "
                               f"{', '.join(BLOCK_KEYS)}")]

    out: list[Problem] = []
    for key in block:
        if key not in BLOCK_KEYS:
            out.append(Problem(
                ERROR,
                f"`cues` admits {', '.join(BLOCK_KEYS)}; {key!r} is not one of "
                "them"))

    threshold = block.get("threshold")
    if threshold is None:
        out.append(Problem(
            ERROR,
            "`cues` declares no `threshold`. A weighted vocabulary with no "
            "decision boundary scores every sentence and claims none of them."))
    elif isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        out.append(Problem(
            ERROR,
            f"cues.threshold is {_kind_of(threshold)}; it is a number the "
            "sentence's cue sum is compared against with `>=`"))
    elif math.isnan(threshold):
        out.append(Problem(
            ERROR,
            "cues.threshold is nan, which is not a number; it must be above 0 "
            "and at most 100. kgspin-core refuses it when it loads the bundle."))
    elif threshold <= 0:
        out.append(Problem(
            ERROR,
            f"cues.threshold is {threshold!r}. A threshold of 0 or below is "
            "cleared by a sentence carrying no cue at all, which claims every "
            "sentence in the corpus; it must be above 0."))
    elif threshold > THRESHOLD_MAX:
        out.append(Problem(
            ERROR,
            f"cues.threshold is {threshold!r}, above {THRESHOLD_MAX:g}; it must "
            f"be above 0 and at most {THRESHOLD_MAX:g}. kgspin-core refuses a "
            "larger threshold when it loads the bundle."))

    tokens = block.get("tokens")
    if tokens is None:
        out.append(Problem(
            ERROR,
            "`cues` declares no `tokens`. An empty vocabulary is expressible — "
            "`tokens: []` says the predicate is cued by trigger ROLES alone — "
            "but omitting the key is an unmade decision, and this reader will "
            "not turn one into the other."))
        return out
    if not isinstance(tokens, list):
        out.append(Problem(
            ERROR,
            f"cues.tokens is {_kind_of(tokens)}; it is a list of cue records "
            f"({{{', '.join(RECORD_KEYS)}}})"))
        return out

    seen: dict[str, int] = {}
    for i, record in enumerate(tokens):
        out.extend(_record(record, i))
        if not isinstance(record, dict):
            continue
        # DUPLICATE DETECTION SPANS BOTH SPELLINGS, keyed on the spelling AND the
        # value so a literal token can never collide with a ref that happens to
        # read like one. Two records naming the same pack list are the same
        # defect a repeated token is: two cues in the vocabulary that score as
        # one, with the applied weight decided by authoring order.
        for spelling in CUE_SPELLINGS:
            value = record.get(spelling)
            if not isinstance(value, str):
                continue
            key = f"{spelling}:{value.strip().lower()}"
            if key in seen:
                out.append(Problem(
                    ERROR,
                    f"cues.tokens[{i}] declares {spelling} {value!r}, which "
                    f"tokens[{seen[key]}] already declares. The sum is over "
                    "DISTINCT cues, so two records for one cue read as two "
                    "cues and score as one — and which weight applied would "
                    "depend on authoring order."))
            else:
                seen[key] = i
    return out


def _record(record: object, i: int) -> list[Problem]:
    where = f"cues.tokens[{i}]"
    if not isinstance(record, dict):
        return [Problem(ERROR, f"{where} is {_kind_of(record)}, not a cue record "
                               f"({{{', '.join(RECORD_KEYS)}}})")]
    out: list[Problem] = []
    for key in record:
        if key not in RECORD_KEYS:
            out.append(Problem(
                ERROR,
                f"{where} admits {', '.join(RECORD_KEYS)}; {key!r} is not one of "
                "them"))
    for key in RECORD_REQUIRED:
        if key not in record:
            out.append(Problem(ERROR, f"{where} declares no {key!r}, which is required"))

    spellings = [s for s in CUE_SPELLINGS if s in record]
    if len(spellings) > 1:
        out.append(Problem(
            ERROR,
            f"{where} declares BOTH {' and '.join(spellings)}. A record is ONE "
            "cue and these are two spellings of what that cue is; there is no "
            "reading of a record carrying both that this gate could pick without "
            "guessing which one the author meant."))
    elif not spellings:
        out.append(Problem(
            ERROR,
            f"{where} declares neither "
            f"{' nor '.join(CUE_SPELLINGS)}, so it is a weight attached to "
            "nothing. One of the two is required."))

    ref = record.get("ref")
    if "ref" in record and (not isinstance(ref, str) or not ref.strip()):
        out.append(Problem(
            ERROR,
            f"{where}.ref is {_kind_of(ref)}; it is a pack list URI "
            "(`linguistic/<section>/<block>`) whose resolved surfaces are this "
            "record's cue"))
    if "ref" in record and "stem" in record:
        out.append(Problem(
            ERROR,
            f"{where} declares `stem` beside `ref`. A pack list is a closed set "
            "of literal surfaces — the pack owns what is in it — and stemming a "
            "mark is not a thing. Declare the stemmed form in the pack, or use "
            "the literal `token` spelling."))

    token = record.get("token")
    if token is not None and (not isinstance(token, str) or not token.strip()):
        out.append(Problem(
            ERROR,
            f"{where}.token is {_kind_of(token)}; it is a non-empty string "
            "matched at a word boundary against the sentence"))
    elif isinstance(token, str) and token != token.lower():
        out.append(Problem(
            WARN,
            f"{where}.token {token!r} carries capitals. Cues are matched "
            "case-insensitively, so the capitals carry no information and the "
            "next reader has to work that out; write it lowercase."))

    stem = record.get("stem")
    if stem is not None and not isinstance(stem, bool):
        out.append(Problem(
            ERROR,
            f"{where}.stem is {_kind_of(stem)}; it is a boolean (default false)"))

    weight = record.get("weight")
    if weight is not None:
        if isinstance(weight, bool) or not isinstance(weight, (int, float)):
            out.append(Problem(
                ERROR,
                f"{where}.weight is {_kind_of(weight)}; it is a float 0-1"))
        elif not 0 <= float(weight) <= 1:
            out.append(Problem(
                ERROR, f"{where}.weight is {weight!r}; the declared range is 0-1"))
        elif float(weight) == 0:
            out.append(Problem(
                WARN,
                f"{where}.weight is 0, so the token contributes nothing to any "
                "sentence. A zero-weight cue is a token in a vocabulary that "
                "does not participate in it — which reads as a cue somebody "
                "measured and reads nothing like a cue somebody meant to remove."))
    return out


# -- the invariants that are facts about the document ------------------------

def available_mass(doc: dict, rel: str) -> float:
    """An UPPER BOUND on the sum a sentence could reach for `rel`.

    Asks `roles.triggers()` as well as the block, because a `trigger:` role on a
    type anchor sums into the same total. A reachability check that read only the
    block would report a cue set as unsatisfiable in exactly the case the design
    is built around: the ®/™ mark claiming a span on its own.

    AN UPPER BOUND AND NOT THE TRUE MAXIMUM, deliberately. The schema's sum is
    over distinct cue MATCHES, so the mark declared BOTH as a cue token and as a
    trigger role contributes once — and this function adds both. That is the
    conservative direction for the one thing it is used for: `unsatisfiable`
    REFUSES only when even the most generous reading falls short, so a bound that
    over-counts can never produce a false refusal. It can miss a true one, and
    that is the trade taken knowingly: a missed refusal is a warning somebody
    else's gate gives, and a false refusal is a legitimate bundle this repo will
    not compile.
    """
    total = 0.0
    spec = ((doc.get("relationships") or {}) or {}).get(rel)
    block = spec.get("cues") if isinstance(spec, dict) else None
    if isinstance(block, dict):
        for record in block.get("tokens") or ():
            if isinstance(record, dict):
                weight = record.get("weight")
                if not isinstance(weight, bool) and isinstance(weight, (int, float)):
                    total += float(weight)
    for _, predicate, weight in roles_mod.triggers(doc):
        if predicate != rel:
            continue
        if not isinstance(weight, bool) and isinstance(weight, (int, float)):
            total += float(weight)
    return total


def unsatisfiable(doc: dict) -> list[Problem]:
    """A cue set whose total available mass cannot reach its own threshold.

    A DOCUMENT-LEVEL check because the mass has two sources and `check_block` is
    handed one of them. The message carries BOTH numbers, because "this cue set
    can never fire" sends a reader to add the numbers up and "0.9 available
    against a threshold of 1.0" does not.
    """
    out: list[Problem] = []
    for rel, block in blocks(doc):
        if not isinstance(block, dict):
            continue
        threshold = block.get("threshold")
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            continue
        if not 0 < threshold <= THRESHOLD_MAX:   # nan included: check_block refuses it with its own message
            continue
        mass = available_mass(doc, rel)
        if mass + 1e-9 < float(threshold):
            out.append(Problem(
                ERROR,
                f"relationships.{rel}.cues declares threshold {threshold!r} and "
                f"the whole available cue mass is {mass:g} (its own tokens plus "
                "every `trigger:` role naming it). No sentence can ever reach "
                "the threshold, so no span is ever claimed — and a rule that "
                "never fires reads downstream exactly like a rule nobody wrote."))
    return out


def type_signature_pairs(doc: dict) -> dict[str, set[tuple[str, str]]]:
    """`rel -> the (subject type, object type) pairs it admits`, FLAGGED rels only.

    The cross product of the two seats, which is what "admits the pair" means: a
    predicate declaring two subject types and one object type admits two pairs,
    and a signature rule that looked only at the first of each would let the
    second through unchecked.
    """
    out: dict[str, set[tuple[str, str]]] = {}
    for rel, spec in ((doc.get("relationships") or {}) or {}).items():
        if not isinstance(spec, dict):
            continue
        formation = spec.get("formation")
        if not isinstance(formation, dict) or formation.get(TYPE_SIGNATURE) is not True:
            continue
        subjects = [s for s in (spec.get("subject_types") or ()) if isinstance(s, str)]
        objects = [o for o in (spec.get("object_types") or ()) if isinstance(o, str)]
        out[str(rel)] = {(s, o) for s in subjects for o in objects}
    return out


def ambiguous_type_signatures(doc: dict) -> list[Problem]:
    """Two FLAGGED predicates admitting one pair. The refusal, named.

    The message carries `reason_code=ambiguous_type_signature`, both predicate
    names and the pair — the shape kgspin-core ledgers and the shape a
    reader asserts on verbatim. A refusal that named only the
    pair would leave the author to find which two predicates claim it.
    """
    pairs = type_signature_pairs(doc)
    out: list[Problem] = []
    names = sorted(pairs)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            shared = sorted(pairs[first] & pairs[second])
            if not shared:
                continue
            rendered = ", ".join(f"({s}, {o})" for s, o in shared)
            out.append(Problem(
                ERROR,
                f"reason_code={AMBIGUOUS_REASON_CODE}: relationships.{first} and "
                f"relationships.{second} both declare "
                f"formation.{TYPE_SIGNATURE}: true and both admit {rendered}. The "
                "ent-first path triangulates the predicate FROM the pair, so two "
                "claimants make the answer depend on authoring order. Flag one of "
                "them, or narrow a seat."))
    return out


def formation_warnings(doc: dict) -> list[Problem]:
    """The v6.3.7 formation findings that are warnings rather than refusals.

    `possessive_is_rel_marker: true` with no resolving `subject_coreference`
    (`protagonist`, or from v6.3.10 `any_company`) is the one, and from v6.3.50 only where no
    `formation.possessor_seat` is declared: a declared seat (subject or object) is the marker's whole requirement
    and needs no list, and a marker with no seat is refused (`possessor_seat_problems`), so the warning then rides
    beside that error.
    """
    out: list[Problem] = []
    for rel, spec in sorted(((doc.get("relationships") or {}) or {}).items()):
        if not isinstance(spec, dict):
            continue
        formation = spec.get("formation")
        if not isinstance(formation, dict):
            continue
        if formation.get(POSSESSIVE) is not True:
            continue
        if possessor_seat(doc, rel) in ("subject", "object"):
            continue            # the declared possessor seat arms the possessive fixed point
        if formation.get(SUBJECT_COREFERENCE) in RESOLVING_REFERENTS:
            continue
        if names_types(formation.get(SUBJECT_COREFERENCE)):
            continue
        out.append(Problem(
            WARN,
            f"relationships.{rel}.formation.{POSSESSIVE} is true but "
            f"{SUBJECT_COREFERENCE} is "
            f"{formation.get(SUBJECT_COREFERENCE)!r}, not 'protagonist', "
            f"{ANY_COMPANY!r} (to 6.3.10) or a type set (6.3.11). The "
            "possessive marks the relationship on the RESOLVED self-reference, "
            "and nothing here resolves one — so the setting currently does "
            "nothing."))
    return out


#: the seats `formation.possessor_seat` may name
POSSESSOR_SEATS = ("subject", "object")
#: its value where the possessive takes no seat
NO_SEAT = "none"


def possessor_seat(doc: dict, rel: str) -> object:
    """The seat `formation.possessor_seat` of `rel` names, beside its possessive marker; None where it is `none`."""
    spec = ((doc.get("relationships") or {}) or {}).get(rel) or {}
    formation = (spec.get("formation") or {}) if isinstance(spec, dict) else {}
    seat = formation.get("possessor_seat") if isinstance(formation, dict) else None
    return None if seat == NO_SEAT else seat


def possessor_seat_problems(doc: dict) -> list[Problem]:
    """The possessor's seat, `formation.possessor_seat`, refused where it cannot be read. kgspin-core refuses the same
    at load:

    * `seat_choice.possessive_seat` (on `relationship_defaults` or a relationship) is retired: the seat sits beside
      the marker, and declaring it arms no weighted seat choice;
    * a value outside `subject | object | none`, whether or not the marker is armed;
    * `possessive_is_rel_marker: true` with no seat: the marker says a possessor takes a seat, and nothing says which;
    * an armed marker whose POSSESSOR SET is empty (the `subject_coreference` list, else the seat's types): no type
      could possess."""
    out: list[Problem] = []
    blocks = [("relationship_defaults.seat_choice",
               ((doc.get("relationship_defaults") or {}) or {}).get("seat_choice"))]
    blocks += [(f"relationships.{rel}.seat_choice", spec.get("seat_choice"))
               for rel, spec in sorted(((doc.get("relationships") or {}) or {}).items()) if isinstance(spec, dict)]
    for where, blk in blocks:
        if isinstance(blk, dict) and "possessive_seat" in blk:
            out.append(Problem(
                ERROR,
                f"{where}.possessive_seat is retired (6.3.50): the seat a possessor takes is "
                "relationships.<REL>.formation.possessor_seat (subject or object), beside the possessive marker, "
                "and declaring it arms no weighted seat choice. Move it there, or remove it."))
    for rel, spec in sorted(((doc.get("relationships") or {}) or {}).items()):
        if not isinstance(spec, dict):
            continue
        formation = spec.get("formation")
        if not isinstance(formation, dict):
            continue
        seat = possessor_seat(doc, rel)
        if seat is not None and seat not in POSSESSOR_SEATS:
            out.append(Problem(
                ERROR,
                f"relationships.{rel}.formation.possessor_seat is {seat!r}, not a legal value (the legal values: "
                f"{', '.join((*POSSESSOR_SEATS, NO_SEAT))})."))
            continue
        if formation.get(POSSESSIVE) is not True:
            continue
        if seat in POSSESSOR_SEATS:
            seat_key = f"{seat}_types"
            seat_types = {str(t) for t in (spec.get(seat_key) or ())}
            value = formation.get(SUBJECT_COREFERENCE)
            listed = set(resolve_coreference_types(value, doc)[0]) if names_types(value) else set()
            if (listed & seat_types) if listed else seat_types:
                continue
            out.append(Problem(
                ERROR,
                f"relationships.{rel}.formation.{POSSESSIVE} is true and no type may possess: "
                f"relationships.{rel}.formation.possessor_seat is {seat!r}, "
                f"relationships.{rel}.{seat_key} is {sorted(seat_types)} and "
                f"relationships.{rel}.formation.{SUBJECT_COREFERENCE} is {value!r}. The possessor's types are "
                "the list (a subset of the possessor seat's types) or, with no list, that seat's types; an empty "
                "set marks nothing. Declare the seat's types, or name a list inside them, or set the marker "
                "false."))
            continue
        out.append(Problem(
            ERROR,
            f"relationships.{rel}.formation.{POSSESSIVE} is true and "
            f"relationships.{rel}.formation.possessor_seat names no seat: an armed possessive marker needs the seat "
            "its possessor takes, subject or object. Declare it, or set the marker false."))
    return out


def names_types(value: object) -> bool:
    """True when a `subject_coreference` value names TYPES rather than a word.

    A list always does. A string does unless it is one of the two words (or `any` / `any_company`, which
    `subject_coreference_problems` refuses by name).
    """
    if isinstance(value, list):
        return bool(value)
    if not isinstance(value, str) or not value.strip():
        return False
    return value.strip().lower() not in COREFERENCE_WORDS + ("any", ANY_COMPANY)


def ontology_tiers(doc: dict) -> tuple[dict[str, list[str]], set[str]]:
    """(children_by_parent, every domain type) — the compiler's own derivation.

    Computed exactly as `compile` builds `ontology.children_by_parent` (a child
    is an UPPERCASE key holding a map, sorted), so the check and the emission can
    never disagree about what a parent means.
    """
    children_by_parent: dict[str, list[str]] = {}
    for parent, body in sorted((doc.get("ontology") or {}).items()):
        if not isinstance(body, dict):
            continue
        children_by_parent[str(parent)] = sorted(
            str(name) for name, spec in body.items()
            if str(name).isupper() and isinstance(spec, dict))
    domain_types = {child for children in children_by_parent.values() for child in children}
    return children_by_parent, domain_types


def resolve_coreference_types(value: object, doc: dict) -> tuple[list[str], list[str]]:
    """(the resolved, sorted domain types, the reasons it cannot resolve).

    A spaCy PARENT is expanded to ALL of its children through
    `ontology.children_by_parent`; a DOMAIN TYPE is used as written; a list may mix
    the two. A name that is both a parent and one of that parent's own children
    resolves as the PARENT: the proof case ("advises ... subject_coreference:
    PERSON where PERSON has two children") reads the name that way. The result is a
    SET — never special-cased to one type, because one parent can have several
    children — emitted sorted so the artifact's bytes do not depend on how the
    author ordered the list.
    """
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list) or not names:
        return [], [f"{value!r} names no type: the value is a word "
                    f"({' | '.join(COREFERENCE_WORDS)}), a type name, or a NON-EMPTY list "
                    "of type names"]
    children_by_parent, domain_types = ontology_tiers(doc)
    resolved: set[str] = set()
    problems: list[str] = []
    for name in names:
        if not isinstance(name, str) or not name.strip():
            problems.append(f"{name!r} is not a type name")
        elif name in children_by_parent:
            if not children_by_parent[name]:
                problems.append(f"{name!r} is a spaCy parent with no domain types under it")
            resolved.update(children_by_parent[name])
        elif name in domain_types:
            resolved.add(name)
        elif name.strip().lower() in COREFERENCE_WORDS + (ANY_COMPANY,):
            problems.append(f"{name!r} is a word, and a word stands alone — it cannot be a "
                            "member of a type list")
        else:
            problems.append(
                f"{name!r} is neither a domain type nor a spaCy parent this ontology "
                f"declares (parents: {', '.join(sorted(children_by_parent)) or 'none'})")
    return sorted(resolved), problems


def subject_coreference_problems(doc: dict) -> list[Problem]:
    """Every unusable `formation.subject_coreference`.

    A value naming types must RESOLVE, and the
    resolved set must be a SUBSET of the types of the seat the possessor takes — the
    `object_types` where `formation.possessor_seat` is `object`, else the `subject_types`
    (from v6.3.50: the list limits the POSSESSOR) — else REFUSED, the same shape as the
    refusal on an empty seat it replaces. The
    removed `any_company` is refused by name. kgspin-core refuses the same artifact
    at load (an unknown or empty type list); this is the authoring-time half, and
    the only half that can see a PARENT, because the artifact carries children only.
    """
    out: list[Problem] = []
    for rel, spec in sorted(((doc.get("relationships") or {}) or {}).items()):
        if not isinstance(spec, dict):
            continue
        formation = spec.get("formation")
        if not isinstance(formation, dict) or SUBJECT_COREFERENCE not in formation:
            continue
        value = formation[SUBJECT_COREFERENCE]
        where = f"relationships.{rel}.formation.{SUBJECT_COREFERENCE}"
        subject_types = [str(t) for t in (spec.get("subject_types") or ())]
        seat_key = "object_types" if possessor_seat(doc, rel) == "object" else "subject_types"
        seat_types = [str(t) for t in (spec.get(seat_key) or ())]
        if isinstance(value, str) and value.strip().lower() == ANY_COMPANY:
            out.append(Problem(
                ERROR,
                f"{where} is {ANY_COMPANY!r}, which schema 6.3.11 REMOVED "
                "(legacy_key_index.removed_values). Write the type(s) "
                f"it meant: this predicate's subject_types are {subject_types}."))
            continue
        if not names_types(value):
            continue
        resolved, problems = resolve_coreference_types(value, doc)
        if problems:
            out.append(Problem(ERROR, f"{where} is {value!r}: " + "; ".join(problems) + "."))
            continue
        if not seat_types:
            out.append(Problem(
                ERROR,
                f"{where} names types ({resolved}) and relationships.{rel}.{seat_key} "
                "is empty. The resolved set must be a subset of the types of the seat the "
                "possessor takes; with none declared it would seat every "
                "candidate before a possessive. Declare the seat's types, or use "
                "'protagonist'."))
            continue
        outside = [t for t in resolved if t not in seat_types]
        if outside:
            out.append(Problem(
                ERROR,
                f"{where} is {value!r}, which resolves through "
                f"ontology.children_by_parent to {resolved}; {outside} "
                f"{'is' if len(outside) == 1 else 'are'} not in "
                f"relationships.{rel}.{seat_key} {seat_types} (the seat the possessor takes: "
                f"relationships.{rel}.formation.possessor_seat is "
                f"{possessor_seat(doc, rel) or 'absent'}). The resolved set must be a subset "
                "of that seat's types: the list limits the possessor. "
                "Name only types the possessor's seat admits, or declare them on that seat."))
    return out


def compiled_subject_coreference(doc: dict, rel: str) -> object:
    """The value the ARTIFACT carries for one predicate's `subject_coreference`.

    A value naming types is carried as the resolved, sorted list of domain types; core never sees a parent. A word
    is carried as written.
    """
    spec = ((doc.get("relationships") or {}).get(rel) or {})
    value = (spec.get("formation") or {}).get(SUBJECT_COREFERENCE)
    if not names_types(value):
        return value
    resolved, problems = resolve_coreference_types(value, doc)
    if problems:
        raise ValueError(f"relationships.{rel}.formation.{SUBJECT_COREFERENCE}: "
                         + "; ".join(problems))
    return resolved


def _kind_of(value: object) -> str:
    return {
        str: "a string", bool: "a boolean", int: "an integer", float: "a float",
        list: "a list", dict: "a map", type(None): "null",
    }.get(type(value), type(value).__name__)


#: Schema v6.3.21 — kgspin-core's formation-landing flags. Each maps to the value shape core
#: validates at LOAD: a bool for the three STRUCTURAL arms; a bare integer (never a bool) with a
#: floor for the two TUNABLE magnitudes.
FORMATION_LANDING_BOOLEANS = ("acquirer_clause_licence", "possessor_parent",
                              "structural_token_endpoint")
FORMATION_LANDING_INTEGERS = {"subject_clause_gap_tokens": 0,
                              "structural_token_min_lower_occurrences": 1}


#: Schema v6.3.53 — what a lost licence takes off a reading, by its place in a relationship: a number of 0 or more.
#: `refuse` says the reading is worth nothing.
REFUSE = "refuse"
LICENCE_WEIGHTS = (("precision", "licensing_cue", "weight"), ("formation", "clause_licence_weight"))
#: Schema v6.3.55 — the weights that take no word (0 says that nothing is taken off), and the reaches, in whole links.
PLAIN_WEIGHTS = (("precision", "licensing_cue", "contrast_weight"), ("precision", "assertion", "denial_weight"),
                 ("precision", "assertion", "speculation_weight"))
REACHES = (("precision", "assertion", "marker_links"), ("precision", "assertion", "statement_links"))


def licence_weight_problems(doc: dict) -> list[Problem]:
    """Every weight taken off a reading, and every reach of a marker, that kgspin-core would refuse: anything but a finite
    number of 0 or more, a whole one for a reach."""
    out: list[Problem] = []
    blocks = [("relationship_defaults", doc.get("relationship_defaults"))] + [
        (f"relationships.{rel}", spec) for rel, spec in sorted((doc.get("relationships") or {}).items())]
    for where, spec in blocks:
        for path in (*LICENCE_WEIGHTS, *PLAIN_WEIGHTS, *REACHES):
            block = spec
            for key in path[:-1]:
                block = block.get(key) if isinstance(block, dict) else None
            if not isinstance(block, dict) or block.get(path[-1]) is None:
                continue
            value, word, whole = block[path[-1]], path in LICENCE_WEIGHTS, path in REACHES
            if word and value == REFUSE:
                continue
            if isinstance(value, bool) or not isinstance(value, int if whole else (int, float)) or not (
                    0 <= value < float("inf")):
                out.append(Problem(ERROR, f"{where}.{'.'.join(path)} is {value!r}; it is a "
                                          f"{'whole ' if whole else ''}number >= 0"
                                          + (f", or {REFUSE!r} to take the reading to 0" if word else "")))
    return out


def formation_landing_problems(doc: dict) -> list[Problem]:
    """Every v6.3.21 formation-landing value core would refuse at load.

    The authoring-time half of core's load check: `true`/`false` for the three arms; an
    integer (a YAML bool is not one) at or above its floor for the two magnitudes — `>= 0`
    for the clause gap, `>= 1` for the floor (core refuses 0)."""
    out: list[Problem] = []
    for rel, spec in sorted(((doc.get("relationships") or {}) or {}).items()):
        formation = spec.get("formation") if isinstance(spec, dict) else None
        if not isinstance(formation, dict):
            continue
        for key in FORMATION_LANDING_BOOLEANS:
            if key in formation and not isinstance(formation[key], bool):
                out.append(Problem(ERROR, f"relationships.{rel}.formation.{key} is "
                                          f"{formation[key]!r}; it is a boolean (true/false)"))
        for key, floor in FORMATION_LANDING_INTEGERS.items():
            if key not in formation:
                continue
            value = formation[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < floor:
                out.append(Problem(ERROR, f"relationships.{rel}.formation.{key} is {value!r}; "
                                          f"it is an integer >= {floor} (kgspin-core refuses "
                                          "anything else at load)"))
    return out
