"""The WEIGHTED CUE SET and the TYPE-SIGNATURE invariant — schema v6.3.7.

WHAT THE SLOT IS FOR. `relationships.<REL>.anchors` asks "does this exact string
appear". It is the wrong question for `offers`: measured on the five-filing bed
at kgspin-core 23efc17 with financial-v6.3.8, 37 of the 63 missed `offers` edges
are colon lists whose lead-in is simply not the phrase `products include`, and
the same `include` entry that catches the rest also seats geography as a product
in accounting prose. So 6.3.7 declares a second question —

    CEO 2026-09-11: "weight multiple anchors as a means not exact phrase so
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
`scripts/v63/roles.py`) contributes its weight to the named predicate's sentence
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

from dataclasses import dataclass

from pathlib import Path

from . import deprecations, dictionary, roles as roles_mod

#: The version at which `cues:` and the three new `formation` flags become legal.
#: Stated once; nothing else in this module compares versions.
SINCE = "6.3.7"

#: The keys a `cues:` block admits. CLOSED — an unknown key is a declaration
#: nothing reads that looks exactly like one something does.
BLOCK_KEYS = ("threshold", "tokens")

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
#: The CODES of the record refusals, as the entry-grammar export cites them (sprint-tuner-loop-fidelity-20261111; the
#: messages are unchanged): exactly one of CUE_SPELLINGS, and every RECORD_REQUIRED key.
SPELLING_CODE = "validator.cues.spelling"
REQUIRED_CODE = "validator.cues.required"
#: The record keys a reader DEFAULTS when absent, and the reader's cite (CTO-20261111-r7: defaults belong to the grammar
#: and are exported). `weight` has NO default: both readers refuse a record without one (RECORD_REQUIRED here; core
#: execution/_cue_claim.py:320, `_number`).
RECORD_DEFAULTS = {"stem": False}
RECORD_DEFAULTS_CITE = "kgspin-core execution/_cue_claim.py:349 @ d097a0193 (`stem = entry.get(\"stem\", False)`)"
#: A BARE TERM (a string, not a record) is no cue entry in either reader — there is no cue-token sugar.
BARE_TERM_REFUSED_CITE = ("blueprint scripts/v63/cues.py `_record` (a non-record is refused); kgspin-core "
                          "execution/_cue_claim.py:320 @ d097a0193 (\"is not a mapping with `token` and `weight`\")")

#: WHERE the dictionary declares the `ref` spelling, as a path through the
#: skeleton. Asked of the DICTIONARY rather than compared against a version
#: floor, exactly as `bind.Contract.declares()` and `roles.Contract.declares()`
#: are: the slot's presence IS the declaration, and a floor here would be a
#: second opinion about which versions admit the shape, living in the reader
#: rather than in the schema. (v6.3.8 is the first version that declares it.)
REF_SLOT = ("relationships", "<REL_NAME>", "cues", "tokens", "ref")

#: The formation flag that carries the cross-predicate invariant, and the one
#: that needs a companion. Named here because this module is the reader of BOTH
#: and the dictionary is where their meaning is declared.
TYPE_SIGNATURE = "type_signature"
POSSESSIVE = "possessive_is_rel_marker"
SUBJECT_COREFERENCE = "subject_coreference"
#: PRD-121 (schema v6.3.10): the word that also arms the THIRD-PARTY possessive
#: fixed point. "Company" is the predicate's own `subject_types`, never a type
#: name, which is why a predicate with none cannot carry it.
ANY_COMPANY = "any_company"
#: The words that RESOLVE a subject self-reference, so the possessive marker has
#: something to mark. `any_company` is a superset of `protagonist` in core.
RESOLVING_REFERENTS = ("protagonist", ANY_COMPANY)

#: PRD-121 AMENDMENT 1 (schema v6.3.11, CEO 2026-09-15 15:05): the slot names TYPES.
#: From this version `subject_coreference` is one of two WORDS, or a type name, or a
#: list of type names from either ontology tier; `any_company` is removed.
V6311 = (6, 3, 11)
COREFERENCE_WORDS = ("protagonist", "disabled")

#: The `reason_code` a refused ambiguous signature carries, verbatim. It is the
#: string kgspin-core ledgers and the string the sprint's demo signal asserts on,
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


class CueDefect(ValueError):
    """An ambiguous type signature. Raised where bytes must not be produced."""


def ref_declared(root) -> bool:
    """Does THIS dictionary declare the `ref` cue spelling?"""
    node = root
    for name in REF_SLOT:
        node = node.children.get(name) if node is not None else None
        if node is None:
            return False
    return True


def ref_declared_for(version: str,
                     archive_dir: Path | str = deprecations.ARCHIVE) -> bool:
    """`ref_declared` for the ARCHIVED dictionary the instance's version names.

    A version with no archive resolves to False rather than to an error, for the
    reason `roles.contract_for` gives: such an instance is already reported as a
    wall of unknown keys, and a second, quieter failure here would only make the
    first harder to read.
    """
    if not str(version or "").strip():
        return False
    path = deprecations.archive_for(version, archive_dir)
    if not path.is_file():
        return False
    return ref_declared(dictionary.load(path))


def ref_blocks(doc: dict) -> tuple[str, ...]:
    """Every PACK BLOCK name a `cues.tokens[].ref` in this document points at.

    Schema v6.3.8. The block has to be INLINED in the compiled artifact or core
    resolves the ref against a pack that does not carry it — a cue that matches
    nothing, scores nothing, and reads in the bundle exactly like a cue that
    works. That is BUG-385's defect arriving through the cue block, so the
    include set is DERIVED from the declaration rather than remembered, exactly
    as `pack_blocks.contract_declared_blocks` derives the self-reference
    contract's residue class.

    The LEAF of the URI is the block name, which is the same reading
    `pack_blocks.contract_declared_blocks` takes of a residue path and the same
    one `pack_blocks.pack_block_values` takes of a block: the artifact is FLAT,
    so a section is how the PACK is laid out and never part of a block's name.
    """
    out: set[str] = set()
    for _rel, block in blocks(doc):
        if not isinstance(block, dict):
            continue
        for record in block.get("tokens") or ():
            if not isinstance(record, dict):
                continue
            ref = record.get("ref")
            if not isinstance(ref, str) or not ref.strip():
                continue
            leaf = ref.strip().rsplit("/", 1)[-1].strip()
            if leaf:
                out.add(leaf)
    return tuple(sorted(out))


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

def check_block(block: object, *, declared: bool = True,
                ref_declared_: bool = True) -> list[Problem]:
    """Every problem with ONE `cues:` block, in the order an author reads them.

    `declared=False` means the instance's own schema version does not define the
    slot — the BUG-333 rule applied forwards, exactly as `bind.check_entry_at`
    applies it. Reported first and alone: an undeclared key's contents are not
    the author's problem yet.
    """
    if block is None:
        return []
    if not declared:
        return [Problem(
            ERROR,
            f"`cues` is NEW IN v{SINCE}; this instance declares an earlier "
            "version, which does not define the key. An undeclared key must not "
            "travel into a compiled artifact whose version cannot explain it.")]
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
            "decision boundary scores every sentence and claims none of them; "
            "there is no default and this gate will not invent one."))
    elif isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
        out.append(Problem(
            ERROR,
            f"cues.threshold is {_kind_of(threshold)}; it is a number the "
            "sentence's cue sum is compared against with `>=`"))
    elif threshold < 0:
        out.append(Problem(
            ERROR,
            f"cues.threshold is {threshold!r}. A negative threshold is cleared "
            "by a sentence carrying no cue at all, which claims every sentence "
            "in the corpus."))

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
        out.extend(_record(record, i, ref_declared_))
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


def _record(record: object, i: int, ref_declared_: bool = True) -> list[Problem]:
    where = f"cues.tokens[{i}]"
    if not isinstance(record, dict):
        return [Problem(ERROR, f"{where} is {_kind_of(record)}, not a cue record "
                               f"({{{', '.join(RECORD_KEYS)}}})")]
    out: list[Problem] = []
    if "ref" in record and not ref_declared_:
        # THE BUG-333 RULE APPLIED FORWARDS, once more and for the same reason
        # `check_block`'s own `declared` applies it: an undeclared shape must not
        # travel into a compiled artifact whose version cannot explain it. Kept
        # per RECORD rather than per block because the block itself is legal from
        # 6.3.7 and only this spelling inside it is not.
        return [Problem(
            ERROR,
            f"{where} declares `ref`, which is NEW IN v6.3.8; this instance "
            "declares an earlier version, whose cue records are literal tokens "
            "only. An undeclared shape must not travel into a compiled artifact "
            "whose version cannot explain it.")]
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
    names and the pair — the shape kgspin-core ledgers and the shape this
    sprint's demo signal S1 asserts on verbatim. A refusal that named only the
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


def doubly_declared_marks(doc: dict, resolve_tokens) -> list[Problem]:
    """A cue token that is ALSO a token of a trigger-use anchor for that rel.

    CTO RULING 2026-09-12, on the finding this lane raised: THE MARK IS DECLARED
    ONCE. The design of record declared it twice — `trigger: {predicate: offers,
    weight: 1.0}` on the ®/™/℠ anchor entry (§2.1) AND `{token: "®|™", weight:
    1.0}` in the cue vector (§2.2, "the mark, as a cue (same entry as 2.1 via
    ref)"). Two declarations of one cue sum to twice its weight in any consumer
    that has not implemented the distinct-match rule perfectly, and 2.0 against a
    threshold of 1.0 claims every sentence carrying a mark — the spray the block
    replaces, arriving through the block itself. The dictionary's distinct-MATCH
    rule stays as belt; this is the braces.

    WHY REFUSE RATHER THAN DE-DUPLICATE. The compiler cannot know which of the
    two the author meant, and silently dropping one would make the landed
    artifact disagree with the instance somebody read. The author declares it
    once; the gate names the two declarations that collided.

    `resolve_tokens(entry) -> list[str]` IS THE CALLER'S, because the anchor's
    tokens are a pack `{ref: ...}` in practice (`brand_symbols` -> ®, ™, ©) and
    the pack is not in hand here. The compiler holds it; this module holds the
    rule. Same division as everywhere else in this package.

    The cue side is split on `|`, because a cue token is a literal that may spell
    an alternation (`®|™`). That is not a regex parser and does not pretend to
    be: it catches the case the ruling is about and says nothing about any other.
    """
    out: list[Problem] = []
    for where, predicate, _weight in roles_mod.triggers(doc):
        entry = _entry_at(doc, where)
        marks = {str(tok).strip() for tok in (resolve_tokens(entry) or ())
                 if str(tok).strip()}
        if not marks:
            continue
        spec = ((doc.get("relationships") or {}) or {}).get(predicate)
        block = spec.get("cues") if isinstance(spec, dict) else None
        if not isinstance(block, dict):
            continue
        for i, record in enumerate(block.get("tokens") or ()):
            if not isinstance(record, dict):
                continue
            token = str(record.get("token") or "")
            alternatives = {a.strip() for a in token.split("|") if a.strip()}
            shared = sorted(alternatives & marks)
            if not shared:
                continue
            out.append(Problem(
                ERROR,
                f"relationships.{predicate}.cues.tokens[{i}] declares "
                f"{token!r}, which is ALSO a token of the trigger-use anchor at "
                f"{where} ({', '.join(shared)}). THE MARK IS DECLARED ONCE (CTO "
                "2026-09-12): the anchor's `trigger.weight` IS the mark's cue. "
                "Two declarations of one cue sum to twice its weight in any "
                "consumer that has not implemented the distinct-match rule "
                "perfectly, and which one the author meant is not something a "
                "compiler may guess. Remove the cue record, or drop the "
                "`trigger` role from the anchor."))
    return out


def _entry_at(doc: dict, dotted: str) -> object:
    """The node at a dotted path, list indices included. `None` if it is not there."""
    node: object = doc
    for part in str(dotted).split("."):
        if isinstance(node, dict):
            node = node.get(part)
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            return None
    return node


def formation_warnings(doc: dict) -> list[Problem]:
    """The v6.3.7 formation findings that are warnings rather than refusals.

    `possessive_is_rel_marker: true` with no resolving `subject_coreference`
    (`protagonist`, or from v6.3.10 `any_company`) is the one. The two edits are legitimately orderable — a round may declare
    the marker before it declares what resolves the self-reference — and a
    refusal would make the order mandatory without anyone having ruled that it
    should be. The warning says what the setting currently does.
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


