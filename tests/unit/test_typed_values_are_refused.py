"""A value the schema types is checked against its type, and both commands refuse the same bundles.

Each case mutates one node of `examples/financial.yaml` and runs `lint` and `compile` in process: `lint` must exit 1
and `compile` exit 2 with the same finding, nothing written, no traceback. The rules are general (one per behaviour,
read from the schema's declared types), so the cases are examples of each rule, not a list of special cases:

- a null or a list where the schema declares keys is `shape.mismatch`;
- a record's required keys (written without `?`) must be present, and each field and each map value must fit its
  declared type (`value.invalid`), as the engine requires when it reads the bundle: an evidence-weight cell is a
  number in [0, 1], `{value, lineage?}` with a lineage the engine knows, or exactly `{table: <URI>}`; a seat-choice
  weight is a number >= 0 (or `{value}`), negative only where the schema says any sign;
- each form the engine's reader of a node accepts is accepted by both commands, and a null under an optional key is
  that key absent (it compiles to the bundle without the key);
- what a later compile stage refuses, `lint` reports too;
- a failed carry assertion is a refusal (exit 2, nothing written).
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance

SOURCE = ROOT / "examples" / "financial.yaml"
_Loader = yaml.SafeLoader
_Dumper = yaml.SafeDumper
_DOC: list = []

CELL = ("ontology", "ORG", "COMPANY", "evidence_weights", "anchor")
SEAT = ("relationship_defaults", "seat_choice", "weights", "role")


def _doc() -> dict:
    if not _DOC:
        _DOC.append(yaml.load(SOURCE.read_text(encoding="utf-8"), Loader=_Loader))
    return copy.deepcopy(_DOC[0])


def _write(tmp_path: Path, doc: dict) -> Path:
    out = tmp_path / SOURCE.name
    out.write_text(yaml.dump(doc, Dumper=_Dumper, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def _set(doc: dict, path: tuple, value) -> dict:
    node = doc
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = value
    return doc


def _run(main, argv) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = main(argv)
    return rc, buf.getvalue()


def _both(tmp_path: Path, instance: Path) -> tuple[str, str]:
    """Lint and compile one bundle that must be refused; return both outputs."""
    target = tmp_path / "out" / "bundle.json"
    lint_rc, lint_out = _run(conformance.main, [str(instance)])
    compile_rc, compile_out = _run(compile.main, ["--instance", str(instance), "--output", str(target)])
    assert "Traceback" not in lint_out + compile_out
    assert conformance.INTERNAL not in lint_out + compile_out
    assert (lint_rc, compile_rc) == (1, 2), (lint_out[-1500:], compile_out[-1500:])
    assert "REFUSING to compile" in compile_out and not target.exists()
    return lint_out, compile_out


# -- a null or a list where the schema declares keys ---------------------------------------------------------------

def test_MUST_FAIL_a_null_relationship_is_a_shape_mismatch(tmp_path):
    """`relationships.holds_position_at: null` used to crash both commands (the direction rule read the null)."""
    lint_out, compile_out = _both(tmp_path, _write(tmp_path, _set(_doc(), ("relationships", "holds_position_at"), None)))
    expected = (f"{conformance.SHAPE}: `relationships.holds_position_at` must be a mapping (the schema declares the "
                "keys under it); found null")
    assert expected in lint_out and expected in compile_out


def test_MUST_FAIL_a_list_of_relationships_is_a_shape_mismatch(tmp_path):
    """`relationships: ["x"]` used to crash inside the check (the bind rule read the list)."""
    lint_out, compile_out = _both(tmp_path, _write(tmp_path, _set(_doc(), ("relationships",), ["x"])))
    expected = (f"{conformance.SHAPE}: `relationships` must be a mapping (the schema declares the keys under it); "
                "found a list")
    assert expected in lint_out and expected in compile_out


# -- required keys and declared value types ------------------------------------------------------------------------

@pytest.mark.parametrize("cell, says", [
    ({"lineage": "measured"}, "must hold `value`"),
    ({}, "must hold `value`"),
    ({"table": "not a uri"}, "field `table`: not a URI"),
    ("calib/x@1", "found a string 'calib/x@1'"),
    ({"value": 2.0}, "field `value`: declared 0.0-1.0, found 2.0"),
    ({"lineage": "guess", "value": 1.0}, "field `lineage`: 'guess' not in enum"),
], ids=["lineage-only", "empty", "table-not-a-uri", "bare-string", "value-out-of-range", "unknown-lineage"])
def test_MUST_FAIL_an_evidence_weight_cell_outside_its_declared_type_is_refused(tmp_path, cell, says):
    lint_out, compile_out = _both(tmp_path, _write(tmp_path, _set(_doc(), CELL, cell)))
    head = f"{conformance.VALUE_INVALID}: `{'.'.join(CELL)}` "
    for out in (lint_out, compile_out):
        assert head in out and says in out, out[-1500:]


@pytest.mark.parametrize("weight, says", [(-1, "found an integer -1"), ("high", "found a string 'high'")],
                         ids=["negative", "word"])
def test_MUST_FAIL_a_seat_weight_outside_its_declared_type_is_refused(tmp_path, weight, says):
    lint_out, compile_out = _both(tmp_path, _write(tmp_path, _set(_doc(), SEAT, weight)))
    head = f"{conformance.VALUE_INVALID}: `{'.'.join(SEAT)}` must be float >= 0"
    for out in (lint_out, compile_out):
        assert head in out and says in out, out[-1500:]


BUNDLES = {"financial": ROOT / "examples" / "financial.yaml", "twowiki": ROOT / "examples" / "twowiki.yaml",
           "lorem": ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml"}
_SOURCES: dict = {}
MLD = CELL[:-1] + ("model_label_drop",)
REL_CELL = ("relationships", "directed_by", "evidence_weights", "anchor")
WINDOW = ("relationship_defaults", "seat_choice", "sentence_window")

#: Each form the engine reads, as (bundle, path, value). Every one is read by the engine's own reader of that node (the
#: type-evidence calibrator, the relationship collapse, the seat-choice reader, the null-prior and list-vote readers,
#: the contradictor and formation readers); a `None` value is a null under an optional key, which is that key absent.
ENGINE_READS = [
    ("financial", CELL, 0.4),
    ("financial", CELL, 1),
    ("financial", CELL, {"value": 0.4}),
    ("financial", CELL, {"value": 1, "lineage": "bootstrap"}),
    ("financial", CELL, {"value": 0.4, "lineage": "measured"}),
    ("financial", CELL, {"value": 0.4, "lineage": "universal_row"}),
    ("financial", CELL, {"value": 0.4, "lineage": None}),
    ("financial", CELL, {"table": "calib/finance_anchor@1"}),
    ("financial", MLD, {"LAW": 0.5}),
    ("financial", MLD, {"LAW": 1}),
    ("financial", MLD, {"LAW": -0.5}),
    ("financial", MLD, {"LAW": {"value": 0.5}}),
    ("financial", MLD, {"LAW": {"value": 0.5, "lineage": "universal_row"}}),
    ("financial", MLD, {"LAW": None}),
    ("financial", SEAT, 0),
    ("financial", SEAT, 2.5),
    ("financial", SEAT, {"value": 0.5}),
    ("financial", SEAT[:-1] + ("co_member",), -0.5),
    ("financial", WINDOW + ("anchor",), {"value": 0}),
    ("financial", ("relationships", "acquired", "contradictors"), ["assets"]),
    ("financial", ("scenarios",), None),
    ("twowiki", REL_CELL, 1.0),
    ("twowiki", REL_CELL, 1),
    ("twowiki", REL_CELL, {"value": 1.0}),
    ("twowiki", REL_CELL, {"value": 1.0, "lineage": "universal_row"}),
    ("lorem", ("identity_resolution", "null_prior", "weight"), {"value": 0.5}),
    ("lorem", ("identity_resolution", "null_prior", "weight"), {"value": 0.5, "lineage": "universal_row"}),
    ("lorem", ("list_vote",), {"min_margin": 0.5}),
    ("lorem", ("list_vote",), {"min_margin": {"value": 0.5}}),
]


def _bundle(name: str) -> dict:
    if name not in _SOURCES:
        _SOURCES[name] = yaml.load(BUNDLES[name].read_text(encoding="utf-8"), Loader=_Loader)
    return copy.deepcopy(_SOURCES[name])


def _without(doc: dict, path: tuple) -> dict:
    node = doc
    for part in path[:-1]:
        node = node[part]
    node.pop(path[-1], None)
    return doc


def _compiled(tmp_path: Path, doc: dict, name: str, tag: str) -> dict:
    folder = tmp_path / tag
    folder.mkdir()
    instance = folder / BUNDLES[name].name
    instance.write_text(yaml.dump(doc, Dumper=_Dumper, sort_keys=False, allow_unicode=True), encoding="utf-8")
    target = folder / "bundle.json"
    lint_rc, lint_out = _run(conformance.main, [str(instance)])
    compile_rc, compile_out = _run(compile.main, ["--instance", str(instance), "--output", str(target)])
    assert "Traceback" not in lint_out + compile_out
    assert (lint_rc, compile_rc) == (0, 0), (lint_out[-1500:], compile_out[-1500:])
    artifact = json.loads(target.read_text(encoding="utf-8"))
    artifact.pop("compile_provenance", None)
    return artifact


#: A null under a setting every bundle writes is that setting not written.
REQUIRED_NULLS = [SEAT, WINDOW + ("anchor",), WINDOW, ("relationships", "offers", "seat_choice"),
                  ("relationships", "competes_with", "formation")]


@pytest.mark.parametrize("path", REQUIRED_NULLS, ids=lambda p: ".".join(p[-2:]))
def test_MUST_FAIL_a_null_under_a_required_setting_is_that_setting_missing(tmp_path, path):
    for out in _both(tmp_path, _write(tmp_path, _set(_bundle("financial"), path, None))):
        assert "is not written" in out and ".".join(path) in out


@pytest.mark.parametrize("name, path, value", ENGINE_READS,
                         ids=[f"{n}:{'.'.join(p[-2:])}={v!r}" for n, p, v in ENGINE_READS])
def test_the_declared_types_admit_what_the_engine_admits(tmp_path, name, path, value):
    """The accepting side of the same rules: each form the engine reads (`ENGINE_READS`) is accepted by `lint`
    (exit 0) and compiled by `compile` (exit 0). A null under an optional key compiles to exactly the bundle with
    that key deleted (the compile provenance aside), since it is that key being absent."""
    artifact = _compiled(tmp_path, _set(_bundle(name), path, value), name, "form")
    if value is None:
        assert artifact == _compiled(tmp_path, _without(_bundle(name), path), name, "deleted")
    elif isinstance(value, dict) and None in value.values():
        stripped = {k: v for k, v in value.items() if v is not None}
        assert artifact == _compiled(tmp_path, _set(_bundle(name), path, stripped), name, "deleted")


# -- what says that a common word is a name on record ----------------------------------------------------------------

PRIOR = ("identity_resolution", "null_prior")
GENRE = {"arm": "on", "weight_source": "declared", "weight": {"value": 0.5}, "midpoint": 0.5,
         "signal_weights": dict.fromkeys(("type_evidence", "name_case", "document_corroboration", "embedded_master"), 1.0)}


@pytest.mark.parametrize("name", ["type_evidence", "name_case", "document_corroboration", "embedded_master"])
def test_MUST_FAIL_a_signal_with_no_written_weight_is_named(tmp_path, name):
    path = PRIOR + ("signal_weights", name)
    for out in _both(tmp_path, _write(tmp_path, _without(_bundle("financial"), path))):
        assert ".".join(path) in out, out[-1500:]


@pytest.mark.parametrize("path", [PRIOR + ("signal_weights",), PRIOR + ("midpoint",), CELL[:-1] + ("capitalization",),
                                  CELL[:-1] + ("sentence_opening",)], ids=lambda p: p[-1])
def test_MUST_FAIL_a_missing_name_setting_is_named(tmp_path, path):
    for out in _both(tmp_path, _write(tmp_path, _without(_bundle("financial"), path))):
        assert "is not written" in out and ".".join(path) in out, out[-1500:]


@pytest.mark.parametrize("path, value", [(("midpoint",), 1.5), (("midpoint",), "half"),
                                         (("signal_weights", "name_case"), -0.5), (("signal_weights", "ghost"), 1.0)],
                         ids=["midpoint-above-one", "midpoint-word", "negative-weight", "unknown-signal"])
def test_MUST_FAIL_a_signal_weight_or_midpoint_outside_its_range_is_refused(tmp_path, path, value):
    for out in _both(tmp_path, _write(tmp_path, _set(_bundle("financial"), PRIOR + path, value))):
        assert "null_prior" in out and path[-1] in out, out[-1500:]


@pytest.mark.parametrize("left_out", ["signal_weights", "midpoint"])
def test_MUST_FAIL_an_armed_genre_record_is_whole(tmp_path, left_out):
    by_genre = ("identity_resolution", "null_prior_by_genre")
    assert _compiled(tmp_path, _set(_bundle("lorem"), by_genre, {"news_article": GENRE}), "lorem", "whole")
    record = {k: v for k, v in GENRE.items() if k != left_out}
    for out in _both(tmp_path, _write(tmp_path, _set(_bundle("lorem"), by_genre, {"news_article": record}))):
        assert f"null_prior_by_genre.news_article.{left_out}" in out, out[-1500:]


# -- the later stages, and the carry assertions --------------------------------------------------------------------

def test_MUST_FAIL_lint_reports_what_a_later_compile_stage_refuses(tmp_path):
    """`normalization` on a non-spacy cell passes the walk (the key is declared on the record) and is refused by the
    compile's evidence-weight stage; `lint` runs that stage and reports the same refusal."""
    doc = _set(_doc(), CELL, {"value": 0.5, "lineage": "bootstrap", "normalization": 0.5})
    lint_out, compile_out = _both(tmp_path, _write(tmp_path, doc))
    assert "evidence-weight defect" in lint_out and "evidence-weight defect" in compile_out
    assert "ERROR" in lint_out and "compile:" in lint_out


