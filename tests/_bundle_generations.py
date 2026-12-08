"""Which generation a bundle belongs to, for sweeps that assert one era's contract.

WHY THIS EXISTS. `references/bundles/domains/**` now holds two generations. The
v5-era bundles (`financial-v0.2.x`) carry `orchestration`, a top-level
`bundle_schema_version`, and the rest of the v5 loader contract. The v6.3
instance of record carries none of it — those fields were KILLED by the v6.3
schema, each with a migration-map disposition.

The v5-era sweeps were written when the directory held one generation, so they
assert their contract against every yaml they find. Pointed at a v6.3 instance
they report nine failures that all say the same thing: this artifact is not a v5
bundle. That is true and is not a defect.

THE RULE. A test that asserts the v5 loader contract runs over V5-ERA BUNDLES.
The CEO froze legacy as a baseline; applying a frozen baseline's contract to a
next-generation artifact tests nothing about either.

NARROW BY CONSTRUCTION. The split is read from the artifact's own declared
schema version, not from a filename or a hand-maintained exclusion list — an
exclusion list is how a real v5 bundle eventually gets skipped by accident.
"""

from __future__ import annotations

from pathlib import Path

import yaml

#: The generation boundary. Anything declaring 6.x or above is v6-era.
V6_MAJOR = 6


def declared_schema_version(path: Path) -> str:
    """The bundle's own `bundle_schema_version`, wherever it declares it.

    v5-era bundles put it at the top level; v6.3 moved it under `identity`, with
    the ruling that it heads the file. Both are read, because the point is what
    the artifact says it is.
    """
    try:
        doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (yaml.YAMLError, OSError):
        return ""
    if not isinstance(doc, dict):
        return ""
    top = doc.get("bundle_schema_version")
    if top is not None:
        return str(top)
    identity = doc.get("identity")
    if isinstance(identity, dict):
        return str(identity.get("bundle_schema_version", "") or "")
    return ""


def major(version: str) -> int:
    head = version.split(".")[0].strip() if version else ""
    return int(head) if head.isdigit() else 0


def is_v6_era(path: Path) -> bool:
    return major(declared_schema_version(path)) >= V6_MAJOR


def is_v5_era(path: Path) -> bool:
    """A bundle the v5 loader contract applies to.

    An UNDECLARED version counts as v5-era on purpose: the v5 sweeps predate the
    field being mandatory, and defaulting the other way would silently drop a
    real v5 bundle out of every guard that protects it.
    """
    return not is_v6_era(path)


def v5_era_only(paths) -> list[Path]:
    return [p for p in paths if is_v5_era(p)]