def any_company_without_subject_types(doc: dict) -> list[Problem]:
    """`subject_coreference: any_company` on a predicate with no subject type.

    PRD-121 sect. 3: "the value must name a type in `subject_types`". `any_company`
    admits any possessor typed in the predicate's OWN subject seat; with that seat
    empty it would admit every candidate standing before a possessive. kgspin-core
    refuses the same artifact at load (`NativeBundle.relationship_formation`,
    bc92c15); this is the authoring-time half, so the author hears it from the
    compiler rather than from a worker.
    """
    out: list[Problem] = []
    for rel, spec in sorted(((doc.get("relationships") or {}) or {}).items()):
        if not isinstance(spec, dict):
            continue
        formation = spec.get("formation")
        if not isinstance(formation, dict):
            continue
        if str(formation.get(SUBJECT_COREFERENCE) or "").strip().lower() != ANY_COMPANY:
            continue
        if list(spec.get("subject_types") or ()):
            continue
        out.append(Problem(
            ERROR,
            f"relationships.{rel}.formation.{SUBJECT_COREFERENCE} is "
            f"{ANY_COMPANY!r} and relationships.{rel}.subject_types is empty. "
            f"{ANY_COMPANY!r} ranges over the predicate's own subject types; with "
            "none declared it would seat every candidate before a possessive "
            "(PRD-121). Declare the subject types, or use 'protagonist'."))
    return out


