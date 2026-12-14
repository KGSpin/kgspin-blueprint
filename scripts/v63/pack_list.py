"""The artifact format of a bundle that names its language lists (schema >= 6.3.44).

From 6.3.44 a compiled artifact is `artifact_format` 4. At 6.3.48 the compiler includes no pack (core's list layer
resolves the lists a bundle names); this module answers only which format a declared schema version compiles to.
"""
from __future__ import annotations

MIN_VERSION = (6, 3, 44)
ARTIFACT_FORMAT_V4 = 4


def _vt(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in str(v).split(".") if x.isdigit())


def uses_pack_list(bundle_schema_version: str) -> bool:
    return _vt(bundle_schema_version) >= MIN_VERSION
