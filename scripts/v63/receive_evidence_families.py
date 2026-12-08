#!/usr/bin/env python3
"""RECEIVE core's EVIDENCE-FAMILY roster into a frozen receipt.

sprint-offers-rca-round-20260912 §2. kgspin-core produces evidence under a set of
named FAMILIES, and `ontology.<parent>.<T>.evidence_weights.<family>` is the only
place a weight for one can live — core holds no number of its own. Until this
sprint the two sides agreed about that set by habit: an artifact that omitted a
family did not fail, it produced a family whose weight nobody had declared, and
the engine refused the marker at the read site. `span_claim` is the measured
instance — no artifact ever declared `evidence_weights.<T>.span_claim`, so 261
claimed sentences across GOOGL/MSFT/AMZN/GS typed nothing and the run looked like
a model that had not fired rather than like a contract nobody had written down.

So the roster is a RECEIPT, and the fail-closed moves to compile time: an
instance that omits a family this receipt names is REFUSED, by name.

WHY A RECEIPT AND NOT A LIVE READ. The compile must be HERMETIC. If
`compile_v63` reached into the sibling `kgspin-core` checkout for this list, a
neighbour's uncommitted edit would change what this repo compiles and blueprint
would go red — or, worse, green — on bytes nobody in this repo measured. That is
BUG-048 exactly, and the standing ruling on it is "attribute, never regenerate to
green". So the sibling is read HERE, by a generator a human runs, and what the
compile reads is the checked-in JSON this writes. Same split as
`references/contracts/core-sieve-pack-blocks.json` and
`docs/architecture/flowast/core.lock`, and this module is deliberately shaped
like the first of those.

WHERE THE DECLARATION COMES FROM. Core publishes it: `docs/contracts/
core-evidence-families.json`, generated on core's side by
`scripts/spec/export_evidence_families.py --write` from the authority module
`src/kgspin_core/capabilities/evidence_families.py`. There is no fallback and
deliberately so — `receive_sieve_blocks` needed one because core's published
contract did not yet carry its roster, and the AMENDMENT-1 ruling on this sprint
is that a contract this repo SYNTHESISES is not a contract ("no contract
synthesis", BLOCKER-2). If core's file is absent this refuses and says so.

Usage:

    python3 -m scripts.v63.receive_evidence_families            # take the receipt
    python3 -m scripts.v63.receive_evidence_families --check    # exit 1 if the ROSTER moved

`--check` is not a byte comparison, for the reason `receive_sieve_blocks`'s is
not: the receipt also carries cross-repo provenance (core's HEAD sha, the digest
of core's export) that moves whenever the sibling commits, without changing what
this repo compiles or refuses. Only a moved ROSTER is an error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

#: The sibling checkout. Parameterised for the same reason
#: `receive_sieve_blocks.DEFAULT_CORE` is: a CI image that lays the sibling out
#: elsewhere sets the flag rather than patching a constant.
DEFAULT_CORE = REPO_ROOT.parent / "kgspin-core"

#: Core's published contract, relative to the core checkout.
EXPORT_REL = "docs/contracts/core-evidence-families.json"

#: Where the frozen receipt lands in THIS repo. Read by `compile_v63` and by
#: `scripts/bootstrap_domain_v0.py`, and by nothing else.
RECEIPT = REPO_ROOT / "references" / "contracts" / "core-evidence-families.json"

#: The REL-EVIDENCE SOURCE keys this repo depends on (T0).
#: Transcribed rather than copied wholesale
#: for the reason `FAMILY_KEYS` is: a field core adds does not silently become
#: something this repo claims to honour.
#:
#: A SOURCE IS NOT A FAMILY and the two rosters are deliberately separate. A
#: FAMILY votes on a candidate's TYPE and its weight lives at
#: `ontology.<parent>.<T>.evidence_weights.<family>`. A SOURCE is how an EDGE
#: came to exist — a model proposed it, a cue block claimed it, an anchor bound
#: it — and its floor lives at `relationships.<p>.confidence_floor.<source>`.
#: They overlap in one name (`anchor`) and in nothing else, which is exactly the
#: situation in which two rosters under one key would let a reader answer the
#: wrong question and get an answer.
#:
#:   name                the source id. It is the `confidence_floor` cell key.
#:   confidence_meaning  WHAT the number on an edge of this source IS. The whole
#:                       reason the floor is keyed at all: a GLiREL probability
#:                       and a cue-sum ratio are not commensurable, so one floor
#:                       over both is a floor that means two things.
#:   floor_key           core's own spelling of the cell it reads, carried so the
#:                       two repos cannot disagree about the path by paraphrase.
#:   produced_by         the sites in core that emit an edge of this source.
#:                       Provenance for a reader, read by nothing here.
REL_SOURCE_KEYS = ("name", "description", "confidence_meaning", "floor_key",
                   "produced_by")

#: The per-family keys this repo depends on, and what each one decides here.
#: Transcribed rather than copied wholesale so that a field core adds does not
#: silently become something this repo claims to honour.
#:
#:   name           the family. It is the `evidence_weights` cell key.
#:   scored         does the producer attach a score of its own. Decides whether
#:                  the pack's `detector_families.<f>.normalization` is emitted
#: (2026-09-12: for UNSCORED detectors only).
#:   emits_marker   does the family put a typing marker on a candidate. FALSE
#:                  means the cell is a carried CONFIDENCE and the family must
#: NOT be counted by the quorum (2026-09-12).
#:   sign           positive | positive+veto. `anchor` is the only veto family
#:                  and it carries no separate negative cell.
#:   detector       is it one of the model detectors the pack block governs.
FAMILY_KEYS = ("name", "scored", "emits_marker", "sign", "detector",
               "read_site", "weight_key", "description", "surface")

AGENTIC_SURFACE = "AGENTIC"


class ReceiveError(ValueError):
    """The receipt cannot be taken. Named, with what is missing."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_sha(repo: Path) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):       # pragma: no cover
        return None
    return out.stdout.strip() or None if out.returncode == 0 else None