def _schema_version(doc: dict) -> tuple[int, ...]:
    raw = ((doc.get("identity") or {}).get("bundle_schema_version")
           or doc.get("bundle_schema_version") or "")
    parts = []
    for piece in str(raw).split("."):
        if not piece.isdigit():
            return ()
        parts.append(int(piece))
    return tuple(parts)


def names_types(value: object) -> bool:
    """True when a `subject_coreference` value names TYPES rather than a word.

    A list always does. A string does unless it is one of the two words (or a word
    of an earlier version, which the version check refuses by name).
    """
    if isinstance(value, list):
        return bool(value)
    if not isinstance(value, str) or not value.strip():
        return False
    return value.strip().lower() not in COREFERENCE_WORDS + ("any", ANY_COMPANY)


def ontology_tiers(doc: dict) -> tuple[dict[str, list[str]], set[str]]:
    """(children_by_parent, every domain type) — the compiler's own derivation.

    Computed exactly as `compile_v63` builds `ontology.children_by_parent` (a child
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
    resolves as the PARENT: the CEO's proof case ("advises ... subject_coreference:
    PERSON where PERSON has two children") reads the name that way. The result is a
    SET — never special-cased to one type, because one parent can have several
    children (CEO) — emitted sorted so the artifact's bytes do not depend on how the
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
    """Every unusable `formation.subject_coreference`, by the instance's OWN version.

    BELOW 6.3.11 this is exactly `any_company_without_subject_types`: the frozen
    versions keep the rule they were landed under (BUG-316).

    FROM 6.3.11 (PRD-121 Amendment 1) a value naming types must RESOLVE, and the
    resolved set must be a SUBSET of the predicate's `subject_types` — else REFUSED,
    the same shape as the refusal on an empty `subject_types` it replaces. The
    removed `any_company` is refused by name. kgspin-core refuses the same artifact
    at load (an unknown or empty type list); this is the authoring-time half, and
    the only half that can see a PARENT, because the artifact carries children only.
    """
    if _schema_version(doc) < V6311:
        return any_company_without_subject_types(doc)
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
        if isinstance(value, str) and value.strip().lower() == ANY_COMPANY:
            out.append(Problem(
                ERROR,
                f"{where} is {ANY_COMPANY!r}, which schema 6.3.11 REMOVED "
                "(legacy_key_index.removed_values; PRD-121 Amendment 1). Write the type(s) "
                f"it meant: this predicate's subject_types are {subject_types}."))
            continue
        if not names_types(value):
            continue
        resolved, problems = resolve_coreference_types(value, doc)
        if problems:
            out.append(Problem(ERROR, f"{where} is {value!r}: " + "; ".join(problems) + "."))
            continue
        if not subject_types:
            out.append(Problem(
                ERROR,
                f"{where} names types ({resolved}) and relationships.{rel}.subject_types "
                "is empty. The resolved set must be a subset of the predicate's subject "
                "types (PRD-121 Amendment 1); with none declared it would seat every "
                "candidate before a possessive. Declare the subject types, or use "
                "'protagonist'."))
            continue
        outside = [t for t in resolved if t not in subject_types]
        if outside:
            out.append(Problem(
                ERROR,
                f"{where} is {value!r}, which resolves through "
                f"ontology.children_by_parent to {resolved}; {outside} "
                f"{'is' if len(outside) == 1 else 'are'} not in "
                f"relationships.{rel}.subject_types {subject_types}. The resolved set "
                "must be a subset of the predicate's subject types (PRD-121 Amendment 1). "
                "Name only types this predicate seats, or declare them as subject types."))
    return out


def compiled_subject_coreference(doc: dict, rel: str) -> object:
    """The value the ARTIFACT carries for one predicate's `subject_coreference`.

    From 6.3.11 a value naming types is carried as the resolved, sorted list of
    domain types; core never sees a parent. A word, and every value below 6.3.11,
    is carried as written.
    """
    spec = ((doc.get("relationships") or {}).get(rel) or {})
    value = (spec.get("formation") or {}).get(SUBJECT_COREFERENCE)
    if _schema_version(doc) < V6311 or not names_types(value):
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


#: Schema v6.3.21 — kgspin-core's formation-landing flags (sprint-landing-companion-br6-flags-
#: br5-category-heads-20260925; core CONSUMER-MEMO 2026-09-25). Each maps to the value shape core
#: validates at LOAD: a bool for the three STRUCTURAL arms; a bare integer (never a bool) with a
#: floor for the two TUNABLE magnitudes. Below 6.3.21 `later_slots` has already refused the key.
V6321 = (6, 3, 21)
FORMATION_LANDING_BOOLEANS = ("acquirer_clause_licence", "possessor_parent",
                              "structural_token_endpoint")
FORMATION_LANDING_INTEGERS = {"subject_clause_gap_tokens": 0,
                              "structural_token_min_lower_occurrences": 1}


def formation_landing_problems(doc: dict) -> list[Problem]:
    """Every v6.3.21 formation-landing value core would refuse at load.

    The authoring-time half of core's load check: `true`/`false` for the three arms; an
    integer (a YAML bool is not one) at or above its floor for the two magnitudes — `>= 0`
    for K2's gap, `>= 1` for S1's floor (core refuses 0). Only for an instance at 6.3.21 or
    above; the version gate below it is `later_slots`'."""
    if _schema_version(doc) < V6321:
        return []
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
