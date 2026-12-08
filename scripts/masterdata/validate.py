"""Validate a master-data content root (`references/masterdata/`, or a fixture root of the same layout).

    python3 -m scripts.masterdata.validate [<content root>]          (default: references/masterdata)
    python3 -m scripts.masterdata.validate --rule-version <domain dir>

FLEET-ADR-108 sections 2-4; sprint-adr108-master-data-layer-s1-20261031 T4. Read-only and light (no
records are read: the content home carries none). A content root holds one directory per DOMAIN; each
domain directory may hold:

  README.md                 prose
  stoplist/**/<name>.json   a stoplist file, described by its sidecar <name>.status.json
  rules/master-rules-v<n>.yaml, rules/sources-v<n>.yaml       the declarations
  snapshots/<snapshot_id>.manifest.json                        snapshot pointers (manifests, no records)
  edits/edit-log.jsonl      the append-only, hash-chained edit log (scripts/masterdata/edit_log.py)
  receipts/<receipt_id>.json   promotion receipts, copied verbatim by `promote` (scripts/masterdata/promotion.py)
  CURRENT                   the per-domain pointer, masterdata-current/2 (written only by `promote`)
  binding-service.json      the master-binding service declaration (scripts/masterdata/binding_service.py)

REFUSED, each with its structured key:

  masterdata.layout                      an entry the layout does not declare
  masterdata.sha_mismatch                a sidecar's `sha256` is not its file's, or names no file
  masterdata.stoplist.no_status          a stoplist file with no status sidecar
  masterdata.<kind>.schema               a file does not validate against its contract
  masterdata.<kind>.domain               a file declares a domain other than its directory
  masterdata.snapshot.name               a pointer's file name is not its `snapshot_id`
  masterdata.snapshot.id_mismatch        a pointer's `snapshot_id` is not the id its fields hash to
                                         (kgspin-interface 0.54.0 `master_snapshot_id`, recomputed as a check)
  masterdata.snapshot.too_large          a pointer over the size cap (records stay off-repo)
  masterdata.snapshot.edit_log_head_mismatch   a pointer's edit_log_head is not the log's head at its
                                         edit_log_position (CTO R97 D6)
  masterdata.snapshot.edit_log_head_missing    a pointer with edit_log_position > 0 and no edit_log_head
  masterdata.edit.*                      the edit log (see scripts/masterdata/edit_log.py)
  masterdata.receipt.*                   a promotion receipt (see scripts/masterdata/promotion.py)
  masterdata.current.*                   CURRENT, format 2: schema_retired, schema, dangling, no_receipt,
                                         receipt_mismatch, not_from_receipt, parent_mismatch, discovery_overlap,
                                         floor_unmet, approval_missing (scripts/masterdata/promotion.py), and
  masterdata.current.unknown_stoplist    CURRENT's snapshot carries a stoplist hash no sidecar describes
  masterdata.current.promotion_blocked   CURRENT's snapshot carries a stoplist whose sidecar refuses
                                         `current_pointer` (e.g. `in-sample-derived; promotion-blocked`)
  masterdata.sources.*                   see scripts/masterdata/sources_check.py
  masterdata.binding.*                   the binding-service declaration (see scripts/masterdata/binding_service.py)

Prints each problem, then `masterdata: <n> problems`; exits 1 when there are any.

`--rule-version` prints the `MasterSnapshot.rule_version` string a snapshot of that domain names: each
declaration's id and sha256 (`<rules id>@sha256-<hex>+<sources id>@sha256-<hex>`), the contract this repo
EMITS for the adapter's manifest.

DOMAIN-GENERIC (CTO R57): no domain, source or seat type is named here.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

from . import _common, binding_service, edit_log, promotion, sources_check

DOMAIN_ENTRIES = {"README.md", "stoplist", "rules", "snapshots", edit_log.EDITS_DIR, _common.RECEIPTS_DIR,
                  _common.CURRENT_FILE, binding_service.FILE}
_RULES = re.compile(r"^master-rules-v[0-9]+\.yaml$")
_SOURCES = re.compile(r"^sources-v[0-9]+\.yaml$")
_MANIFEST = re.compile(r"^(?P<id>[0-9a-f]{64})\.manifest\.json$")


def stoplist_sidecars(domain_dir: Path) -> dict[str, dict]:
    """sha256 -> status sidecar, for every stoplist sidecar of a domain (unvalidated reads skipped)."""
    out: dict[str, dict] = {}
    for path in sorted((domain_dir / "stoplist").rglob(f"*{_common.STATUS_SUFFIX}")) \
            if (domain_dir / "stoplist").is_dir() else ():
        try:
            doc = _common.load(path)
        except ValueError:
            continue
        if isinstance(doc, dict) and isinstance(doc.get("sha256"), str):
            out[doc["sha256"]] = {**doc, "_path": str(path)}
    return out


def blocked_reason(domain_dir: Path, stoplist_hash: str | None) -> tuple[str, str] | None:
    """(key, why) when a snapshot carrying `stoplist_hash` may NOT be named by a CURRENT pointer."""
    if not stoplist_hash:
        return None
    sidecar = stoplist_sidecars(domain_dir).get(stoplist_hash)
    if sidecar is None:
        return ("unknown_stoplist", f"stoplist_hash {stoplist_hash} is described by no status sidecar in "
                                    f"{domain_dir.name}/stoplist/, so its eligibility is unknown")
    if _common.USE_CURRENT_POINTER in (sidecar.get("refused_uses") or ()):
        return ("promotion_blocked", f"stoplist sha256 {stoplist_hash} ({Path(sidecar['_path']).name}) has "
                                     f"status {sidecar.get('status')!r} and refuses "
                                     f"{_common.USE_CURRENT_POINTER!r}")
    return None


def _stoplists(domain_dir: Path, root: Path) -> list[str]:
    out: list[str] = []
    base = domain_dir / "stoplist"
    if not base.is_dir():
        return out
    for path in sorted(base.rglob("*.json")):
        where = _common.rel(path, root)
        if path.name.endswith(_common.STATUS_SUFFIX):
            doc = _common.load(path)
            out += _common.schema_problems(doc, "stoplist_status", where, "masterdata.stoplist_status.schema")
            target = path.with_name(str((doc or {}).get("file", "")))
            if not (doc or {}).get("file") or not target.is_file():
                out.append(f"masterdata.sha_mismatch {where}: names file {(doc or {}).get('file')!r}, "
                           "which is not beside it")
            elif _common.sha256_file(target) != doc.get("sha256"):
                out.append(f"masterdata.sha_mismatch {where}: sha256 {doc.get('sha256')} but "
                           f"{target.name} is {_common.sha256_file(target)}")
            if path.name != f"{Path(str((doc or {}).get('file', ''))).stem}{_common.STATUS_SUFFIX}":
                out.append(f"masterdata.layout {where}: a sidecar is named <file stem>{_common.STATUS_SUFFIX}")
        elif not path.with_name(path.stem + _common.STATUS_SUFFIX).is_file():
            out.append(f"masterdata.stoplist.no_status {where}: a stoplist file without its "
                       f"{path.stem}{_common.STATUS_SUFFIX} sidecar has no declared status")
    return out


def _rules(domain_dir: Path, root: Path) -> list[str]:
    out: list[str] = []
    base = domain_dir / "rules"
    if not base.is_dir():
        return out
    for path in sorted(base.iterdir()):
        where = _common.rel(path, root)
        if _RULES.match(path.name):
            doc = _common.load(path)
            out += _common.schema_problems(doc, "rules", where, "masterdata.rules.schema")
            if isinstance(doc, dict) and doc.get("domain") != domain_dir.name:
                out.append(f"masterdata.rules.domain {where}: declares domain {doc.get('domain')!r}")
            if isinstance(doc, dict) and doc.get("id") != path.stem:
                out.append(f"masterdata.rules.schema {where}: id {doc.get('id')!r} is not the file's stem")
        elif _SOURCES.match(path.name):
            found, doc = sources_check.check_file(path)
            out += [f"{line} ({where})" for line in found]
            if isinstance(doc, dict) and doc.get("id") != path.stem:
                out.append(f"masterdata.sources.schema {where}: id {doc.get('id')!r} is not the file's stem")
        else:
            out.append(f"masterdata.layout {where}: rules/ holds master-rules-v<n>.yaml and sources-v<n>.yaml")
    return out


#: The manifest defaults kgspin-interface 0.54.0 fills before hashing (`_MasterSnapshotBody`).
_MANIFEST_DEFAULTS = {"format_version": 1, "edit_log_position": 0}
_OUTSIDE_ID = ("snapshot_id", "sets")


def snapshot_id(manifest: dict) -> str:
    """The id a manifest's fields hash to — kgspin-interface 0.54.0 `master_snapshot_id` (`_id_payload`):
    defaults filled, None fields and `snapshot_id` dropped, each source's `program` dropped, sources sorted
    by name, canonical JSON (sort_keys, (',', ':'), ensure_ascii False). A CHECK, not a second authority:
    the adapter's `masterdata verify` and the interface validator are the rule."""
    data = {**_MANIFEST_DEFAULTS, **copy.deepcopy(manifest)}
    for key in _OUTSIDE_ID:
        data.pop(key, None)
    data = {k: v for k, v in data.items() if v is not None}
    data["sources"] = sorted(({k: v for k, v in s.items() if k != "program" and v is not None}
                              for s in data.get("sources") or ()), key=lambda s: s["name"])
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def _snapshots(domain_dir: Path, root: Path) -> list[str]:
    out: list[str] = []
    base = domain_dir / _common.SNAPSHOTS_DIR
    if not base.is_dir():
        return out
    for path in sorted(base.iterdir()):
        where = _common.rel(path, root)
        if path.name == "README.md":
            continue
        m = _MANIFEST.match(path.name)
        if not m:
            out.append(f"masterdata.layout {where}: snapshots/ holds <snapshot_id>.manifest.json")
            continue
        size = path.stat().st_size
        if size > _common.MAX_POINTER_BYTES:
            out.append(f"masterdata.snapshot.too_large {where}: {size} bytes > {_common.MAX_POINTER_BYTES}; a "
                       "pointer carries hashes, never records (exports live in ~/kgspin-data/masterdata/)")
            continue
        doc = _common.load(path)
        out += _common.schema_problems(doc, "snapshot", where, "masterdata.snapshot.schema")
        if isinstance(doc, dict):
            if doc.get("snapshot_id") != m.group("id"):
                out.append(f"masterdata.snapshot.name {where}: snapshot_id is {doc.get('snapshot_id')!r}")
            if not out and doc.get("snapshot_id") != snapshot_id(doc):
                out.append(f"masterdata.snapshot.id_mismatch {where}: snapshot_id {doc.get('snapshot_id')} but "
                           f"its fields hash to {snapshot_id(doc)}")
            if doc.get("domain") != domain_dir.name:
                out.append(f"masterdata.snapshot.domain {where}: declares domain {doc.get('domain')!r}")
            out += _snapshot_head(domain_dir, doc, where)
    return out


