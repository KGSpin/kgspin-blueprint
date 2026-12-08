"""Schema v6.3.32's master reference BY SNAPSHOT HASH — the one reader both gates share, and the compile-time
resolution of `@current` with its receipt.

sprint-adr108-master-data-layer-s1-20261031 (FLEET-ADR-108 r6 sections 1.5, 3, 6.4; CTO R56, R59).

    ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.master_data
        master/<domain>/<set>@sha256-<64 hex>     pinned to references/masterdata/<domain>/snapshots/<id>.manifest.json
        master/<domain>/<set>@current             resolved AT COMPILE through references/masterdata/<domain>/CURRENT

REFUSED AT BOTH GATES (`problems`, read by `Conformance` and by `compile_v63`), from 6.3.32:

  validator.master_data.shape     the URI is not `master/<domain>/<set>@<tag>` (one domain, one set segment)
  validator.master_data.version   the tag is neither `current` nor `sha256-<64 lowercase hex>` (`@v1` included)
  validator.master_data.domain    `<domain>` is not a directory under the content root

RESOLVED AT COMPILE (`resolve`), the BUG-466 pattern (`receipt_provenance.py`) in three parts:

  RECORD   every declared URI becomes one `compile_provenance.master_snapshots` entry
           {type, declared, resolved_sha256, resolution: pinned | current, pointer_sha256}, sorted by type;
           `pointer_sha256` is the sha256 of the snapshot pointer file's bytes (the manifest the hash names).
  SELECT   reproducing a LANDED artifact (`references/bundles/compiled/**/bundle.json` whose source_digest is
           this instance's) resolves each `@current` to the hash that artifact RECORDS, not to the live
           CURRENT — so a pointer move never moves a landed artifact.
  REFUSE   compile.master_data.current_unset       `@current` and the domain has no CURRENT
           compile.master_data.dangling_hash       a pinned or recorded hash with no snapshot pointer
           compile.master_data.promotion_blocked   CURRENT's snapshot carries a stoplist whose status sidecar
                                                   refuses `current_pointer`
           compile.master_data.receipt_mismatch    a caller names (`--master-snapshot <domain>=<sha>`) a hash
                                                   other than the recorded one (or, with no landing, the
                                                   live CURRENT's); landed artifacts that disagree
           compile.master_data.current_<key>       CURRENT (format /2) fails a promotion check — no_receipt,
                                                   receipt_mismatch, not_from_receipt, parent_mismatch,
                                                   discovery_overlap, floor_unmet, approval_missing,
                                                   schema_retired, schema, dangling, domain — the same checks
                                                   and keys as `scripts/masterdata/validate.py`'s
                                                   masterdata.current.<key> (scripts/masterdata/promotion.py;
                                                   sprint-adr108-master-data-layer-s2-20261031 T5)

Below 6.3.32 every function here is silent: no landed instance moves by one byte, and a 6.3.31 conformance
bed's `master/<bed>/<type>@v1` tags stay legal at their own version.

DOMAIN-GENERIC: a domain is a directory; nothing here names one.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import model_labels as model_labels_mod

try:
    from ..masterdata import _common as md_common, promotion as md_promotion, validate as md_validate
except ImportError:  # imported as a top-level `v63` (scripts/ on sys.path)
    import importlib
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    md_common = importlib.import_module("scripts.masterdata._common")
    md_promotion = importlib.import_module("scripts.masterdata.promotion")
    md_validate = importlib.import_module("scripts.masterdata.validate")

SLOT = "master_data"
PROVENANCE_KEY = "master_snapshots"
V6332 = (6, 3, 32)
CURRENT_TAG = "current"
RULING = ("FLEET-ADR-108 r6 sections 3, 6.4; CTO R56, R59; sprint-adr108-master-data-layer-s1-20261031")

BAD_SHAPE = "validator.master_data.shape"
BAD_VERSION = "validator.master_data.version"
BAD_DOMAIN = "validator.master_data.domain"
CURRENT_UNSET = "compile.master_data.current_unset"
DANGLING_HASH = "compile.master_data.dangling_hash"
PROMOTION_BLOCKED = "compile.master_data.promotion_blocked"
RECEIPT_MISMATCH = "compile.master_data.receipt_mismatch"
#: CURRENT format /2 refusals: `compile.master_data.current_<key>` mirrors `masterdata.current.<key>`.
CURRENT_PREFIX = "compile.master_data.current_"
CURRENT_NO_RECEIPT = CURRENT_PREFIX + "no_receipt"
CURRENT_NOT_FROM_RECEIPT = CURRENT_PREFIX + "not_from_receipt"

REPO = Path(__file__).resolve().parents[2]
CONTENT_ROOT = REPO / "references" / "masterdata"
COMPILED = REPO / "references" / "bundles" / "compiled"

_REF = re.compile(r"^master/(?P<domain>[a-z][a-z0-9_]*)/(?P<set>[a-z][a-z0-9_]*)@(?P<tag>.*)$")
_HASH_TAG = re.compile(r"^sha256-(?P<sha>[0-9a-f]{64})$")


class MasterRefError(ValueError):
    """A master reference compile cannot resolve, or resolves to something other than the record."""


@dataclass(frozen=True)
class Ref:
    type: str
    declared: str
    domain: str
    set: str
    tag: str

    @property
    def pinned_sha(self) -> str | None:
        m = _HASH_TAG.match(self.tag)
        return m.group("sha") if m else None


def applies(doc: dict) -> bool:
    version = model_labels_mod._version(doc)
    return bool(version) and version >= V6332


def declared(doc: dict) -> list[tuple[str, str]]:
    """(type, declared master_data value) for every domain type that declares one, sorted by type."""
    return sorted((name, spec[SLOT]) for _, name, spec in model_labels_mod.types(doc) if SLOT in spec)


def _parse(type_name: str, raw: object, root: Path) -> tuple[Ref | None, list[str]]:
    where = f"ontology.<{type_name}>.{SLOT}"
    m = _REF.match(raw) if isinstance(raw, str) else None
    if m is None:
        return None, [f"{BAD_SHAPE} {where} is {raw!r}; from 6.3.32 a master reference is "
                      "master/<domain>/<set>@sha256-<64 hex> or master/<domain>/<set>@current"]
    out: list[str] = []
    tag = m.group("tag")
    if tag != CURRENT_TAG and not _HASH_TAG.match(tag):
        out.append(f"{BAD_VERSION} {where} is {raw!r}; the tag {tag!r} is neither `current` nor "
                   "`sha256-<64 lowercase hex>` (a named version is refused from 6.3.32: name the snapshot)")
    if not (Path(root) / m.group("domain")).is_dir():
        out.append(f"{BAD_DOMAIN} {where} is {raw!r}; domain {m.group('domain')!r} has no directory under "
                   f"references/masterdata/ ({sorted(p.name for p in md_common.domains(root))})")
    return Ref(type_name, raw, m.group("domain"), m.group("set"), tag), out


def problems(doc: dict, *, content_root: Path | str = CONTENT_ROOT) -> list[str]:
    """Everything either gate refuses for the master references. Empty below 6.3.32."""
    if not applies(doc):
        return []
    out: list[str] = []
    for type_name, raw in declared(doc):
        out.extend(_parse(type_name, raw, Path(content_root))[1])
    return out


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _shown(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(REPO))
    except ValueError:
        return str(path)


def _pointer(root: Path, domain: str, sha: str) -> Path:
    return root / domain / md_common.SNAPSHOTS_DIR / f"{sha}{md_common.MANIFEST_SUFFIX}"


@lru_cache(maxsize=8)
def _recorded_index(compiled_root: str, signature: tuple) -> dict[str, tuple[tuple[str, tuple], ...]]:
    """source_digest -> ((landed bundle, recorded master_snapshots as a tuple), ...) for stamped landings."""
    index: dict[str, list] = {}
    for bundle in (Path(f) for f, _ in signature):
        try:
            prov = json.loads(bundle.read_text(encoding="utf-8")).get("compile_provenance") or {}
        except ValueError:
            continue
        if prov.get("source_digest") and PROVENANCE_KEY in prov:
            entries = tuple(tuple(sorted(e.items())) for e in prov[PROVENANCE_KEY])
            index.setdefault(prov["source_digest"], []).append((str(bundle), entries))
    return {k: tuple(v) for k, v in index.items()}


def recorded_for(source_digest: str, compiled_root: Path | str = COMPILED) -> tuple[list[str], list[dict] | None]:
    """(landed bundles, the master_snapshots they record) for this instance; refuses landings that disagree."""
    root = Path(compiled_root)
    files = sorted(root.rglob("bundle.json")) if root.is_dir() else []
    landed = _recorded_index(str(root), tuple((str(f), f.stat().st_mtime_ns) for f in files)).get(source_digest, ())
    records = {entries for _, entries in landed}
    if len(records) > 1:
        raise MasterRefError(f"{RECEIPT_MISMATCH} the instance (source_digest {source_digest}) has landed artifacts "
                             f"recording different master snapshots: {[b for b, _ in landed]}. One instance, one "
                             "master record — reconcile the landings before compiling again.")
    if not records:
        return [], None
    (entries,) = records
    return [b for b, _ in landed], [dict(e) for e in entries]


def _current(root: Path, domain: str) -> dict:
    path = root / domain / md_common.CURRENT_FILE
    if not path.is_file():
        raise MasterRefError(f"{CURRENT_UNSET} domain {domain!r} has no CURRENT pointer "
                             f"(references/masterdata/{domain}/CURRENT), so `@current` cannot be resolved. A "
                             "CURRENT is written only by the promotion mechanism (CTO R56); until then pin the "
                             "snapshot by hash: master/<domain>/<set>@sha256-<id>")
    found = md_promotion.current_problems(root / domain)  # format-1 blocked check stays in resolve()
    if found:
        raise MasterRefError(" ; ".join(f"{CURRENT_PREFIX}{key} domain {domain!r}: references/masterdata/{domain}/"
                                        f"CURRENT: {msg}" for key, msg in found)
                             + " — `@current` resolves only through a CURRENT written by `promote` with its receipt "
                             "(CTO R56)")
    doc = md_common.load(path)
    return {**doc, "_sha256": _sha256(path)}


def resolve(doc: dict, source_digest: str, *, content_root: Path | str = CONTENT_ROOT,
            compiled_root: Path | str = COMPILED, explicit: dict[str, str] | None = None) -> list[dict]:
    """The `compile_provenance.master_snapshots` entries for this instance, or [] below 6.3.32 / when no type
    declares master data. `explicit` maps domain -> the hash the caller asserts `@current` resolves to."""
    if not applies(doc):
        if explicit:
            raise MasterRefError(f"{RECEIPT_MISMATCH} --master-snapshot was given for an instance below 6.3.32, "
                                 "which records no master snapshot")
        return []
    root = Path(content_root)
    refs: list[Ref] = []
    for type_name, raw in declared(doc):
        ref, bad = _parse(type_name, raw, root)
        if bad:
            raise MasterRefError("; ".join(bad))
        refs.append(ref)
    landed, recorded = recorded_for(source_digest, compiled_root)
    by_type = {e["type"]: e for e in recorded or ()}
    explicit = dict(explicit or {})
    unknown = sorted(set(explicit) - {r.domain for r in refs if r.tag == CURRENT_TAG})
    if unknown:
        raise MasterRefError(f"{RECEIPT_MISMATCH} --master-snapshot names domain(s) {unknown}, which no "
                             "`@current` reference of this instance resolves through")
    out: list[dict] = []
    for ref in refs:
        if ref.pinned_sha:
            sha, resolution, current_sha = ref.pinned_sha, "pinned", None
        else:
            rec = by_type.get(ref.type)
            if rec is not None and rec.get("resolution") == "current":
                # SELECT: the landed artifact's record wins over the live pointer.
                sha, current_sha = rec["resolved_sha256"], rec.get("current_sha256")
                if ref.domain in explicit and explicit[ref.domain] != sha:
                    raise MasterRefError(
                        f"{RECEIPT_MISMATCH} REFUSING to reproduce under a different master snapshot: the landed "
                        f"artifact {landed} records {ref.declared} -> {sha}, and --master-snapshot names "
                        f"{explicit[ref.domain]}. An artifact reproduces under the snapshot it was compiled under "
                        "or not at all.")
            else:
                current = _current(root, ref.domain)
                sha, current_sha = current["snapshot_id"], current["_sha256"]
                if ref.domain in explicit and explicit[ref.domain] != sha:
                    raise MasterRefError(
                        f"{RECEIPT_MISMATCH} --master-snapshot names {explicit[ref.domain]} for domain "
                        f"{ref.domain!r}, but its CURRENT resolves `@current` to {sha} and no landed artifact "
                        "records another")
                blocked = md_validate.blocked_reason(
                    root / ref.domain, (md_common.load(_pointer(root, ref.domain, sha)) or {}).get("stoplist_hash")
                    if _pointer(root, ref.domain, sha).is_file() else None)
                if blocked:
                    raise MasterRefError(f"{PROMOTION_BLOCKED} {ref.declared}: CURRENT names snapshot {sha}, "
                                         f"which may not be a current pointer: {blocked[1]}")
            resolution = "current"
        pointer = _pointer(root, ref.domain, sha)
        if not pointer.is_file():
            raise MasterRefError(f"{DANGLING_HASH} {ref.declared} resolves to snapshot {sha}, and "
                                 f"{_shown(pointer)} does not exist; a "
                                 "snapshot is named only once its pointer is in the content home")
        manifest = md_common.load(pointer)
        if manifest.get("snapshot_id") != sha or manifest.get("domain") != ref.domain:
            raise MasterRefError(f"{DANGLING_HASH} {ref.declared}: {pointer.name} is snapshot "
                                 f"{manifest.get('snapshot_id')} of domain {manifest.get('domain')!r}")
        entry = {"type": ref.type, "declared": ref.declared, "resolved_sha256": sha, "resolution": resolution,
                 "pointer_sha256": _sha256(pointer)}
        if current_sha:
            entry["current_sha256"] = current_sha
        out.append(entry)
    return out


#: Appended to `compile_provenance.note` ONLY on an artifact that carries the key, so no other artifact moves.
NOTE = (" master_snapshots (schema 6.3.32, FLEET-ADR-108 section 6.4) = one entry per type declaring "
        "master_data: the declared URI, resolved_sha256 (the MasterSnapshot id), resolution (pinned = the "
        "URI names the hash; current = resolved through references/masterdata/<domain>/CURRENT, whose "
        "sha256 is current_sha256), pointer_sha256 = sha256 of the snapshot pointer file; reproduction "
        "reuses the recorded hash.")


def parse_explicit(values: list[str] | None) -> dict[str, str]:
    """`--master-snapshot <domain>=<sha>` (repeatable) as {domain: sha}."""
    out: dict[str, str] = {}
    for raw in values or ():
        domain, sep, sha = str(raw).partition("=")
        if not sep or not re.fullmatch(r"[0-9a-f]{64}", sha.strip()) or not domain.strip():
            raise MasterRefError(f"{RECEIPT_MISMATCH} --master-snapshot {raw!r} is not <domain>=<64 hex>")
        out[domain.strip()] = sha.strip()
    return out
