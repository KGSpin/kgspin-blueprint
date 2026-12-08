"""THE REGISTERED EMITTERS OF LANDED BUNDLE ARTIFACTS — which generator made which path, and
where the receipt it wrote lives.

`.claude/generated-paths` says, in prose, that `references/bundles/**` changes only through its
generator and names the emitters. This is the same declaration in a form a test can read, for
the two emitters whose outputs are NOT seeds of record and therefore must say, inside the
artifact, who made them (CTO condition C1, sprint-rd-companion-…-20260924, accept note; the
rule is Eng B1 "every artifact through a named generator with a receipt"):

  * `scripts/v63/rd_emit.py`   — the R&D emitter: `compiled/*-rd*` (and `compiled/candidates/*-rd*`,
    where a parked R&D artifact lands — three emitters claim that path, and the artifact's own
    `rd_emitter` stamp resolves it) and `domains/*/*-rd*`.
    It stamps `compile_provenance.rd_emitter` + `rd_receipt_sha256` itself (core's §0 ask).
  * `scripts/v63/migration.py` — the schema-migration emitter: every instance a `VersionStep`
    writes, and the compiled artifacts of those instances that are parked under
    `compiled/candidates/` (measured, NOT promoted). The migration writes an instance, not a
    compiled artifact, so the stamp is carried by `compile_v63 --emitter … --emitter-receipt …`
    into `compile_provenance.emitter` + `emitter_receipt` + `emitter_receipt_sha256`.

  * `scripts/v63/bootstrap_edit.py` — the CONTENT emitter, when its output is PARKED under
    `compiled/candidates/` rather than promoted (sprint-landing-companion-v6320-…-20260924,
    CTO step-1 ruling Q2 option (b): financial-v6.3.20 is the seed core's landing measures
    against and NOT the seed of record, so it waits under `candidates/` beside v6.3.19). Same
    stamp as the migration candidate (`compile_v63 --emitter … --emitter-receipt …`), the
    receipt being the bootstrap-edit receipt the sprint wrote. Promotion out of `candidates/`
    is a re-landing at the seed path, where no emitter claims it (a seed of record).

Two emitters claim `compiled/candidates/*/bundle.json`; a parked artifact is resolved to the
one its OWN `compile_provenance.emitter` names (`emitter_for(path, doc)`), and the stamp check
then holds it to that emitter's receipts. An unstamped candidate resolves to nothing, which
`check` reports as the stamp being absent — a candidate can never be a seed by omission.

A landed artifact matching a registered glob MUST name its emitter and a receipt whose sha256
equals a file on disk matching the emitter's receipt glob (`tests/test_emitter_registration.py`).
The seeds of record (`financial-v6.3.x`, `tech-*`, `lorem-*`) are emitted by `bootstrap_edit`,
`migration` and `reissue` as documented in `.claude/generated-paths` and are pinned by their own
reproducibility tests; they are not stamped, and this registry does not claim them.
"""
from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Emitter:
    name: str                    # the command, exactly as stamped
    module: str                  # the generator's source file
    compiled: tuple[str, ...]    # compiled bundle.json globs it is the sanctioned emitter of
    instances: tuple[str, ...]   # instance globs it emits (landed by land_instance)
    receipts: tuple[str, ...]    # where the receipts it writes are kept
    emitter_key: str             # compile_provenance key naming the emitter
    receipt_key: str             # compile_provenance key carrying the receipt's sha256


RD_EMIT = Emitter(
    name="python -m scripts.v63.rd_emit",
    module="scripts/v63/rd_emit.py",
    # `candidates/*-rd*` is named although fnmatch's `*` already crosses `/`: an R&D artifact the
    # plan parks (financial-v6.3.20-rdf, 2026-09-24) lands there, and a reader should see it here.
    compiled=("references/bundles/compiled/*-rd*/bundle.json",
              "references/bundles/compiled/candidates/*-rd*/bundle.json"),
    instances=("references/bundles/domains/*/*-rd*.yaml",),
    receipts=("docs/sprints/*/rd/rd-emit-receipt-*.md",),
    emitter_key="rd_emitter",
    receipt_key="rd_receipt_sha256",
)

