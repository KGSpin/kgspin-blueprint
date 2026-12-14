"""The migration mechanism works for steps after 6.3.48, exercised with a synthetic step declared in this test.

No step after 6.3.48 ships yet (`VERSION_STEPS` is empty), so the mechanism a later schema version will use is
checked here with a step onto a made-up 6.3.49 whose archived dictionary deprecates one key: the key is stripped,
both versions move, the provenance note is written, and nothing else in the document changes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import migration  # noqa: E402

STEP = migration.VersionStep(frm="6.3.48", to="6.3.49", why="test step", ruling="declared in this test")


@pytest.fixture()
def archive(tmp_path):
    arch = tmp_path / "archive"
    arch.mkdir()
    entry = {"key": "old_knob", "path": "relationships.<REL_NAME>.old_knob", "since": "6.3.49",
             "legal_through": "6.3.48", "disposition": "DEPRECATED (test)", "reason": "a key this test retires",
             "ruling": "declared in this test"}
    (arch / "v6.3.49.yaml").write_text(yaml.safe_dump({"legacy_key_index": {"deprecated": [entry]}}),
                                       encoding="utf-8")
    return arch


def _instance(tmp_path, version="6.3.48"):
    doc = {"identity": {"name": "t", "bundle_schema_version": version, "domain_version": version},
           "relationships": {"r1": {"definition": "d", "old_knob": 3}, "r2": {"definition": "e"}}}
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False, width=migration.DUMP_WIDTH), encoding="utf-8")
    return path


def test_a_step_after_6_3_48_strips_the_deprecated_key_and_nothing_else(tmp_path, archive):
    result = migration.apply_step(_instance(tmp_path), STEP, archive_dir=archive)
    doc = result.document
    assert doc["identity"]["bundle_schema_version"] == doc["identity"]["domain_version"] == "6.3.49"
    assert doc["relationships"] == {"r1": {"definition": "d"}, "r2": {"definition": "e"}}
    assert result.deprecated_keys == ("old_knob",) and len(result.stripped) == 1
    assert "6.3.48 -> 6.3.49" in doc["identity"]["provenance"]["authored_by"]


def test_step_to_finds_a_declared_step(monkeypatch):
    monkeypatch.setattr(migration, "VERSION_STEPS", (STEP,))
    assert migration.step_to("6.3.49") is STEP


def test_MUST_FAIL_a_step_refuses_an_instance_at_another_version(tmp_path, archive):
    with pytest.raises(migration.MigrationError, match="rebuilt on the current schema"):
        migration.apply_step(_instance(tmp_path, "6.3.47"), STEP, archive_dir=archive)


def test_MUST_FAIL_asking_for_6_3_48_says_there_is_nothing_to_migrate():
    with pytest.raises(migration.MigrationError, match="nothing to migrate"):
        migration.step_to("6.3.48")
