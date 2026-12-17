"""A cue threshold of 0 or below is refused by the linter and the compiler, naming the field.

A sentence carrying no cue at all sums to 0, so a threshold of 0 would be reached by every sentence and the predicate
would claim them all. kgspin-core refuses the same value when it loads a compiled bundle.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance, cues

EXAMPLE = ROOT / "examples" / "financial.yaml"


def _with_threshold(tmp_path: Path, value: float) -> Path:
    doc = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
    cued = [name for name, rel in doc["relationships"].items() if isinstance(rel.get("cues"), dict)]
    assert cued, "the example declares no cue block"
    doc["relationships"][cued[0]]["cues"]["threshold"] = value
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


@pytest.mark.parametrize("value", [0, 0.0, -1.0])
def test_MUST_FAIL_check_block_refuses_a_threshold_at_or_below_zero(value):
    problems = cues.check_block({"threshold": value, "tokens": [{"token": "sells", "weight": 1.0}]})
    assert [p for p in problems if p.level == cues.ERROR and "cues.threshold" in p.message]


def test_a_positive_threshold_is_not_flagged():
    problems = cues.check_block({"threshold": 0.01, "tokens": [{"token": "sells", "weight": 1.0}]})
    assert not [p for p in problems if p.level == cues.ERROR]


def test_MUST_FAIL_the_compiler_refuses_a_zero_threshold_and_writes_nothing(tmp_path, capsys):
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_with_threshold(tmp_path, 0)), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0
    assert "REFUSING to compile" in out and "/cues: cues.threshold is 0" in out
    assert not target.exists()


def test_MUST_FAIL_the_linter_refuses_a_zero_threshold(tmp_path, capsys):
    assert conformance.main([str(_with_threshold(tmp_path, 0))]) == 1
    assert "cues.threshold is 0" in capsys.readouterr().out


# The compiler and the linter refuse the same thresholds kgspin-core refuses when it loads a bundle: a boolean, a value
# that is not a number (nan included), 0 or below, and anything above 100 (infinity included).
_TOKENS = [{"token": "sells", "weight": 1.0}]


def _threshold_errors(value):
    return [p.message for p in cues.check_block({"threshold": value, "tokens": _TOKENS}) if p.level == cues.ERROR]


@pytest.mark.parametrize("value", [-0.0, float("-inf")])
def test_MUST_FAIL_negative_zero_and_minus_infinity_are_refused(value):
    assert any("cues.threshold is" in m and "must be above 0" in m for m in _threshold_errors(value))


@pytest.mark.parametrize("value", [True, False, None, "0.5", "nan", [1]])
def test_MUST_FAIL_a_threshold_that_is_not_a_number_is_refused(value):
    assert any("threshold" in m for m in _threshold_errors(value))


def test_MUST_FAIL_a_nan_threshold_is_refused():
    assert any("cues.threshold is nan" in m for m in _threshold_errors(float("nan")))


@pytest.mark.parametrize("value", [float("inf"), 100.5, 1000])
def test_MUST_FAIL_a_threshold_above_100_is_refused(value):
    assert any("cues.threshold is" in m and "at most 100" in m for m in _threshold_errors(value))


@pytest.mark.parametrize("value", [100, 1, 0.5])
def test_thresholds_up_to_100_are_not_flagged_by_the_shape_check(value):
    assert not _threshold_errors(value)


@pytest.mark.parametrize("value, shown", [(float("nan"), "cues.threshold is nan"), (float("inf"), "cues.threshold is inf"),
                                          (1000, "cues.threshold is 1000")])
def test_MUST_FAIL_the_compiler_refuses_nan_inf_and_1000_and_writes_nothing(tmp_path, capsys, value, shown):
    target = tmp_path / "out" / "bundle.json"
    rc = compile.main(["--instance", str(_with_threshold(tmp_path, value)), "--output", str(target)])
    out = capsys.readouterr().out
    assert rc != 0
    assert "REFUSING to compile" in out and shown in out
    assert not target.exists()


@pytest.mark.parametrize("value, shown", [(float("nan"), "cues.threshold is nan"), (float("inf"), "cues.threshold is inf"),
                                          (True, "cues.threshold is")])
def test_MUST_FAIL_the_linter_refuses_nan_inf_and_a_boolean(tmp_path, capsys, value, shown):
    assert conformance.main([str(_with_threshold(tmp_path, value))]) == 1
    assert shown in capsys.readouterr().out
