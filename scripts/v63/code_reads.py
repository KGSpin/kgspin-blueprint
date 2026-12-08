"""Bed completeness, CODE half: every read kgspin-core declares, routed to a bed slot.

sprint-schema-v6314-declare-the-unserved-and-land-financial-v6314-20260918, item 3. The
schema half (`bed_manifest.slot_coverage`) asks whether the bed instantiates every
engine-read SCHEMA slot. That question has a blind spot the unserved-keys work exposed:
a read core makes of a key NO schema declares is not a slot, so the schema half cannot
see it, and the unserved reads went unmeasured for nine days. This half starts from the
other end — core's own read-sites artifact — and asks, per read, where the bed carries
it (CTO rulings 2026-09-18, gate 2: "bed completeness counts every CODE read").

    python -m scripts.v63.code_reads receive [--core ../kgspin-core]
    python -m scripts.v63.code_reads check

`receive` freezes core's artifact at the routing file's `receipt.core_sha` via `git show`
(never a working tree) into `receipt.path`, byte for byte, and prints its sha256; the
routing file records that sha256 so a re-take is a deliberate authored edit. The
routing file (`references/beds/code-read-routing.yaml`) is authored; its header states
the statuses. No slot, key or version is written in this module.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
ROUTING = REPO / "references/beds/code-read-routing.yaml"
CORE_ARTIFACT = "docs/architecture/contracts/bundle-flag-read-sites.json"

PRESENT, ABSENT, UNROUTED, NO_RULING = "PRESENT", "ABSENT", "UNROUTED", "NO_RULING"
RULED_DELETE, NOT_BED_SURFACE = "RULED_DELETE", "NOT_BED_SURFACE"
OUTSIDE_BUNDLE = "OUTSIDE_BUNDLE"
#: The statuses that count in the manifest's `slots_absent`.
COUNTS_ABSENT = frozenset({ABSENT, UNROUTED, NO_RULING})


class CodeReadError(ValueError):
    """A routing file or receipt that cannot be applied."""


def _version_key(version: str) -> tuple[int, ...]:
    parts = str(version or "").strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if all(p.isdigit() for p in parts) else ()


def load_routing(path: Path | str = ROUTING) -> dict:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    for key in ("applies_from", "receipt", "routes"):
        if not raw.get(key):
            raise CodeReadError(f"{Path(path).name} declares no `{key}:`")
    return raw


def applies(version: str, routing: dict | None = None) -> bool:
    """Whether the CODE half binds an instance at `version` (from `applies_from`)."""
    routing = routing if routing is not None else load_routing()
    here, since = _version_key(version), _version_key(routing["applies_from"])
    return bool(here) and bool(since) and here >= since


def receipt_path(routing: dict) -> Path:
    return REPO / routing["receipt"]["path"]


def load_receipt(routing: dict) -> dict:
    """Core's artifact as frozen, REFUSED unless its sha256 is the one routing records."""
    path = receipt_path(routing)
    if not path.is_file():
        raise CodeReadError(f"no frozen receipt at {routing['receipt']['path']}; run "
                            "`python -m scripts.v63.code_reads receive`")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != routing["receipt"].get("sha256"):
        raise CodeReadError(f"{routing['receipt']['path']} is sha256 {digest}; the routing "
                            f"file records {routing['receipt'].get('sha256')!r}. A receipt "
                            "that moved under its routing is a re-take nobody reviewed.")
    return json.loads(path.read_text(encoding="utf-8"))


def reads(receipt: dict) -> list[str]:
    """Every read core declares on the v6.3 path: served keys consulted on v6.3, plus
    every unserved (baselined ghost) read."""
    served = {str(k["key_path"]) for k in receipt.get("keys") or ()
              if k.get("consulted_on_v63")}
    ghosts = {str(g["key"]) for g in receipt.get("baselined_ghost_reads") or ()}
    return sorted(served | ghosts)


def coverage(counts: dict[str, int], surfaces: dict[str, str], engine_read: set[str],
             routing: dict | None = None, receipt: dict | None = None) -> list[dict]:
    """One row per core read. `counts` is the instance's slot-instantiation count
    (`bed_manifest._instance_slots`), `surfaces` the version's surface export, and
    `engine_read` the slots the schema half requires the bed to instantiate."""
    routing = routing if routing is not None else load_routing()
    receipt = receipt if receipt is not None else load_receipt(routing)
    routes = routing["routes"]
    rows = []
    for read in reads(receipt):
        route = routes.get(read)
        row: dict = {"read": read}
        if route is None:
            row["status"] = UNROUTED
            rows.append(row)
            continue
        slot, ruling = route.get("slot"), route.get("ruling")
        if ruling:
            row["ruling"] = ruling
        if route.get("row"):
            row["row"] = route["row"]
        if slot:
            if slot not in surfaces:
                raise CodeReadError(f"route {read} -> {slot!r}: not a slot of this schema "
                                    "version's surface export")
            row["slot"] = slot
            n = counts.get(slot, 0)
            row["instances"] = n
            if n:
                row["status"] = PRESENT
            elif slot in engine_read:
                row["status"] = ABSENT
            else:
                row["status"] = NOT_BED_SURFACE
                row["surface"] = surfaces[slot]
        elif route.get("home"):
            row["home"] = route["home"]
            row["status"] = OUTSIDE_BUNDLE
        elif ruling == "DELETE":
            row["status"] = RULED_DELETE
        elif ruling == "NO_RULING":
            row["status"] = NO_RULING
        else:
            raise CodeReadError(f"route {read}: ruling {ruling!r} with no slot")
        rows.append(row)
    stale = sorted(set(routes) - set(reads(receipt)))
    if stale:
        raise CodeReadError(f"routes name reads the receipt does not declare: {stale} — "
                            "core deleted or renamed them; drop the rows with the re-take")
    return rows


def absent(rows: list[dict]) -> list[str]:
    """The `slots_absent` entries this half contributes: `code:<read>`."""
    return [f"code:{r['read']}" for r in rows if r["status"] in COUNTS_ABSENT]


def receive(core: Path, routing_path: Path = ROUTING) -> str:
    routing = load_routing(routing_path)
    sha = routing["receipt"]["core_sha"]
    blob = subprocess.run(["git", "-C", str(core), "show", f"{sha}:{CORE_ARTIFACT}"],
                          check=True, capture_output=True).stdout
    dest = receipt_path(routing)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return hashlib.sha256(blob).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    rc = sub.add_parser("receive")
    rc.add_argument("--core", type=Path, default=REPO.parent / "kgspin-core")
    sub.add_parser("check")
    args = ap.parse_args(argv)
    if args.cmd == "receive":
        digest = receive(args.core)
        print(f"received {CORE_ARTIFACT} -> {load_routing()['receipt']['path']}\n"
              f"  sha256 {digest}  (record it as receipt.sha256 in {ROUTING.name})")
        return 0
    routing = load_routing()
    receipt = load_receipt(routing)
    routed = set(routing["routes"])
    missing = [r for r in reads(receipt) if r not in routed]
    print(f"reads {len(reads(receipt))} · routed {len(routed)} · unrouted {missing}")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
