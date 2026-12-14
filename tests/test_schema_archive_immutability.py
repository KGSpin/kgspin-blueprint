"""The archive is immutable and additive — pinned, not merely asserted.

The archive rule: "every schema version lives permanently in
the directory; new versions ADD files, never replace." A rule stated only in
prose is a rule that gets broken by someone in a hurry, so the frozen
reconstruction is pinned by content hash and the archive's shape is checked
structurally.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

ARCHIVE_DIR = REPO_ROOT / "references" / "schemas"

#: Every SUPERSEDED archive, pinned by content hash.
#:
#: This is the whole enforcement of "read-only history". If one of these fails,
#: the file changed — and the only correct response is to restore it, never to
#: update the pin. Rewriting an archived version changes, retroactively, what
#: every artifact already stamped with that version MEANT.
#:
#: THE LIFECYCLE, which is the thing to understand here: exactly one archive is
#: CURRENT at a time (the one `SCHEMA_V2` names). The current one is
#: regenerated and byte-compared by tests/test_schema_export_reproducible.py,
#: because it must track its inputs. Every other one is frozen here, because it
#: must NOT. A version bump moves an archive from the first regime to the
#: second — and the entry below is how that move is made explicit rather than
#: implied.
FROZEN_ARCHIVES: dict[str, str] = {
    # The one schema this package ships, and the first public schema of record. This release re-issued 6.3.48 with
    # documentation text changed (no field, type, default or allowed value changed), so its hash differs from the
    # file shipped in 0.2.0; from this release on its files are never edited. PUBLIC-CHECKSUMS.json records the
    # same value and the hash of the record it was exported from.
    "v6.3.48.yaml": "f0329576246bf35547ebdfd5fbc9f9f34f7bb4c55fa7d0039b9ce99f4613eedb",
}

#: Artifacts in the archive that are NOT bundle-authoring schemas. They are
#: versioned and immutable like everything else on the shelf, but they have no
#: field table, so the "exactly one is current" rule does not apply to them.

#: Kept as a name because the v3.1 reconstruction tests below reference it.


def test_the_current_archive_is_not_frozen() -> None:
    """The lifecycle, asserted rather than assumed.

    The current version must NOT be in the frozen set — it is regenerated and
    byte-compared against its inputs instead. A version that is both frozen and
    regenerated is a contradiction that would surface as a confusing double
    failure the first time an input moved.
    """
    from kgspin_interface.version import SCHEMA_V2

    assert f"v{SCHEMA_V2}.yaml" not in FROZEN_ARCHIVES, (
        f"v{SCHEMA_V2}.yaml is the CURRENT schema and must not be pinned as "
        "frozen history. Remove it from FROZEN_ARCHIVES; "
        "test_schema_export_reproducible.py covers the current version."
    )


def test_every_archive_is_either_current_or_frozen() -> None:
    """No archive may sit in neither regime.

    An archive that is not the current version and not pinned is one nobody
    would notice being edited — which is the exact failure this directory
    exists to prevent, reintroduced one level up.
    """
    from kgspin_interface.version import SCHEMA_V2

    current = f"v{SCHEMA_V2}.yaml"
    unaccounted = sorted(
        p.name
        for p in ARCHIVE_DIR.glob("v*.yaml")
        if p.name != current and p.name not in FROZEN_ARCHIVES
    )
    # Non-schema artifacts are covered by FROZEN_ARCHIVES like everything else;
    # they simply can never be the `current` one.
    assert not unaccounted, (
        f"archive file(s) neither current nor frozen: {', '.join(unaccounted)}. "
        "Add each to FROZEN_ARCHIVES with its sha256 and the release that issued "
        "it."
    )


def test_every_frozen_archive_hashes_to_its_pin() -> None:
    """The pins are checked, not only declared: every pinned archive is on disk and its bytes hash to its pin."""
    for name, pin in sorted(FROZEN_ARCHIVES.items()):
        path = ARCHIVE_DIR / name
        assert path.is_file(), f"{name} is pinned but not in the archive"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == pin, (
            f"{name} no longer hashes to its pin. From this release on, a published schema version's files are never "
            "edited: restore the file, and publish any change as a new version in a new file.")


def test_the_pins_agree_with_public_checksums() -> None:
    """PUBLIC-CHECKSUMS.json and FROZEN_ARCHIVES declare the same sha256 for every schema they both name."""
    import json

    files = json.loads((ARCHIVE_DIR / "PUBLIC-CHECKSUMS.json").read_text(encoding="utf-8"))["files"]
    for name, pin in FROZEN_ARCHIVES.items():
        assert files[name]["sha256"] == pin, name
    for name, rec in files.items():
        assert hashlib.sha256((ARCHIVE_DIR / name).read_bytes()).hexdigest() == rec["sha256"], name


def test_archive_holds_one_file_per_version_and_nothing_else() -> None:
    stems = sorted(p.name for p in ARCHIVE_DIR.glob("*.yaml"))
    assert stems, "the schema archive is empty"
    for name in stems:
        assert name.startswith("v") and name.endswith(".yaml"), (
            f"{name} is not a v<version>.yaml archive entry. The archive holds "
            "versioned artifacts and nothing else; put prose in README.md."
        )


def test_every_archived_version_declares_the_version_its_filename_claims() -> None:
    """Filename and content must agree — the loader resolves by filename.

    Covers the declaration too: `v5-declaration.yaml` declares
    `schema_version: 5-declaration`, so the rule holds without an exemption.
    An exemption here would be the first hole in the property that makes this
    directory trustworthy.
    """
    for path in sorted(ARCHIVE_DIR.glob("v*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        expected = path.name[1:-5]
        assert doc["schema_version"] == expected, (
            f"{path.name} declares schema_version={doc['schema_version']!r}. "
            "A filename that disagrees with its content is worse than no "
            "archive: the loader resolves by filename."
        )


AS_OF_FIELDS: dict[str, str] = {
    "fields.<name>.consumption_as_of_reconstruction.read_site_count": (
        "read from kgspin-core's LIVE read-site registry. The archive itself "
        "carries the caveat — 'Dated <reconstruction date>, NOT dated to version "
        "3.1' — so the file already declares this value as-of. It moves whenever "
        "core gains or loses a read site, which has nothing to do with 3.1."
    ),
    "relationship_to_current.fields_added_since_3_1": (
        "computed against the CURRENT kgspin-interface Bundle, so it grows with "
        "every field the interface adds. `cross_hub_linking_prompt` appearing "
        "here is the 0.19.0 -> 0.41.0 interface bump, not a change to 3.1."
    ),
}


def test_the_as_of_mask_is_narrow_and_explained() -> None:
    """A mask is a hole unless something holds its edges.

    Two fields, named, each with a reason. Widening this set is how a real drift
    would get hidden, so the count is asserted: adding a third is a deliberate
    act that fails here first.
    """
    assert len(AS_OF_FIELDS) == 2, (
        "AS_OF_FIELDS changed. Every entry suspends byte-equality for part of a "
        "frozen archive — adding one needs a ruling, not a commit."
    )
    for field_path, reason in AS_OF_FIELDS.items():
        assert len(reason) > 80, f"{field_path}: reason too thin to justify a mask"


# --- the v5 declaration ----------------------------------------------------