MIGRATION = Emitter(
    name="python -m scripts.v63.migration",
    module="scripts/v63/migration.py",
    compiled=("references/bundles/compiled/candidates/*/bundle.json",),
    instances=("references/bundles/domains/*/*.yaml",),
    receipts=("docs/sprints/*/migration-receipt*.md", "docs/sprints/*/artifacts/migration-receipt*.md"),
    emitter_key="emitter",
    receipt_key="emitter_receipt_sha256",
)

BOOTSTRAP_EDIT = Emitter(
    name="python -m scripts.v63.bootstrap_edit",
    module="scripts/v63/bootstrap_edit.py",
    compiled=("references/bundles/compiled/candidates/*/bundle.json",),
    instances=("references/bundles/domains/*/*.yaml",),
    receipts=("docs/sprints/*/artifacts/bootstrap-edit-receipt-*.md",),
    emitter_key="emitter",
    receipt_key="emitter_receipt_sha256",
)

REGISTERED = (RD_EMIT, MIGRATION, BOOTSTRAP_EDIT)
BY_NAME = {e.name: e for e in REGISTERED}
#: The emitters whose stamp `compile_v63 --emitter` may write (RD_EMIT stamps itself).
STAMPABLE = tuple(e for e in REGISTERED if e is not RD_EMIT)


def _load(compiled_path: Path) -> dict | None:
    import json

    try:
        return json.loads(compiled_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def emitter_for(compiled_path: Path | str, doc: dict | None = None) -> Emitter | None:
    """The registered emitter a landed compiled artifact must name, or None (a seed of record).

    Where more than one registered emitter claims the path (`compiled/candidates/*`), the
    artifact's own `compile_provenance` decides: the emitter it names among the claimants, read
    from `doc` or, when `doc` is None, from the file. A claimed artifact that names none of its
    claimants resolves to the FIRST claimant, so `check` reports the stamp as wrong rather than
    the artifact as a seed — a candidate is never unclaimed."""
    path = Path(compiled_path).resolve()
    rel = str(path.relative_to(REPO))
    hits = [e for e in REGISTERED if any(fnmatch(rel, g) for g in e.compiled)]
    if len(hits) <= 1:
        return hits[0] if hits else None
    if doc is None:
        doc = _load(path)
    named = ((doc or {}).get("compile_provenance") or {})
    for e in hits:
        if named.get(e.emitter_key) == e.name:
            return e
    return hits[0]


def covered_artifacts() -> list[Path]:
    """Every landed compiled artifact some registered emitter claims."""
    root = REPO / "references/bundles/compiled"
    return sorted(p for p in root.rglob("bundle.json") if emitter_for(p) is not None)


def receipt_files(emitter: Emitter) -> list[Path]:
    return sorted({p for g in emitter.receipts for p in REPO.glob(g) if p.is_file()})


def _sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(doc: dict, compiled_path: Path | str) -> list[str]:
    """What is wrong with one landed artifact's emitter stamp; [] when it names its registered
    emitter and a receipt that is a file on disk under that emitter's receipt globs."""
    emitter = emitter_for(compiled_path, doc)
    if emitter is None:
        return []
    prov = doc.get("compile_provenance") or {}
    problems = []
    if prov.get(emitter.emitter_key) != emitter.name:
        claimants = [e.name for e in REGISTERED
                     if any(fnmatch(str(Path(compiled_path).resolve().relative_to(REPO)), g)
                            for g in e.compiled)]
        problems.append(f"compile_provenance.{emitter.emitter_key} is {prov.get(emitter.emitter_key)!r}, "
                        f"not {emitter.name!r}"
                        + (f" (the path's claimants: {claimants})" if len(claimants) > 1 else ""))
    want = prov.get(emitter.receipt_key)
    on_disk = {_sha256(p): p for p in receipt_files(emitter)}
    if not want:
        problems.append(f"compile_provenance.{emitter.receipt_key} is absent")
    elif want not in on_disk:
        problems.append(f"compile_provenance.{emitter.receipt_key} {str(want)[:12]}… is no receipt on disk "
                        f"under {list(emitter.receipts)}")
    elif "emitter_receipt" in prov and str(on_disk[want].relative_to(REPO)) != prov["emitter_receipt"]:
        problems.append(f"compile_provenance.emitter_receipt names {prov['emitter_receipt']}, but the "
                        f"sha256 is {on_disk[want].relative_to(REPO)}'s")
    return problems
