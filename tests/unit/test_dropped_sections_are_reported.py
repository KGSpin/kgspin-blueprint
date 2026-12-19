"""A declared top-level section that reaches no run is reported, by `lint` (a WARN) and by `compile`, never silently.

`agentic` (the prompt text) is accepted by the schema and not carried into the compiled bundle, so before this a
bundle's `pre_prompt` vanished with `lint` at 0 findings and nothing printed by `compile`.
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, loader, schema_floor  # noqa: E402


def _with_agentic(tmp_path: Path) -> Path:
    source = (ROOT / "examples" / "twowiki.yaml").read_text(encoding="utf-8")
    assert "\nagentic:" not in source
    instance = tmp_path / "twowiki.yaml"
    instance.write_text(source + '\nagentic:\n  pre_prompt: "Never extract the narrator as a person."\n',
                        encoding="utf-8")
    return instance


def _run(main, argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue()


def test_MUST_FAIL_lint_warns_that_a_declared_agentic_section_reaches_no_run(tmp_path):
    code, printed = _run(conformance.main, [str(_with_agentic(tmp_path))])
    assert code == 0, printed
    assert "WARN" in printed and "`agentic` is declared and does not reach the compiled bundle" in printed, printed
    assert " 0 error(s), 1 finding(s)" in printed, printed


def test_MUST_FAIL_compile_prints_the_same_warning(tmp_path):
    out = tmp_path / "out.json"
    code, printed = _run(compile.main, ["--instance", str(_with_agentic(tmp_path)), "--output", str(out)])
    assert code == 0, printed
    assert "WARN top-level section `agentic` is declared and does not reach the compiled bundle" in printed, printed


def test_a_bundle_without_the_section_gets_no_warning():
    assert compile.dropped_section_warnings({"identity": {}}) == []
    assert compile.dropped_section_warnings({"agentic": {}}) == []


def test_MUST_FAIL_lint_called_directly_reports_a_file_that_does_not_load_as_its_error(tmp_path):
    source = ROOT / "examples" / "twowiki.yaml"
    doc = loader.load(source).data
    schema = schema_floor.archive_for(".".join(map(str, schema_floor.version_tuple(schema_floor.declared_version(doc)))))
    instance = tmp_path / "broken.yaml"
    instance.write_text("identity: {}\nidentity: {}\n", encoding="utf-8")  # the loader refuses it; nothing to repair
    findings = conformance.lint(instance, schema)
    assert [f.level for f in findings if "will not load" in f.message] == [conformance.ERROR], findings
