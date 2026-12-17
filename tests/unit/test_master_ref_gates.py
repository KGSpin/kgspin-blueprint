"""A master reference must be a pinned sha256 reference, `master/<domain>/<set>@sha256-<64 hex>`. The linter and the
compiler read it through one function (`scripts/compiler/master_ref.py::problems`), so both refuse `@current` and any
named version with the same code and text, and both accept a pinned reference."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

import kgspin_blueprint as bp
from kgspin_blueprint import __main__ as cli

EXAMPLE = bp.example_bundle("twowiki", compiled=False)
PINNED = "master/lorem/company@sha256-bb8840565fa302f279a54395e45620cfd6810a47d5914d0fafac3b2be466494a"
REFUSED = "validator.master_data.version"


def _bundle(tmp_path: Path, reference: str) -> Path:
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    doc["ontology"]["PERSON"]["INDIVIDUAL_PERSON"]["master_data"] = reference
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


@pytest.mark.parametrize("tag", ["current", "v3", "2026-09"])
def test_MUST_FAIL_lint_and_compile_refuse_an_unpinned_reference_alike(tmp_path, capsys, tag):
    path = _bundle(tmp_path, f"master/lorem/company@{tag}")
    assert cli.main(["lint", str(path)]) == 1
    lint_lines = [line for line in capsys.readouterr().out.splitlines() if REFUSED in line]
    out_file = tmp_path / "out.json"
    assert cli.main(["compile", "--instance", str(path), "--output", str(out_file)]) != 0
    compile_out = capsys.readouterr().out
    assert not out_file.exists()
    assert len(lint_lines) == 1
    # the same refusal text, word for word, at both gates
    refusal = lint_lines[0][lint_lines[0].index(REFUSED):]
    assert refusal in compile_out
    assert "current_unset" not in compile_out


def test_a_pinned_reference_passes_both_gates(tmp_path, capsys):
    path = _bundle(tmp_path, PINNED)
    assert cli.main(["lint", str(path)]) == 0
    assert REFUSED not in capsys.readouterr().out
    out_file = tmp_path / "out.json"
    assert cli.main(["compile", "--instance", str(path), "--output", str(out_file)]) == 0
    assert out_file.is_file()
