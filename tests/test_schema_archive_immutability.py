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
#: CURRENT at a time (the one `SCHEMA_V2` names). The current one may still be
#: changed here by pull request, because it is still being authored. Every
#: other one is frozen here, because it must NOT. A version bump moves an archive from the first regime to the
#: second — and the entry below is how that move is made explicit rather than
#: implied.
FROZEN_ARCHIVES: dict[str, str] = {
    # The current schema and the schema floor: the precision levers have no switch, and each of their settings has the level it
    # belongs to. 6.3.56 (2dbde523a6115bdfb200de2fdd28adb474cfc8989decd5611ba753f0cf189e1a) marked
    # `formation.list_unit_claim`, which the engine reads, `required:`, and 6.3.55
    # (c56f41e118b81b9b8a397d89fb3d0a6ca2db1e4f12ffc760d59ce6e6afb366c9) was the first to name every setting a bundle must
    # write with the value the bootstrap writes there. Neither is shipped any longer. 6.3.54 ships beside it as history.
    "v6.3.57.yaml": "af55a8b3ca5311d87d928e99ba36a81d3a2784a3411832e15a80e970061f418a",
    # 6.3.54 adds the stoplist's `match: last_word` to 6.3.53 and corrects the failure
    # codes of eleven of its fields
    # (12ccaef2dbeab7adbbb2781dc1dfbf0e377fd41e38b9e4842cb9ad8eb09288d4). 6.3.53 added the two licence weights to 6.3.52
    # (eaca7f52cde17c6883b1a47e2f88b563334d79037f793c525bffb4a0726ddd8d). 6.3.52 added the `construction` and
    # `agentic_proposal` cells and the licensing
    # window's four settings to 6.3.51 (894b54eb9b83fbc645656e82041969c4b998dc8bd0d280239da90d46643fc8c3). 6.3.51
    # added the experimental `relationships.<REL>.timeline` to 6.3.50
    # (521af21dcf451ab0e1e1fe2013c5ae326b65a7b3b1da7fecc5788e775abc0a0b). 6.3.50 moved the possessor's seat to `formation.possessor_seat` (it was
    # `seat_choice.possessive_seat`) and changed the refusals of `formation.possessive_is_rel_marker`, from 6.3.49
    # (a01ae742015b0d05548f07c642de2875a80653c780257c17f751e36853b6eb1c), which added the experimental fields to 6.3.48,
    # the first public schema of record (f2913ed8862ffca3d5351a93a0925b35755c74126d7639852faf2230b699ca31). None of those before
    # 6.3.54 is shipped; all remain in the repository's history. A published version's files are never edited; a change is a new
    # version. PUBLIC-CHECKSUMS.json records the same value, so a reader can verify the file.
    "v6.3.54.yaml": "d37ee764936c09a00334e20135f4f880d987167b6bb81c768af39c4500ac4aa5",
}

#: Artifacts in the archive that are NOT bundle-authoring schemas. They are
#: versioned and immutable like everything else on the shelf, but they have no
#: field table, so the "exactly one is current" rule does not apply to them.

#: Kept as a name because the v3.1 reconstruction tests below reference it.


def test_the_current_archive_is_not_frozen() -> None:
    """The lifecycle, asserted rather than assumed.

    The current version must NOT be in the frozen set — it may still be changed
    by pull request. A version that is both frozen and still being changed is a
    contradiction that would surface as a confusing failure the first time it
    moved.
    """
    from kgspin_interface.version import SCHEMA_V2

    assert f"v{SCHEMA_V2}.yaml" not in FROZEN_ARCHIVES, (
        f"v{SCHEMA_V2}.yaml is the CURRENT schema and must not be pinned as "
        "frozen history. Remove it from FROZEN_ARCHIVES."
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

    No file is exempt: an exemption here would be the first hole in the property that makes this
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
        "frozen archive — adding one needs a new schema version, not an edit."
    )
    for field_path, reason in AS_OF_FIELDS.items():
        assert len(reason) > 80, f"{field_path}: reason too thin to justify a mask"


# --- the v5 declaration ----------------------------------------------------


