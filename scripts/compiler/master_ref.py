"""A domain type's master reference, `ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.master_data`: the one reader both gates
share, and its resolution at compile.

    master/<domain>/<set>@sha256-<64 hex>     pinned to references/masterdata/<domain>/snapshots/<id>.manifest.json

REFUSED AT BOTH GATES (`problems`, read by `Conformance` and by `compile`):

  validator.master_data.shape     the URI is not `master/<domain>/<set>@<tag>` (one domain, one set segment)
  validator.master_data.version   the tag is not `sha256-<64 lowercase hex>` (`@current` and every named version
                                  are refused: a master reference is a pinned sha256 reference)
  validator.master_data.domain    `<domain>` is not a directory under references/masterdata/

RESOLVED AT COMPILE (`resolve`): every declared reference becomes one `compile_provenance.master_snapshots` entry
{type, declared, resolved_sha256, resolution: pinned, pointer_sha256}, sorted by type; `pointer_sha256` is the sha256
of the snapshot pointer file's bytes (the manifest the hash names). Refused at compile:

  compile.master_data.dangling_hash     the hash names no snapshot pointer, or a pointer of another snapshot or domain

DOMAIN-GENERIC: a domain is a directory; nothing here names one.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import model_labels as model_labels_mod

SLOT = "master_data"
PROVENANCE_KEY = "master_snapshots"
RULING = "a master reference names its snapshot by hash"

BAD_SHAPE = "validator.master_data.shape"
BAD_VERSION = "validator.master_data.version"
BAD_DOMAIN = "validator.master_data.domain"
DANGLING_HASH = "compile.master_data.dangling_hash"

REPO = Path(__file__).resolve().parents[2]
CONTENT_ROOT = REPO / "references" / "masterdata"
SNAPSHOTS_DIR = "snapshots"
MANIFEST_SUFFIX = ".manifest.json"

_REF = re.compile(r"^master/(?P<domain>[a-z][a-z0-9_]*)/(?P<set>[a-z][a-z0-9_]*)@(?P<tag>.*)$")
_HASH_TAG = re.compile(r"^sha256-(?P<sha>[0-9a-f]{64})$")


class MasterRefError(ValueError):
    """A master reference compile cannot resolve."""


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


def declared(doc: dict) -> list[tuple[str, str]]:
    """(type, declared master_data value) for every domain type that declares one, sorted by type."""
    return sorted((name, spec[SLOT]) for _, name, spec in model_labels_mod.types(doc) if SLOT in spec)


def _parse(type_name: str, raw: object, root: Path) -> tuple[Ref | None, list[str]]:
    where = f"ontology.<{type_name}>.{SLOT}"
    m = _REF.match(raw) if isinstance(raw, str) else None
    if m is None:
        return None, [f"{BAD_SHAPE} {where} is {raw!r}; a master reference is "
                      "master/<domain>/<set>@sha256-<64 hex>"]
    out: list[str] = []
    tag = m.group("tag")
    if not _HASH_TAG.match(tag):
        out.append(f"{BAD_VERSION} {where} is {raw!r}; the tag {tag!r} is not `sha256-<64 lowercase hex>` "
                   "(`current` and every named version are refused: name the snapshot by hash)")
    if not (Path(root) / m.group("domain")).is_dir():
        domains = sorted(p.name for p in Path(root).iterdir() if p.is_dir()) if Path(root).is_dir() else []
        out.append(f"{BAD_DOMAIN} {where} is {raw!r}; domain {m.group('domain')!r} has no directory under "
                   f"references/masterdata/ ({domains})")
    return Ref(type_name, raw, m.group("domain"), m.group("set"), tag), out


def problems(doc: dict, *, content_root: Path | str = CONTENT_ROOT) -> list[str]:
    """Everything either gate refuses for the master references."""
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


def resolve(doc: dict, *, content_root: Path | str = CONTENT_ROOT) -> list[dict]:
    """The `compile_provenance.master_snapshots` entries for this instance, or [] when no type declares master data."""
    root = Path(content_root)
    out: list[dict] = []
    for type_name, raw in declared(doc):
        ref, bad = _parse(type_name, raw, root)
        if bad:
            raise MasterRefError("; ".join(bad))
        sha = ref.pinned_sha  # never None here: `problems` refuses every tag that is not a sha256 reference
        pointer = root / ref.domain / SNAPSHOTS_DIR / f"{sha}{MANIFEST_SUFFIX}"
        if not pointer.is_file():
            raise MasterRefError(f"{DANGLING_HASH} {ref.declared} resolves to snapshot {sha}, and "
                                 f"{_shown(pointer)} does not exist; a "
                                 "snapshot is named only once its pointer is in the content home")
        manifest = json.loads(pointer.read_text(encoding="utf-8"))
        if manifest.get("snapshot_id") != sha or manifest.get("domain") != ref.domain:
            raise MasterRefError(f"{DANGLING_HASH} {ref.declared}: {pointer.name} is snapshot "
                                 f"{manifest.get('snapshot_id')} of domain {manifest.get('domain')!r}")
        out.append({"type": ref.type, "declared": ref.declared, "resolved_sha256": sha, "resolution": "pinned",
                    "pointer_sha256": _sha256(pointer)})
    return out