def test_MUST_FAIL_a_failed_carry_assertion_is_a_refusal_with_nothing_written(tmp_path, monkeypatch):
    """The carry assertions (the artifact holds what the bundle declares) run before the write: a failure exits 2,
    prints the assertion and writes no file. Injected, since no shipped bundle fails one."""
    monkeypatch.setattr(compile, "_assert_carried", lambda artifact, source: ["planted: a declared value was dropped"])
    instance = ROOT / "examples" / "twowiki.yaml"
    target = tmp_path / "out" / "bundle.json"
    rc, out = _run(compile.main, ["--instance", str(instance), "--output", str(target)])
    assert rc == 2, out[-1500:]
    assert "FAILED ASSERTION planted: a declared value was dropped" in out
    assert "REFUSING to compile twowiki.yaml: 1 failed carry assertion(s)" in out
    assert not target.exists() and not target.parent.exists()
    lint_rc, lint_out = _run(conformance.main, [str(instance)])
    assert lint_rc == 1 and "compile: FAILED ASSERTION planted" in lint_out


@pytest.mark.parametrize("raw", [
    "calib/finance_anchor@1", "calib/finance_anchor@1.0.0", "calib/a/b_c@v2_1", "master/x", "genre/sec", "linguistic/en",
    "calib", "calib/", "/calib/x", "calib//x", "kgspin://calibration/finance-anchor@1.0.0", "calibration/x",
    "calib/Finance", "calib/finance-anchor", "calib/_x", "calib/x_", "calib/x__y", "calib/9x", "calib/x@1.0-rc",
    "calib/x@V1", "calib/x@", "calib/x@1..0", "", 3, None,
])
def test_the_table_uri_rule_is_the_engines(raw):
    """`uri.engine_problem` (the rule a `{table}` cell is checked by) agrees with the engine's own URI reader on each
    form, accepting and refusing."""
    core_uri = pytest.importorskip("kgspin_core.capabilities.uri")
    from scripts.compiler import uri
    assert (uri.engine_problem(raw) is None) == (isinstance(raw, str) and core_uri.is_uri(raw)), raw