def _dirty(repo: Path, rel: str) -> bool | None:
    """Does the sibling have UNCOMMITTED changes to the file being read?

    Recorded rather than refused: a receipt taken while core's sprint is running
    is legitimate and normal, and what a reader needs is to KNOW that the bytes
    came from a working tree rather than from a commit.
    """
    try:
        out = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--", rel],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):       # pragma: no cover
        return None
    return bool(out.stdout.strip()) if out.returncode == 0 else None


def families_from_export(doc: dict) -> list[dict]:
    """The family roster, normalised to `FAMILY_KEYS`, or a refusal.

    REFUSES an empty roster rather than reporting it: an empty family list would
    make the compile-time completeness refusal vacuous, which is the exact shape
    of "a gate that measures nothing and reports clean" this repo keeps paying
    for.
    """
    raw = doc.get("families")
    if not isinstance(raw, list) or not raw:
        raise ReceiveError(
            f"core's export carries no `families` list. An empty roster must "
            "never be written as an answer: every completeness refusal that "
            "reads it would pass measuring nothing.")
    out: list[dict] = []
    seen: set[str] = set()
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise ReceiveError(f"families[{i}] is {type(entry).__name__}, not a record")
        name = str(entry.get("name") or "").strip()
        if not name:
            raise ReceiveError(f"families[{i}] declares no `name`")
        if name in seen:
            raise ReceiveError(f"families declares {name!r} twice")
        seen.add(name)
        for key in ("scored", "emits_marker"):
            if not isinstance(entry.get(key), bool):
                raise ReceiveError(
                    f"family {name!r} declares `{key}: {entry.get(key)!r}`, which is "
                    "not a boolean. This repo decides what to emit from it, so a "
                    "missing flag is not a default — it is an unanswerable question.")
        record = {key: entry.get(key) for key in FAMILY_KEYS}
        record["description"] = " ".join(str(record.get("description") or "").split())
        out.append(record)
    return sorted(out, key=lambda r: str(r["name"]))