def _snapshot_head(domain_dir: Path, doc: dict, where: str) -> list[str]:
    """R97 D6: a pointer past position 0 names the edit log's head at its position, and that head must be the log's."""
    pos, pinned = doc.get("edit_log_position") or 0, doc.get("edit_log_head")
    if not isinstance(pos, int) or pos <= 0:
        return []
    if pinned is None:
        return [f"masterdata.snapshot.edit_log_head_missing {where}: edit_log_position {pos} with no edit_log_head; "
                "position alone does not identify the log's content (CTO R97 D6)"]
    have = edit_log.head(domain_dir, pos)
    if have != pinned:
        return [f"masterdata.snapshot.edit_log_head_mismatch {where}: edit_log_head {pinned} at position {pos}, "
                f"but the edit log's head there is {have}"]
    return []


def _edits(domain_dir: Path, root: Path) -> list[str]:
    base = domain_dir / edit_log.EDITS_DIR
    if not base.is_dir():
        return []
    out = [f"masterdata.layout {_common.rel(p, root)}: edits/ holds {edit_log.LOG_NAME} only"
           for p in sorted(base.iterdir()) if p.name != edit_log.LOG_NAME]
    return out + edit_log.problems(domain_dir, root)


def _receipts(domain_dir: Path, root: Path) -> list[str]:
    base = domain_dir / _common.RECEIPTS_DIR
    out: list[str] = []
    for path in sorted(base.iterdir()) if base.is_dir() else ():
        out += promotion.receipt_problems(path, domain_dir.name, root)
    return out


