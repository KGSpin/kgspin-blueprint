"""The first public schema, and the one reading of a bundle's declared version every gate uses.

Schema 6.3.48 is the first public schema. Every command that reads a bundle (the compiler, the linter, the migration
tool, the surface check, the bed-manifest tool and the NER-model check) refuses a bundle that declares an older version,
by name and before anything else is read; an older bundle is rebuilt on the current schema. A bundle names its
version as `identity.bundle_schema_version` (a compiled artifact carries it at the top level, and that is read when
there is no `identity`).
"""

from __future__ import annotations

FIRST_PUBLIC_SCHEMA = (6, 3, 48)
FIRST_PUBLIC = "6.3.48"
OLDER = "schema_version.older"
INVALID = "schema_version.invalid"
OLDER_REFUSAL = ("this package reads bundles at schema 6.3.48 or newer; an older bundle is rebuilt on the current "
                 "schema")
INVALID_REFUSAL = ("no valid bundle_schema_version: a bundle names its schema as identity.bundle_schema_version, a "
                   "dotted version such as 6.3.48")


def declared_version(doc: object) -> str:
    """The version `doc` declares: `identity.bundle_schema_version`, else a top-level `bundle_schema_version`.

    The one reading: the compiler's own version gates read the version through this function, so a bundle the floor
    admits is at 6.3.48 or newer for every one of them."""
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


def problem(doc: object) -> tuple[str, str] | None:
    """`(code, message)` when `doc` cannot be read at this package's schemas, else None.

    `code` is `schema_version.invalid` for a missing or malformed version and `schema_version.older` for a version
    below 6.3.48; each gate prefixes it with its own name (`compile.`, `lint.`)."""
    declared = declared_version(doc)
    key = version_tuple(declared)
    if not key:
        return INVALID, f"{INVALID_REFUSAL} (found {declared!r})" if declared else INVALID_REFUSAL
    if key < FIRST_PUBLIC_SCHEMA:
        return OLDER, f"the bundle declares bundle_schema_version {declared!r}; {OLDER_REFUSAL}"
    return None


def refusal(tool: str, doc: object) -> str | None:
    """`"<tool>.schema_version.<older|invalid>: <message>"` when `doc` is refused, else None (for a command line)."""
    found = problem(doc)
    return None if found is None else f"{tool}.{found[0]}: {found[1]}"