def bootstrap_families_from_export(doc: dict, families: list[dict]) -> list[str] | None:
    """Core's BOOTSTRAP set: the families a bootstrap emits and a compile requires.

    sprint-lorem-v7-validator-bootstrap-families-20260915. Until core 48cf21c the
    two sets were one — every family in the roster was required on every type —
    and `agentic` was carried as a cell nothing tunes. Core now marks it
    `surface: AGENTIC` and publishes `bootstrap_families` WITHOUT it (CEO
    2026-09-14 18:45).

    `None` WHEN ABSENT, and the reader (`bootstrap_family_names`) takes absence
    as the pre-surface contract, under which the bootstrap set WAS the roster.
    That is reading an older contract as it was written, not synthesising a new
    one: the list is never computed from `surface` here.

    REFUSED, by name: an explicitly empty list (every completeness check would
    pass measuring nothing), a duplicate, a name the roster does not carry, and a
    name whose family core marks AGENTIC — the export contradicting itself.
    """
    if "bootstrap_families" not in doc:
        return None
    raw = doc.get("bootstrap_families")
    if not isinstance(raw, list):
        raise ReceiveError(
            f"core's export declares `bootstrap_families` as "
            f"{type(raw).__name__}, not a list")
    if not raw:
        raise ReceiveError(
            "core's export declares an EMPTY `bootstrap_families` list. An empty "
            "bootstrap set must never be written as an answer: the compile's "
            "completeness refusal would require nothing and pass on every "
            "instance measuring nothing.")
    by_name = {str(f["name"]): f for f in families}
    out: list[str] = []
    for i, entry in enumerate(raw):
        name = str(entry or "").strip()
        if not name:
            raise ReceiveError(f"bootstrap_families[{i}] is empty")
        if name in out:
            raise ReceiveError(f"bootstrap_families declares {name!r} twice")
        if name not in by_name:
            raise ReceiveError(
                f"bootstrap_families names {name!r}, which `families` does not "
                "declare. A bootstrap cannot emit a weight for a family the roster "
                "does not describe.")
        if by_name[name].get("surface") == AGENTIC_SURFACE:
            raise ReceiveError(
                f"bootstrap_families names {name!r}, and `families` marks it "
                f"`surface: {AGENTIC_SURFACE}`. Core's contract is that an AGENTIC "
                "family is NOT emitted by the bootstrap, so the export contradicts "
                "itself and this repo will not pick a reading.")
        out.append(name)
    return sorted(out)


def relationship_sources_from_export(doc: dict) -> list[dict] | None:
    """Core's REL-EVIDENCE SOURCE roster, normalised, or `None` when absent.

    `None` AND NOT `[]`, and the distinction is the whole contract. An absent
    key means core has not exported the roster yet (T0 of
    sprint-agreement-quorum-20260912): this repo then cannot check a floor MAP
    against anything, so `compile_v63` refuses one and names the command that
    takes the receipt. An EMPTY LIST would be a roster core published saying
    "there are no sources", which is not a thing that can be true of an engine
    that forms edges — and every check reading it would pass measuring nothing.
    So an explicitly empty list is REFUSED and an absent key is carried forward
    as absence, which is the same rule `families_from_export` applies with the
    one difference that a family roster is not optional.

    NO SYNTHESIS, BY RULING (AMENDMENT-1 BLOCKER-2 of the RCA round, carried into
    this sprint as MAJOR-2): the ids are core's. If core exports names other than
    the three this sprint expects, these are the ones that land and the dev-report
    says so — a rename here would be this repo deciding what core produces.
    """
    if "relationship_sources" not in doc:
        return None
    raw = doc.get("relationship_sources")
    if not isinstance(raw, list):
        raise ReceiveError(
            f"core's export declares `relationship_sources` as "
            f"{type(raw).__name__}, not a list")
    if not raw:
        raise ReceiveError(
            "core's export declares an EMPTY `relationship_sources` list. An "
            "empty roster must never be written as an answer: the floor-map "
            "check that reads it would admit every cell name measuring nothing. "
            "An engine that forms edges has at least one way of forming them.")
    out: list[dict] = []
    seen: set[str] = set()
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise ReceiveError(
                f"relationship_sources[{i}] is {type(entry).__name__}, "
                "not a record")
        name = str(entry.get("name") or "").strip()
        if not name:
            raise ReceiveError(f"relationship_sources[{i}] declares no `name`")
        if name in seen:
            raise ReceiveError(f"relationship_sources declares {name!r} twice")
        seen.add(name)
        # THE MEANING IS REQUIRED, and it is the one field this repo will not
        # accept a silence for. The defect the whole key is a remedy for is that
        # a GLiREL probability and a cue-sum ratio shared one floor; a source
        # that arrives without saying what its number IS puts the next author
        # back in the position of guessing whether two floors are comparable.
        if not str(entry.get("confidence_meaning") or "").strip():
            raise ReceiveError(
                f"relationship_source {name!r} declares no `confidence_meaning`. "
                "The floor is keyed BY SOURCE precisely because the numbers are "
                "not commensurable, so a source that does not say what its "
                "number means is a cell nobody can choose a value for.")
        record = {key: entry.get(key) for key in REL_SOURCE_KEYS}
        for key in ("description", "confidence_meaning"):
            record[key] = " ".join(str(record.get(key) or "").split())
        out.append(record)
    return sorted(out, key=lambda r: str(r["name"]))