def _current(domain_dir: Path, root: Path) -> list[str]:
    path = domain_dir / _common.CURRENT_FILE
    where = _common.rel(path, root)

    def blocked(d: Path, stoplist_hash):
        reason = blocked_reason(d, stoplist_hash)
        if reason:
            snap = (_common.load(path) or {}).get("snapshot_id")
            return (reason[0], f"snapshot {snap}: {reason[1]}")
        return None
    return [f"masterdata.current.{key} {where}: {msg}" for key, msg in promotion.current_problems(domain_dir, blocked)]


def problems(root: Path | str = _common.CONTENT_ROOT) -> list[str]:
    root = Path(root)
    out: list[str] = []
    for entry in sorted(root.iterdir()):
        if entry.is_file() and entry.name in ("README.md", ".stamp"):
            continue  # .stamp: the derived-artifact gate's stamp for the materialized stoplists (ADR-002)
        if entry not in _common.domains(root):
            out.append(f"masterdata.layout {_common.rel(entry, root)}: the content root holds README.md and one "
                       "lower_snake directory per domain")
    for domain_dir in _common.domains(root):
        for entry in sorted(domain_dir.iterdir()):
            if entry.name not in DOMAIN_ENTRIES:
                out.append(f"masterdata.layout {_common.rel(entry, root)}: not part of the domain layout "
                           f"{sorted(DOMAIN_ENTRIES)}")
        out += _stoplists(domain_dir, root)
        out += _rules(domain_dir, root)
        out += _snapshots(domain_dir, root)
        out += _edits(domain_dir, root)
        out += _receipts(domain_dir, root)
        out += _current(domain_dir, root)
        out += binding_service.problems(domain_dir, root)
    return out


def rule_version(domain_dir: Path | str) -> str:
    """The `MasterSnapshot.rule_version` a snapshot of this domain names (the newest of each declaration)."""
    base = Path(domain_dir) / "rules"

    def newest(pattern: re.Pattern) -> Path:
        files = sorted((p for p in base.iterdir() if pattern.match(p.name)),
                       key=lambda p: int(re.search(r"v([0-9]+)\.yaml$", p.name).group(1)))
        if not files:
            raise SystemExit(f"{base}: no file matching {pattern.pattern}")
        return files[-1]
    return "+".join(f"{p.stem}@sha256-{_common.sha256_file(p)}" for p in (newest(_RULES), newest(_SOURCES)))


def main(argv: list[str]) -> int:
    if argv[:1] == ["--rule-version"]:
        if len(argv) != 2:
            print("usage: python3 -m scripts.masterdata.validate --rule-version <domain dir>", file=sys.stderr)
            return 2
        print(rule_version(argv[1]))
        return 0
    if len(argv) > 1:
        print("usage: python3 -m scripts.masterdata.validate [<content root>]", file=sys.stderr)
        return 2
    found = problems(argv[0] if argv else _common.CONTENT_ROOT)
    for line in found:
        print(line)
    print(f"masterdata: {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
