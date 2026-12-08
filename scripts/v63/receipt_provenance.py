"""BUG-466 — the pack-block receipt an artifact was compiled under, RECORDED and SELECTED.

THE DEFECT. `references/contracts/core-sieve-pack-blocks.json` (core's rule -> pack-block receipt)
is a compile input, and until this module `compile_provenance` did not name it. Re-taking it at core
e542ec59b moved every historical recompile (35 NEW by name, sprint-promote-v6322-round13-copulas-
20260928), and the only way back was a caller remembering `--pack-receipt <the old file>`.

THE FIX, in three parts:

  1. RECORD. A compile stamps `compile_provenance.pack_receipt` (repo path at compile time) and
     `compile_provenance.pack_receipt_sha256` (sha256 of the receipt file's bytes) — the same pair
     `emitter_receipt` / `emitter_receipt_sha256` already use.
  2. SELECT. Reproduction does not trust the caller. The compiler finds the LANDED artifact(s) of
     this instance (`references/bundles/compiled/**/bundle.json` whose `source_digest` is this
     instance's) and, when they record a receipt, compiles under THAT receipt — resolved BY DIGEST
     across the receipt store (the live receipt + `superseded/*.json`), so a re-take that moved the
     live file does not move the artifact.
  3. REFUSE. A caller who names a different receipt (`--pack-receipt`) for an instance whose landed
     artifact records one gets a refusal naming both digests; so does a recorded digest the store no
     longer holds. Reproducing under the wrong receipt is never a silent success.

THE GRANDFATHER RULE, and why it is derived rather than listed. Every artifact landed before this
fix is UNSTAMPED, and a seed of record is pinned by its bytes (financial-v6.3.22 `ffbad561`). An
instance whose landed artifact is unstamped therefore compiles exactly as it did yesterday —
unstamped, under the caller's receipt or the live one — so nothing landed moves. That set is not a
file somebody maintains: it is read off the compiled tree, so it cannot drift from it. The
grandfathered artifacts keep needing `--pack-receipt` for history, exactly as before; every artifact
compiled from here on carries its receipt and never needs it.

A NEW INSTANCE (no landed artifact) is stamped with the receipt it is compiled under.

`--pack-receipt` ON AN INSTANCE WITH NO STAMPED LANDING is HISTORY and compiles unstamped, as the flag
always did ("REPRODUCING HISTORY ONLY"). The compiled tree cannot vouch for every historical artifact:
a parked candidate removed at promotion (candidates/financial-v6.3.19, -v6.3.21) leaves an instance
with no landing at all, and the tests that reproduce it name its receipt explicitly. On an instance
whose landing IS stamped, the flag must name the recorded receipt or the compile is refused.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE = REPO_ROOT / "references" / "contracts" / "core-sieve-pack-blocks.json"
SUPERSEDED = REPO_ROOT / "references" / "contracts" / "superseded"
COMPILED = REPO_ROOT / "references" / "bundles" / "compiled"
BEDS = REPO_ROOT / "references" / "beds"
ARM_GLOB = "*/arms/*/bundle.json"

STAMP = "pack_receipt"
STAMP_SHA = "pack_receipt_sha256"


class ReceiptSelectionError(ValueError):
    """The receipt this compile would use is not the one the landed artifact records."""


@dataclass(frozen=True)
class Selection:
    path: Path
    #: "new" (no landed artifact: stamp what is used), "recorded" (the landed artifact records a
    #: receipt: use it, stamp it), "grandfathered" (landed unstamped: compile unstamped, as before),
    #: "history" (no stamped landing and an explicit `--pack-receipt`: unstamped, as the flag always was).
    mode: str
    stamp: dict | None
    landed: tuple[str, ...] = ()


def sha256_file(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rel(path: Path | str) -> str:
    p = Path(path).resolve()
    try:
        return str(p.relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def store(live: Path | None = None, superseded: Path | None = None) -> tuple[Path, ...]:
    """Every receipt this repo can still compile under: the live one first, then the frozen ones."""
    live = LIVE if live is None else live
    superseded = SUPERSEDED if superseded is None else superseded
    frozen = sorted(superseded.glob("*.json")) if superseded.is_dir() else []
    return tuple(p for p in (live, *frozen) if p.is_file())


def resolve(sha256: str, *, live: Path | None = None, superseded: Path | None = None) -> Path | None:
    """The receipt file whose bytes hash to `sha256`, or None."""
    for path in store(live, superseded):
        if sha256_file(path) == sha256:
            return path
    return None


def _landed_index(compiled_root: str) -> dict[str, tuple[tuple[str, dict | None], ...]]:
    """source_digest -> ((landed bundle path, stamp or None), ...). Re-read whenever the tree's
    bundle.json set or any of their mtimes moved, so a landing inside one process is never missed."""
    files = sorted(Path(compiled_root).rglob("bundle.json"))
    signature = tuple((str(f), f.stat().st_mtime_ns) for f in files)
    return _index_for(compiled_root, signature)


@lru_cache(maxsize=8)
def _index_for(compiled_root: str, signature: tuple) -> dict[str, tuple[tuple[str, dict | None], ...]]:
    index: dict[str, list] = {}
    for bundle in (Path(f) for f, _ in signature):
        try:
            prov = json.loads(bundle.read_text(encoding="utf-8")).get("compile_provenance") or {}
        except ValueError:
            continue
        digest = prov.get("source_digest")
        if not digest:
            continue
        stamp = ({STAMP: prov[STAMP], STAMP_SHA: prov[STAMP_SHA]}
                 if STAMP_SHA in prov else None)
        index.setdefault(digest, []).append((rel(bundle), stamp))
    return {k: tuple(v) for k, v in index.items()}


def _arm_index() -> dict[str, tuple[tuple[str, dict | None], ...]]:
    files = sorted(BEDS.glob(ARM_GLOB)) if BEDS.is_dir() else []
    signature = tuple((str(f), f.stat().st_mtime_ns) for f in files)
    return _index_for(str(BEDS), signature)


def landed_for(source_digest: str, compiled_root: Path | None = None):
    """The landed artifacts of an instance: the compiled tree's, and (for the default root) the beds' sweep arms."""
    if compiled_root is not None:
        return _landed_index(str(compiled_root)).get(source_digest, ())
    return _landed_index(str(COMPILED)).get(source_digest, ()) + _arm_index().get(source_digest, ())


def select(source_digest: str, explicit: Path | None = None, *, compiled_root: Path | None = None,
           live: Path | None = None, superseded: Path | None = None) -> Selection:
    """Which receipt this compile uses, and whether it is stamped. See the module docstring."""
    live = LIVE if live is None else live
    landed = landed_for(source_digest, compiled_root)
    names = tuple(p for p, _ in landed)
    stamped = {s[STAMP_SHA]: s for _, s in landed if s}
    unstamped = [p for p, s in landed if not s]
    if stamped and unstamped:
        raise ReceiptSelectionError(
            f"the instance (source_digest {source_digest}) has landed artifacts that disagree about "
            f"their receipt: stamped {sorted(stamped)} and unstamped {unstamped}. One instance, one "
            "receipt — reconcile the landings before compiling again.")
    if len(stamped) > 1:
        raise ReceiptSelectionError(
            f"the instance (source_digest {source_digest}) has landed artifacts recording "
            f"{len(stamped)} different receipts {sorted(stamped)}: {list(names)}")
    if stamped:
        (sha, stamp), = stamped.items()
        if explicit is not None and sha256_file(explicit) != sha:
            raise ReceiptSelectionError(
                f"REFUSING to reproduce under a different receipt: the landed artifact "
                f"{list(names)} records pack_receipt_sha256 {sha} ({stamp[STAMP]}), and "
                f"--pack-receipt {rel(explicit)} is {sha256_file(explicit)}. An artifact reproduces "
                "under the receipt it was compiled under or not at all.")
        path = resolve(sha, live=live, superseded=superseded)
        if path is None:
            raise ReceiptSelectionError(
                f"the landed artifact {list(names)} records pack_receipt_sha256 {sha} "
                f"({stamp[STAMP]}) and no receipt in the store hashes to it "
                f"({[rel(p) for p in store(live, superseded)]}). A re-take must freeze the receipt "
                "it replaces into references/contracts/superseded/ (receive_sieve_blocks does).")
        return Selection(path=path, mode="recorded", stamp=dict(stamp), landed=names)
    path = Path(explicit) if explicit is not None else live
    if unstamped:
        return Selection(path=path, mode="grandfathered", stamp=None, landed=names)
    if explicit is not None:
        # `--pack-receipt` on an instance with no stamped landing is HISTORY: reproducing an artifact
        # made before this fix (its landing may since have been retired, e.g. a parked candidate
        # removed at promotion, so the compiled tree cannot vouch for it). That is what the flag has
        # always meant, so it compiles exactly as before — unstamped. A new emission passes nothing.
        return Selection(path=path, mode="history", stamp=None, landed=names)
    return Selection(path=path, mode="new",
                     stamp={STAMP: rel(path), STAMP_SHA: sha256_file(path)})


def recorded_anywhere(sha256: str, compiled_root: Path | None = None) -> list[str]:
    """Landed artifacts that record this receipt digest (the re-take's freeze check)."""
    indexes = ([_landed_index(str(compiled_root))] if compiled_root is not None
               else [_landed_index(str(COMPILED)), _arm_index()])
    return sorted(p for index in indexes for entries in index.values()
                  for p, s in entries if s and s[STAMP_SHA] == sha256)