def build(core: Path) -> dict:
    core = Path(core)
    if not core.is_dir():
        raise ReceiveError(f"no kgspin-core checkout at {core}")
    export_path = core / EXPORT_REL
    if not export_path.is_file():
        raise ReceiveError(
            f"core publishes no {EXPORT_REL}. There is NO FALLBACK here: a "
            "family roster this repo synthesised would be a contract core never "
            "agreed to, and the whole point of the receipt is that both sides "
            "read one list.")
    export_bytes = export_path.read_bytes()
    try:
        doc = json.loads(export_bytes.decode("utf-8"))
    except ValueError as exc:
        raise ReceiveError(f"{EXPORT_REL} does not parse: {exc}") from exc

    families = families_from_export(doc)
    bootstrap = bootstrap_families_from_export(doc, families)
    rel_sources = relationship_sources_from_export(doc)
    detectors = doc.get("detector_families")
    if not isinstance(detectors, list):
        detectors = [f["name"] for f in families if f.get("detector")]

    receipt_doc = {
        "_what": (
            "RECEIPT — kgspin-core's EVIDENCE-FAMILY roster, frozen into this repo "
            "so the compile is hermetic. GENERATED by `python3 -m "
            "scripts.v63.receive_evidence_families`; do not hand-edit — a "
            "hand-edited receipt is a completeness gate reporting on a roster "
            "nobody in either repo declared."
        ),
        "_why_not_read_live": (
            "Reaching into the sibling checkout at compile time would let a "
            "neighbour's uncommitted edit decide what this repo refuses "
            "(BUG-048). The sibling is read by this generator; the compile reads "
            "only the bytes below."
        ),
        "_contract": " ".join(str(doc.get("_contract") or "").split()) or None,
        "source": "core evidence-families export",
        "source_path": EXPORT_REL,
        "source_sha256": _sha256(export_bytes),
        "source_dirty_at_receipt": _dirty(core, EXPORT_REL),
        "core_sha": _git_sha(core),
        "core_authority": doc.get("_authority"),
        "core_generator": doc.get("_generated_by"),
        "export_schema_version": doc.get("schema_version"),
        "detector_families": sorted(str(d) for d in detectors),
        "renamed": doc.get("renamed") or {},
        "families": families,
    }
    # ABSENT rather than defaulted, for the reason `relationship_sources` is: the
    # reader knows what an absent key meant under the older contract, and a key
    # this generator filled in would be a list core never published.
    if bootstrap is not None:
        receipt_doc["bootstrap_families"] = bootstrap
    # ABSENT rather than empty on an export that carries no roster. A key present
    # with an empty body would tell every reader that core forms edges by no
    # means at all, and the floor-map check that read it would admit any cell
    # name — the "gate reporting clean on nothing" shape this repo keeps paying
    # for. The absence is what `compile_v63` keys its refusal on, and the
    # refusal names this command.
    if rel_sources is not None:
        receipt_doc["_relationship_sources_contract"] = " ".join(
            str(doc.get("_relationship_sources_contract") or "").split()) or None
        receipt_doc["core_authority_relationship_sources"] = doc.get(
            "_authority_relationship_sources")
        receipt_doc["relationship_sources"] = rel_sources
    return receipt_doc


def relationship_source_names(receipt: dict) -> tuple[str, ...]:
    """Every rel-evidence SOURCE id the receipt declares, sorted.

    `()` when core has not exported the roster — which is NOT "no source names
    are legal". It is "this repo cannot say", and the caller owes a refusal
    rather than a pass; `compile_v63._refuse_bad_relationship_floors` is the one
    that owes it. Kept apart from `family_names` for the reason the two rosters
    are kept apart in the receipt: they answer different questions and share one
    name.
    """
    return tuple(str(s.get("name")) for s in (receipt.get("relationship_sources") or ())
                 if isinstance(s, dict) and s.get("name"))


def family_names(receipt: dict) -> tuple[str, ...]:
    """Every family name the receipt declares, sorted — what core can produce or
    read a weight for. NOT the completeness set since core 48cf21c: that is
    `bootstrap_family_names`."""
    return tuple(str(f.get("name")) for f in (receipt.get("families") or ())
                 if isinstance(f, dict) and f.get("name"))


