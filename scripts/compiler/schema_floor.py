"""The first public schema, and the one reading of a bundle's declared version every gate uses.

Schema 6.3.55 is the schema floor (6.3.48 was the first public schema): it is the first schema that names every setting
a bundle must write, and the compiler fills none in. Both commands that read a bundle (the compiler and the linter)
refuse a bundle that declares an older version, by name and before anything else is read; an older bundle is rebuilt on the current schema. A bundle that declares
a version this package has no schema file for (a newer one) is refused the same way, with its own message. A bundle names its
version as `identity.bundle_schema_version` (a compiled artifact carries it at the top level, and that is read when
there is no `identity`).
"""

from __future__ import annotations

import re
from pathlib import Path

FIRST_PUBLIC_SCHEMA = (6, 3, 55)
FIRST_PUBLIC = "6.3.55"
OLDER = "schema_version.older"
INVALID = "schema_version.invalid"
UNKNOWN = "schema_version.unknown"
OLDER_REFUSAL = ("this package reads bundles at schema 6.3.55 or newer; an older bundle is rebuilt on the current "
                 "schema")
INVALID_REFUSAL = ("no valid bundle_schema_version: a bundle names its schema as identity.bundle_schema_version, a "
                   "dotted version such as 6.3.55")

#: The schema files, one per version: `references/schemas/v<version>.yaml`.
ARCHIVE = Path(__file__).resolve().parents[2] / "references" / "schemas"


class SchemaDefect(ValueError):
    """A schema file that does not declare what a gate needs from it. Named, with what is missing."""


def archive_for(version: str, archive_dir: Path | str = ARCHIVE) -> Path:
    """The schema file of `version`."""
    return Path(archive_dir) / f"v{version}.yaml"


def available(archive_dir: Path | str = ARCHIVE) -> list[str]:
    """The versions this package has a schema file for, oldest first."""
    found = [m.group(1) for p in Path(archive_dir).glob("v*.yaml")
             if (m := re.fullmatch(r"v(\d+(?:\.\d+)+)\.yaml", p.name))]
    return sorted(found, key=version_tuple)


def declared_version(doc: object) -> str:
    """The version `doc` declares: `identity.bundle_schema_version`, else a top-level `bundle_schema_version`.

    The one reading: the compiler's own version gates read the version through this function, so a bundle the floor
    admits is at 6.3.55 or newer for every one of them."""
    if not isinstance(doc, dict):
        return ""
    identity = doc.get("identity")
    identity = identity if isinstance(identity, dict) else {}
    return str(identity.get("bundle_schema_version") or doc.get("bundle_schema_version") or "")


def version_tuple(raw: object) -> tuple[int, ...]:
    """`(6, 3, 48)` for "6.3.48"; `()` when it is not a dotted run of integers."""
    parts = []
    for piece in str(raw or "").split("."):
        try:
            parts.append(int(piece))
        except ValueError:
            return ()
    return tuple(parts)


def problem(doc: object, archive_dir: Path | str = ARCHIVE) -> tuple[str, str] | None:
    """`(code, message)` when `doc` cannot be read at this package's schemas, else None.

    `code` is `schema_version.invalid` for a missing or malformed version, `schema_version.older` for a version
    below 6.3.55, and `schema_version.unknown` for a version at or above it with no schema file in `archive_dir`;
    each gate prefixes it with its own name (`compile.`, `lint.`)."""
    declared = declared_version(doc)
    key = version_tuple(declared)
    if not key:
        return INVALID, f"{INVALID_REFUSAL} (found {declared!r})" if declared else INVALID_REFUSAL
    if key < FIRST_PUBLIC_SCHEMA:
        return OLDER, f"the bundle declares bundle_schema_version {declared!r}; {OLDER_REFUSAL}"
    if not archive_for(".".join(map(str, key)), archive_dir).is_file():
        return UNKNOWN, (f"the bundle declares bundle_schema_version {declared!r}, a version this package has no "
                         f"schema for (schemas available: {', '.join(available(archive_dir)) or 'none'})")
    return None


def refusal(tool: str, doc: object) -> str | None:
    """`"<tool>.schema_version.<older|invalid|unknown>: <message>"` when `doc` is refused, else None (for a command line)."""
    found = problem(doc)
    return None if found is None else f"{tool}.{found[0]}: {found[1]}"
