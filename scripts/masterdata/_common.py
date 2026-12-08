"""Shared readers for the master-data content home, `references/masterdata/<domain>/` (FLEET-ADR-108 section 2).

DOMAIN-GENERIC (CTO R57). Nothing here names a domain, a source program or a seat type: a domain is a
directory under the content root, and everything else is read from the files in it. The same code runs on
the content of record and on a synthetic fixture domain.

Read-only. No module in this package writes a content file.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
CONTENT_ROOT = REPO / "references" / "masterdata"
CONTRACTS = REPO / "references" / "contracts"

SCHEMAS = {
    "stoplist_status": CONTRACTS / "masterdata-stoplist-status.schema.json",
    "rules": CONTRACTS / "masterdata-rules.schema.json",
    "sources": CONTRACTS / "masterdata-sources.schema.json",
    "current": CONTRACTS / "masterdata-current.schema.json",
    "snapshot": CONTRACTS / "masterdata-snapshot.schema.json",
    "edit_log": CONTRACTS / "masterdata-edit-log.schema.json",
    "receipt": CONTRACTS / "masterdata-promotion-receipt.schema.json",
    "current_v2": CONTRACTS / "masterdata-current-v2.schema.json",
    "binding_service": CONTRACTS / "masterdata-binding-service.schema.json",
}

#: The status sidecar's suffix: `<stoplist>.json` is described by `<stoplist>.status.json`.
STATUS_SUFFIX = ".status.json"
#: The per-domain pointer file and the snapshot pointer layout.
CURRENT_FILE = "CURRENT"
SNAPSHOTS_DIR = "snapshots"
RECEIPTS_DIR = "receipts"
MANIFEST_SUFFIX = ".manifest.json"
#: A snapshot pointer is a manifest of hashes and counts. Records stay off-repo (ADR section 2): a pointer
#: larger than this is refused, whatever it carries.
MAX_POINTER_BYTES = 64 * 1024
#: Use names a status sidecar can refuse (the stoplist-status contract's enum).
USE_CURRENT_POINTER = "current_pointer"


def sha256_file(path: Path | str) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_tokens(tokens) -> str:
    """The token-list digest the source declaration states: sha256 of the sorted list as compact JSON."""
    return hashlib.sha256(json.dumps(sorted(tokens), separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def load(path: Path | str):
    """A JSON or YAML content file (CURRENT is JSON without an extension)."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix in (".yaml", ".yml"):
        return yaml.safe_load(text)
    return json.loads(text)


def schema_problems(doc, which: str, where: str, key: str) -> list[str]:
    """Every JSON-Schema violation of `doc` against contract `which`, as `<key> <where>: <message>`."""
    try:
        import jsonschema
    except ImportError:  # pragma: no cover - dev dependency (pyproject `dev`)
        return [f"{key} {where}: jsonschema is not installed; the contract cannot be checked "
                "(pip install -e '.[dev]')"]
    schema = json.loads(SCHEMAS[which].read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    out = []
    for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path)):
        at = "/".join(str(p) for p in err.absolute_path) or "<root>"
        out.append(f"{key} {where} at {at}: {err.message}")
    return out


def domains(root: Path | str) -> list[Path]:
    """The domain directories under a content root (any directory whose name is a lower_snake segment)."""
    root = Path(root)
    return sorted(p for p in root.iterdir()
                  if p.is_dir() and p.name[:1].isalpha() and p.name == p.name.lower()
                  and all(c.isalnum() or c == "_" for c in p.name))


def rel(path: Path, root: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve().parent))
    except ValueError:
        return str(path)
