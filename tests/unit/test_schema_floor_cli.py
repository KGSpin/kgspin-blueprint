"""6.3.57 is the schema floor: `kgspin-blueprint compile` and `kgspin-blueprint lint` refuse an older bundle
by name, with one plain message, a bundle with no valid version with its own message, and a bundle declaring a version
this package has no schema for (a newer one) with its own message, naming the versions it has."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

import kgspin_blueprint as bp
from kgspin_blueprint import __main__ as cli

EXAMPLE = bp.example_bundle("twowiki", compiled=False)
SCHEMA = bp.schema_path("6.3.57")
OLDER = "this package reads bundles at schema 6.3.57 or newer; an older bundle is rebuilt on the current schema"
INVALID = "no valid bundle_schema_version"
UNKNOWN = "a version this package has no schema for (schemas available: 6.3.54, 6.3.57)"


def _bundle(tmp_path: Path, version: object, *, drop: bool = False) -> Path:
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    if drop:
        del doc["identity"]["bundle_schema_version"]
    else:
        doc["identity"]["bundle_schema_version"] = version
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


@pytest.mark.parametrize("version", ["6.3.54", "6.3.52", "6.3.51", "6.3.50", "6.3.49", "6.3.48", "6.3.47", "6.3.27", "6.3.9"])
def test_MUST_FAIL_lint_refuses_an_older_bundle_by_name(tmp_path, capsys, version):
    assert cli.main(["lint", str(_bundle(tmp_path, version))]) == 1
    out = capsys.readouterr().out
    assert "lint.schema_version.older" in out and OLDER in out and repr(version) in out
    assert "no schema at" not in out


@pytest.mark.parametrize("version", ["6.3.54", "6.3.52", "6.3.51", "6.3.50", "6.3.49", "6.3.48", "6.3.47", "6.3.27", "6.3.9"])
def test_MUST_FAIL_compile_refuses_an_older_bundle_by_name(tmp_path, capsys, version):
    out_file = tmp_path / "out" / "bundle.json"
    assert cli.main(["compile", "--instance", str(_bundle(tmp_path, version)), "--output", str(out_file)]) != 0
    out = capsys.readouterr().out
    assert "compile.schema_version.older" in out and OLDER in out and repr(version) in out
    assert not out_file.exists()


@pytest.mark.parametrize("version, drop", [(None, True), ("", False), ("six", False), ("6.3.x", False)])
def test_MUST_FAIL_a_missing_or_malformed_version_has_its_own_message(tmp_path, capsys, version, drop):
    path = _bundle(tmp_path, version, drop=drop)
    assert cli.main(["lint", str(path)]) == 1
    out = capsys.readouterr().out
    assert "lint.schema_version.invalid" in out and INVALID in out and "schema_version.older" not in out
    assert cli.main(["compile", "--instance", str(path), "--output", str(tmp_path / "o.json")]) != 0
    out = capsys.readouterr().out
    assert "compile.schema_version.invalid" in out and INVALID in out and "schema_version.older" not in out


@pytest.mark.parametrize("version", ["6.3.58", "7.0.0", "6.4"])
def test_MUST_FAIL_a_version_with_no_schema_has_its_own_message_at_both_gates(tmp_path, capsys, version):
    path = _bundle(tmp_path, version)
    assert cli.main(["lint", str(path)]) == 1
    out = capsys.readouterr().out
    assert "lint.schema_version.unknown" in out and UNKNOWN in out and repr(version) in out
    assert "key.undeclared" not in out and "no schema at" not in out
    out_file = tmp_path / "out" / "bundle.json"
    assert cli.main(["compile", "--instance", str(path), "--output", str(out_file)]) != 0
    out = capsys.readouterr().out
    assert "compile.schema_version.unknown" in out and UNKNOWN in out and repr(version) in out
    assert "key.undeclared" not in out
    assert not out_file.exists()


def test_the_floor_is_accepted_by_both(tmp_path, capsys):
    assert cli.main(["lint", str(EXAMPLE)]) == 0
    assert "0 error(s)" in capsys.readouterr().out
    out_file = tmp_path / "bundle.json"
    assert cli.main(["compile", "--instance", str(EXAMPLE), "--output", str(out_file)]) == 0
    assert out_file.is_file()


def test_both_gates_read_the_version_the_same_way():
    from scripts.compiler import schema_floor
    assert schema_floor.declared_version({"identity": {"bundle_schema_version": "6.3.57"}}) == "6.3.57"
    assert schema_floor.declared_version({"bundle_schema_version": "6.3.57"}) == "6.3.57"
    assert schema_floor.declared_version({"identity": {"bundle_schema_version": "6.3.57"},
                                          "bundle_schema_version": "6.3.9"}) == "6.3.57"
    assert schema_floor.problem({"identity": {"bundle_schema_version": "6.3.56"}})[0] == "schema_version.older"
    assert schema_floor.problem({})[0] == "schema_version.invalid"
    assert schema_floor.problem({"identity": {"bundle_schema_version": "6.3.57"}}) is None
    assert schema_floor.problem({"identity": {"bundle_schema_version": "6.3.58"}})[0] == "schema_version.unknown"
    assert schema_floor.available() == ["6.3.54", "6.3.57"]
    assert re.fullmatch(r"\d+(\.\d+)+", schema_floor.FIRST_PUBLIC)


# -- the other commands that read a bundle refuse an older one the same way ---------------------------------------