def bootstrap_family_names(receipt: dict) -> tuple[str, ...]:
    """The families a bootstrap EMITS and a v6.3.8+ compile REQUIRES, sorted.

    The receipt's `bootstrap_families` when it carries one. A receipt taken
    before core published that key carries none, and under the contract it was
    taken against every family was required — so absence reads as the whole
    roster. An AGENTIC family is therefore optional only on a receipt that says
    so, and a test can hold the older reading fixed by dropping the key.
    """
    if "bootstrap_families" in receipt:
        return tuple(sorted(str(n) for n in (receipt.get("bootstrap_families") or ())))
    return family_names(receipt)


def load(path: Path | str = RECEIPT) -> dict:
    """The frozen receipt, or `{}` when it has never been taken.

    `{}` rather than a raise: a repo that has not taken the receipt is reported
    by the gate that needs it, naming this command, and a second failure mode
    here would only make the first harder to read.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:                                  # pragma: no cover
        return {}
    return doc if isinstance(doc, dict) else {}


def render(receipt: dict) -> str:
    return json.dumps(receipt, indent=2, sort_keys=False, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--core", type=Path, default=DEFAULT_CORE,
                    help="path to the kgspin-core checkout (default: sibling)")
    ap.add_argument("--out", type=Path, default=RECEIPT)
    ap.add_argument("--check", action="store_true",
                    help="exit 1 if core's ROSTER has moved (provenance-only "
                         "drift is reported and exits 0)")
    args = ap.parse_args(argv)

    try:
        fresh = render(build(args.core))
    except ReceiveError as exc:
        print(f"REFUSING to take the receipt: {exc}", file=sys.stderr)
        return 2

    if args.check:
        current_text = args.out.read_text(encoding="utf-8") if args.out.is_file() else ""
        if current_text == fresh:
            print(f"{args.out}: current")
            return 0
        try:
            current_doc = json.loads(current_text)
        except ValueError:
            current_doc = {}
        fresh_doc = json.loads(fresh)
        # THE SOURCE ROSTER IS PART OF THE ROSTER (T0).
        # A moved `relationship_sources` moves
        # what this repo refuses at compile — a floor map's legal cell names —
        # exactly as a moved family list does, so it is drift and not provenance.
        moved_roster = (current_doc.get("families") != fresh_doc.get("families")
                        or current_doc.get("detector_families")
                        != fresh_doc.get("detector_families")
                        or current_doc.get("relationship_sources")
                        != fresh_doc.get("relationship_sources")
                        or current_doc.get("bootstrap_families")
                        != fresh_doc.get("bootstrap_families"))
        if moved_roster:
            print(f"{args.out}: STALE — core's evidence-family roster has MOVED, "
                  "so this repo refuses a different set than core produces. "
                  "Re-run `python3 -m scripts.v63.receive_evidence_families`.",
                  file=sys.stderr)
            return 1
        moved = sorted(k for k in set(current_doc) | set(fresh_doc)
                       if not k.startswith("_")
                       and current_doc.get(k) != fresh_doc.get(k))
        print(f"{args.out}: current (roster unchanged)")
        print(f"  cross-repo provenance has moved since the receipt was taken: "
              f"{', '.join(moved)}. Nothing this repo refuses depends on it; "
              f"re-take the receipt when convenient.")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(fresh, encoding="utf-8")
    doc = json.loads(fresh)
    print(f"wrote {args.out}")
    print(f"  families   {len(doc['families'])}: "
          f"{', '.join(family_names(doc))}")
    print(f"  bootstrap  {len(bootstrap_family_names(doc))}: "
          f"{', '.join(bootstrap_family_names(doc))}"
          + ("" if "bootstrap_families" in doc else
             " (core published no `bootstrap_families`: the whole roster)"))
    print(f"  detectors  {', '.join(doc['detector_families'])}")
    sources = relationship_source_names(doc)
    no_sources = ("NONE — core has not exported `relationship_sources` (T0); a floor MAP will be refused "
                  "at compile and a scalar floor still compiles")
    print(f"  rel sources {len(sources)}: {', '.join(sources) or no_sources}")
    print(f"  core       {doc.get('core_sha')} "
          f"({'DIRTY' if doc.get('source_dirty_at_receipt') else 'clean'} at "
          f"{EXPORT_REL})")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
