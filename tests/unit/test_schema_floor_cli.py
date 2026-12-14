"""6.3.48 is the first public schema: `kgspin-blueprint compile` and `kgspin-blueprint lint` refuse an older bundle
by name, with one plain message, and a bundle with no valid version with its own message. 6.3.48 is accepted."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

import kgspin_blueprint as bp
from kgspin_blueprint import __main__ as cli

EXAMPLE = bp.example_bundle("twowiki", compiled=False)
SCHEMA = bp.schema_path("6.3.48")
OLDER = "this package reads bundles at schema 6.3.48 or newer; an older bundle is rebuilt on the current schema"
INVALID = "no valid bundle_schema_version"


def _bundle(tmp_path: Path, version: object, *, drop: bool = False) -> Path:
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    if drop:
        del doc["identity"]["bundle_schema_version"]
    else:
        doc["identity"]["bundle_schema_version"] = version
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


@pytest.mark.parametrize("version", ["6.3.47", "6.3.27", "6.3.9"])
def test_MUST_FAIL_lint_refuses_an_older_bundle_by_name(tmp_path, capsys, version):
    assert cli.main(["lint", str(_bundle(tmp_path, version))]) == 1
    out = capsys.readouterr().out
    assert "lint.schema_version.older" in out and OLDER in out and repr(version) in out
    assert "no schema at" not in out


@pytest.mark.parametrize("version", ["6.3.47", "6.3.27", "6.3.9"])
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


def test_6_3_48_is_accepted_by_both(tmp_path, capsys):
    assert cli.main(["lint", str(EXAMPLE)]) == 0
    assert "0 error(s)" in capsys.readouterr().out
    out_file = tmp_path / "bundle.json"
    assert cli.main(["compile", "--instance", str(EXAMPLE), "--output", str(out_file)]) == 0
    assert out_file.is_file()


def test_both_gates_read_the_version_the_same_way():
    from scripts.v63 import schema_floor
    assert schema_floor.declared_version({"identity": {"bundle_schema_version": "6.3.48"}}) == "6.3.48"
    assert schema_floor.declared_version({"bundle_schema_version": "6.3.48"}) == "6.3.48"
    assert schema_floor.declared_version({"identity": {"bundle_schema_version": "6.3.48"},
                                          "bundle_schema_version": "6.3.9"}) == "6.3.48"
    assert schema_floor.problem({"identity": {"bundle_schema_version": "6.3.48"}}) is None
    assert schema_floor.problem({"identity": {"bundle_schema_version": "6.3.47"}})[0] == "schema_version.older"
    assert schema_floor.problem({})[0] == "schema_version.invalid"
    assert re.fullmatch(r"\d+(\.\d+)+", schema_floor.FIRST_PUBLIC)


# -- the other commands that read a bundle refuse an older one the same way ---------------------------------------

@pytest.mark.parametrize("version", ["6.3.47", "6.3.27"])
@pytest.mark.parametrize("tool", ["surface", "bed_manifest", "ner_models"])
def test_every_bundle_reading_command_refuses_an_older_bundle(tool: str, version: str, tmp_path: Path, capsys) -> None:
    from scripts.v63 import bed_manifest, ner_models, surface

    bundle = _bundle(tmp_path, version)
    if tool == "surface":
        rc = surface.main(["--instance", str(bundle), "--dictionary", str(SCHEMA)])
    elif tool == "bed_manifest":
        rc = bed_manifest.main(["check", "--instance", str(bundle)])
    else:
        rc = ner_models.main(["check", str(bundle)])
    out = capsys.readouterr()
    assert rc != 0
    assert f"{tool}.schema_version.older" in out.out + out.err and OLDER in out.out + out.err
