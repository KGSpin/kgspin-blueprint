#!/usr/bin/env python3
"""WHICH linguistic-pack blocks the compiled artifact must carry, and why.

The blueprint half of the silent-missing-block fix. An earlier change made the artifact self-contained: the
pack is an INCLUDE, not a pointer. What that change left hard-coded was the include
LIST — a two-name tuple derived from one read-site audit on 2026-09-05. It has
been stale ever since core landed `clean_candidates` (SPEC F4): two of the five
surface sieves compare a candidate against a LANGUAGE list, core is forbidden
from carrying one, and the artifact carried neither. Every run record of that period says
so in as many words — `zero_determiner needs the linguistic pack's
'determiners' block and the artifact carries none`.

So the set is DERIVED, from two sources with two different shapes of authority:

DIRECT READERS (`DIRECT_READ_BLOCKS`)
    Blocks core reads through a named accessor on `NativeBundle` rather than
    through a declaration — `protected_abbreviations` (abbreviations +
    honorifics) and `multi_dot_abbreviations` (abbreviations). There is nothing
    to read these from: they are properties in core's source, not entries in a
    contract, so they stay an audited constant here and
    `tests/test_declared_pack_blocks.py` re-runs the audit against the sibling
    checkout. This is the self-contained-artifact list, unchanged, now correctly named for
    what it is rather than for the whole answer.

DECLARED RULES (the receipt)
    Blocks a core CAPABILITY declares it needs — today, the `clean_candidates`
    sieve roster's `requires_pack_block`. These are read from
    `references/contracts/core-sieve-pack-blocks.json`, which
    `scripts/v63/receive_sieve_blocks.py` takes from core. Not hard-coded here:
    the roster is core's to change, and a copy of it in this file would be a
    second declaration to keep in step — the exact drift the receipt exists to
    prevent.

WHAT HAPPENS WHEN THE PACK DOES NOT CARRY A REQUIRED BLOCK
-----------------------------------------------------------
It REFUSES, as it always has — a pack that omits a block the engine reads is
malformed, and inlining `[]` would move the pack-absent run from load time to
compile time and call it a success.

The one exception is an entry in `PACK_BLOCK_GAPS` below: a block that is
required, is genuinely not in the landed pack, has a FILED BUG, and has a pack
proposal STAGED in the governed channel. That is not a suppression, it is a
ratchet, and it carries the two things a suppression never does — an attribution
and an expiry. `assert_gaps_are_live()` fails the moment the pack gains the
block, so the entry cannot outlive the gap it describes. Same construction as
`scripts/flowast/gate.py:load_baseline` ("an unattributed entry is a
suppression, not a ratchet") and for the same reason.

A gap is VISIBLE at run time and does not degrade silently: core's
`pack_vocabulary` returns `[]` for a block the artifact does not carry, and the
sieve that needed it reports `no_op` NAMING THE BLOCK. "The rule could not run"
and "the rule ran and found nothing" stay different runs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

#: The frozen receipt of core's rule -> block declarations. Written by
#: `scripts/v63/receive_sieve_blocks.py`; read here and nowhere else.
RECEIPT = REPO_ROOT / "references" / "contracts" / "core-sieve-pack-blocks.json"

RECEIPT_F8DD7437 = REPO_ROOT / "references" / "contracts" / "superseded" / "core-sieve-pack-blocks.f8dd7437.json"

#: Blocks core reads through a NAMED ACCESSOR, not through a declaration.
DIRECT_READ_BLOCKS: tuple[str, ...] = ("abbreviations", "honorifics")

#: The pack SECTIONS a block may live in, in lookup order.
#:
#: The artifact is FLAT — core reads `linguistic_pack.vocabulary.<block>` and
#: knows nothing of pack sections — but the pack is not: `abbreviations` and
#: `honorifics` sit under `vocabulary`, while `function_words` sits under
#: `word_classes`, because the pack schema files closed-class grammar facts
#: separately from enumerated vocabularies ("CLOSED-CLASS grammar facts only —
#: lists a grammar book would print").
PACK_SECTIONS: tuple[str, ...] = ("vocabulary", "word_classes", "morphology",
                                  "semantics")


@dataclass(frozen=True)
class PackBlockGap:
    """A required block the landed pack does not carry — attributed, with an expiry."""

    block: str
    #: The filed bug. An entry with no bug is a suppression and is refused.
    bug: str
    #: The governed pack-channel proposal that would close it. Asserted to
    #: EXIST on disk: "staged for ratification" is only a fact if the document
    #: a ratifier would read is actually there.
    proposal: str
    why: str


#: The gap register. EMPTY is the intended steady state.
PACK_BLOCK_GAPS: tuple[PackBlockGap, ...] = (
    PackBlockGap(
        block="determiners",
        bug="BUG-385",
        proposal="docs/reviews/cto-v63-design/review/PACK-PROPOSAL-determiners.md",
        why=(
            "`zero_determiner` declares `requires_pack_block: determiners` and "
            "the landed en-linguistic v6.1.0 pack has no such block in any "
            "section — it is an ORIGINAL gap, not a carry loss: v1 has none "
            "either, and the pack schema's `word_classes` (the section a "
            "closed-class list belongs in) declares only `function_words` and "
            "`anaphora_tokens`. Pack content mutates through the governed "
            "proposal channel and nowhere else (`references/common/"
            "GOVERNANCE-LOG.md`: 'Packs mutate ONLY through the governed "
            "proposal channel'), so a contributor STAGES the proposal "
            "and a maintainer ratifies it. Until then the compile carries every "
            "other required block rather than refusing outright, and "
            "`zero_determiner` reports `no_op` naming `determiners` on every "
            "document — which is core's own designed honest outcome, not a "
            "silent pass."
        ),
    ),
)


class PackBlockError(ValueError):
    """The required-block set could not be resolved. Named, with the reason."""


def load_receipt(path: Path | str | None = None) -> dict:
    """The frozen receipt, or a refusal.

    REFUSES an absent or empty receipt rather than returning `{}`. An empty
    answer here would silently mean "no core rule needs a pack block", every
    declared-vs-emitted assertion downstream would pass over nothing, and the
    gate would report clean on a question it never asked. This repo has shipped
    that failure before — a whole capability test block passing because a
    registry lookup returned `None` at an old pin.
    """
    path = Path(path or RECEIPT)
    if not path.is_file():
        raise PackBlockError(
            f"no rule -> pack-block receipt at {path}. Take one with "
            "`python3 -m scripts.v63.receive_sieve_blocks`. Refusing to "
            "compile against an unstated set: an empty required-block set "
            "reads exactly like 'core declares that no rule needs a block'.")
    return validate_receipt(json.loads(path.read_text(encoding="utf-8")), where=str(path))


def validate_receipt(doc: dict, *, where: str = "the receipt") -> dict:
    """Refuse a receipt with an empty roster, WHEREVER it came from.

    Applied to a receipt handed in directly as well as to one read off disk.
    That is not belt-and-braces: `compile_instance(pack_receipt=...)` exists so
    a test can plant a roster, and a planted `{"sieves": {}}` that sailed
    through would make the compile require nothing and every assertion
    downstream pass over nothing — the vacuous check this module's own
    docstring is about. Found by the negative control for this function.
    """
    if not isinstance(doc.get("sieves"), dict) or not doc["sieves"]:
        raise PackBlockError(
            f"{where} declares no sieves. A receipt with an empty roster is "
            "not an answer: it reads as 'no core rule needs a pack block', "
            "which is a claim — see `receive_sieve_blocks.from_export`.")
    return doc


def _version(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in str(v).split(".") if x.isdigit())


def gated_out(doc: dict, block: str, bundle_schema_version: str | None) -> bool:
    """A received block with a `min_schema` is required only of a compile at or above it.
    No version given (every caller below 6.3.44) means "below every minimum", so the gated block is never asked
    of an older compile."""
    ms = (doc.get("min_schema") or {}).get(block)
    return bool(ms) and (bundle_schema_version is None or _version(bundle_schema_version) < _version(ms))


def declared_rule_blocks(receipt: dict | None = None,
                         bundle_schema_version: str | None = None) -> dict[str, str]:
    """`{block: the rule that declares it}`, from the receipt.

    The rule name is carried, not discarded, so a refusal can say WHICH core
    rule goes dark rather than only which block is missing. A reader who is told
    "`determiners` is absent" has to go and find out what that costs; one told
    "`zero_determiner` cannot run" already knows.
    """
    doc = validate_receipt(receipt) if receipt is not None else load_receipt()
    out: dict[str, str] = {}
    for rule, block in sorted(doc["sieves"].items()):
        if block:
            out.setdefault(str(block), str(rule))
    # CORE'S OWN AGGREGATE, which covers roster kinds the sieve map does not.
    # Added 2026-09-12 after the sieve-only reader gave a FALSE ALL-CLEAR: core
    # declared `requires_pack_block: list_delimiters` on a MechanismSpec, and
    # `--check` reported "roster unchanged" because it was looking at the wrong
    # roster. The aggregate says WHAT core requires; the sieve map above says
    # WHY, and keeps saying it for the rules it covers — so a block the sieve map
    # explains keeps its rule name and one only the aggregate knows gets an
    # honest, less specific attribution rather than a guess.
    for block in doc.get("required_pack_blocks") or ():
        out.setdefault(str(block),
                       "a kgspin-core rule (declared in core's "
                       "`required_pack_blocks` aggregate; the sieve roster does "
                       "not name it, so it is a mechanism or another roster kind)")
    return {b: r for b, r in out.items() if not gated_out(doc, b, bundle_schema_version)}


def contract_declared_blocks() -> dict[str, str]:
    """`{block: the contract that declares it}` — THE THIRD AUTHORITY.

    NEW 2026-09-12, and it closes the silent-missing-block defect one door over. The other two
    authorities are both about kgspin-core: what core's accessors read, and what
    core's capabilities declare. But blueprint has a rule of its own that needs a
    block IN THE ARTIFACT — `references/contracts/self-reference-shape.yaml`
    declares the residue class its qualifier is written against, with an
    `inlined_as: linguistic_pack.vocabulary.<block>` saying in as many words
    where it expects to find it.

    Until 2026-09-12 that class was `function_words`, which a CORE rule
    (`sentence_initial_function_word`) also requires — so the block was in the
    bytes for a reason that had nothing to do with the contract that needed it.
    The moment a ruling moved the residue class to
    `definite_determiners`, nothing required it, the artifact would have carried
    no residue vocabulary at all, and core's matcher would have qualified NOTHING
    — silently, because an empty block and an absent block read the same to a
    matcher built from one.

    That is exactly the silent-missing-block failure ("a missing
    block degrades silently to an engine running with no abbreviations"), so the
    fix is the same shape: DERIVE the requirement from the declaration rather
    than remember it. Nothing here names a block.
    """
    from . import selfref as _selfref

    out: dict[str, str] = {}
    try:
        contract = _selfref.contract()
    except Exception:            # pragma: no cover - the contract has its own gate
        return out
    for path in contract.residue_pack_paths:
        block = str(path).rsplit("/", 1)[-1].strip()
        if block:
            out.setdefault(block, "the self-reference contract's residue class")
    return out


def required_blocks(receipt: dict | None = None,
                    instance_blocks: tuple[str, ...] = (),
                    bundle_schema_version: str | None = None) -> tuple[str, ...]:
    """Every pack block the compiled artifact must carry, sorted.

    The union of FOUR authorities: blocks core reads through a named accessor,
    blocks a core capability DECLARES it needs, blocks a BLUEPRINT CONTRACT
    declares it is written against, and blocks THIS INSTANCE points a `ref` at.
    See `contract_declared_blocks` for why the third exists and what its absence
    cost.

    THE FOURTH IS PER-INSTANCE and so it is a parameter rather than another
    module-level derivation (schema v6.3.8). A `cues.tokens[]` record may name a
    pack list instead of a literal — which is where the retracted `trigger`
    role's ®/™/℠ moves to — and core resolves that `ref` against the pack
    INLINED IN THE ARTIFACT. A cue pointing at a block the artifact does not
    carry resolves to nothing, scores nothing, and reads in the bundle exactly
    like a cue that works: the silent-missing-block defect arriving through the cue block.
    The other three authorities are facts about core and about this repo's
    contracts and are the same for every instance; this one is a fact about the
    document being compiled, and a function that went looking for the document
    would be the layering violation this package spends its comments avoiding.
    """
    doc = validate_receipt(receipt) if receipt is not None else load_receipt()
    return tuple(sorted(set(DIRECT_READ_BLOCKS)
                        | set(declared_rule_blocks(doc, bundle_schema_version))
                        | set(contract_declared_blocks())
                        | {str(b) for b in instance_blocks if str(b).strip()}))


def gap_for(block: str) -> PackBlockGap | None:
    """The attributed gap entry for `block`, or None."""
    return next((g for g in PACK_BLOCK_GAPS if g.block == block), None)


BLOCK_ATTRIBUTE_KEYS: frozenset[str] = frozenset({"adjacency_requires"})


def pack_block_attributes(pack_doc: dict) -> dict[str, dict[str, object]]:
    """`{block: {attribute: value}}` for every block, in any section, carrying one.

    Keyed by BLOCK NAME, as core addresses a block (`pack_vocabulary(name)`); a block name
    is unique across the pack's sections. Empty when no block carries an attribute —
    every release before 6.3.2."""
    out: dict[str, dict[str, object]] = {}
    for section in PACK_SECTIONS:
        body = pack_doc.get(section)
        if not isinstance(body, dict):
            continue
        for name, block in body.items():
            if not isinstance(block, dict):
                continue
            attrs = {k: block[k] for k in sorted(BLOCK_ATTRIBUTE_KEYS) if k in block}
            if attrs:
                if name in out:
                    raise PackBlockError(f"block {name!r} carries attributes in two sections")
                out[str(name)] = attrs
    return dict(sorted(out.items()))


def pack_block_values(pack_doc: dict, name: str) -> list[str]:
    """One pack block, read the way core reads it, from whichever section holds it.

    A block may be `{values: [...]}` or a bare list, and a blank entry is not a
    token — so what comes back is exactly what the walk used to hand the engine.
    Beyond that there is NO normalisation: `"Ph.D"` stays `"Ph.D"`, and the dots
    and case core strips for its own frozensets are stripped by core.
    """
    for section in PACK_SECTIONS:
        block = (pack_doc.get(section) or {}).get(name)
        if block is None:
            continue
        values = block.get("values") if isinstance(block, dict) else block
        tokens = [str(v) for v in (values or ()) if str(v).strip()]
        if tokens:
            return sorted(tokens)
    return []


def assert_gaps_are_live(pack_doc: dict, receipt: dict | None = None) -> None:
    """A gap entry must be ATTRIBUTED, REQUIRED, and STILL A GAP.

    The expiry half of the ratchet. Three ways an entry is refused:

    * no `bug` — an unattributed entry is a suppression;
    * the block is not required by anything — an entry for a block no rule and
      no accessor asks for describes nothing;
    * the pack now CARRIES the block — the gap closed and the entry outlived
      it, which is how a ratchet quietly becomes a permanent exemption.
    """
    required = set(required_blocks(receipt))
    problems: list[str] = []
    for gap in PACK_BLOCK_GAPS:
        if not gap.bug.strip():
            problems.append(
                f"{gap.block}: no filed bug. An unattributed gap entry is a "
                "suppression, not a ratchet.")
        if gap.block not in required:
            problems.append(
                f"{gap.block}: nothing requires this block — neither a direct "
                "reader nor a declared rule. Remove the entry.")
        if pack_block_values(pack_doc, gap.block):
            problems.append(
                f"{gap.block}: the landed pack now CARRIES this block, so the "
                f"gap {gap.bug} is closed. Remove the entry — the compile will "
                "inline the block on the next run.")
    if problems:
        raise PackBlockError(
            "the pack-block gap register is stale:\n  " + "\n  ".join(problems))


def resolve(pack_doc: dict, receipt: dict | None = None,
            *, archived_release: str = "", instance_blocks: tuple[str, ...] = ()
            ) -> tuple[dict[str, list[str]], tuple[PackBlockGap, ...], tuple[str, ...]]:
    """`({block: tokens}, gaps, notices)` — the include, and what it could not include.

    Raises `PackBlockError` for a required block the LATEST pack does not carry
    and the gap register does not name.

    `archived_release` NAMES AN EARLIER RELEASE and changes the refusal into a
    NOTICE, and it is the one softening in this module. The reason is not
    convenience:

        A frozen instance pins a frozen pack release and compiling it is
        REPRODUCING HISTORY. A block ratified after that release did not exist
        when the artifact was made, and demanding it of a release that predates
        it is asking history to have known about a rule written later — which is
        the retroactive-requirement defect, pointed at a pack instead of a schema.

    Measured on the day the archive landed (CTO ruling 2026-09-12): the
    self-reference contract's residue class became `definite_determiners`,
    ratified into pack 6.2.0, and every instance pinning 6.1.0 was then asked for
    a block its own release could not have. The refusal was correct about the
    LATEST pack and meaningless about the archived one.

    IT SOFTENS NOTHING ABOUT WHAT SHIPS. `archived_release` is empty for the
    latest pointer, which is the pack every new emission compiles against, so the
    gate that governs the future is untouched. And the notice is LOUD — it names
    the release and the block, so "this artifact carries fewer blocks than
    today's" is a sentence in the run rather than a difference somebody finds in
    a diff.
    """
    doc = validate_receipt(receipt) if receipt is not None else load_receipt()
    assert_gaps_are_live(pack_doc, doc)
    rules = declared_rule_blocks(doc)
    contract_askers = contract_declared_blocks()

    included: dict[str, list[str]] = {}
    gaps: list[PackBlockGap] = []
    notices: list[str] = []
    asked_by_instance = {str(b) for b in instance_blocks if str(b).strip()}
    for name in required_blocks(doc, tuple(sorted(asked_by_instance))):
        tokens = pack_block_values(pack_doc, name)
        if tokens:
            included[name] = tokens
            continue
        asker = (rules.get(name) or contract_askers.get(name)
                 or ("a `cues.tokens[].ref` in this instance"
                     if name in asked_by_instance else None)
                 or "core's native-bundle accessors")
        # EXCUSED ONLY IF THE RELEASE CANNOT CARRY IT: a registered gap is a gap
        # on every release, and a block this release HAS and the pack_doc lacks
        # is a malformed pack, not history.
        if archived_release and gap_for(name) is None:
            notices.append(
                f"pack block {name!r} is absent from the ARCHIVED release "
                f"{archived_release} this instance pins, and is required by "
                f"{asker} today. A release that predates a requirement cannot "
                "satisfy it; this artifact is the one that release produces, "
                "which is what reproducing a frozen record means.")
            continue
        gap = gap_for(name)
        if gap is None:
            raise PackBlockError(
                f"the linguistic pack carries no tokens for vocabulary block "
                f"{name!r}, which {asker} reads at run time. A compiled "
                "artifact that inlined an empty block would run pack-absent "
                "and say nothing — the exact failure this check refuses. Fix "
                "the pack through the governed proposal channel, or register "
                "an ATTRIBUTED gap in `scripts/v63/pack_blocks.PACK_BLOCK_GAPS` "
                "with the filed bug and the staged proposal.")
        gaps.append(gap)
    return included, tuple(gaps), tuple(notices)
