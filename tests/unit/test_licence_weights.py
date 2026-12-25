"""Schema 6.3.53's two licence weights: optional numbers of 0 or more, refused as anything else, carried as written."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from scripts.compiler import compile, cues

ROOT = Path(__file__).resolve().parents[2]
LOREM = ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml"
PLACES = [("precision", "licensing_cue", "weight"), ("formation", "clause_licence_weight")]


@pytest.fixture(scope="module")
def lorem() -> dict:
    return yaml.safe_load(LOREM.read_text(encoding="utf-8"))


def _set(doc: dict, path: tuple[str, ...], value: object) -> dict:
    doc = copy.deepcopy(doc)
    block = doc["relationships"]["acquired"]
    for key in path[:-1]:
        block = block[key]
    block[path[-1]] = value
    return doc


@pytest.mark.parametrize("path", PLACES, ids=lambda p: p[-1])
@pytest.mark.parametrize("value", [-0.1, "half", True, float("nan"), float("inf")])
def test_a_licence_weight_that_is_no_number_of_zero_or_more_is_refused(lorem, path, value, tmp_path):
    doc = _set(lorem, path, value)
    (problem,) = cues.licence_weight_problems(doc)
    assert problem.message.startswith(f"relationships.acquired.{'.'.join(path)} is {value!r}; it is a number >= 0")
    instance = tmp_path / "instance.yaml"
    instance.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    with pytest.raises(compile.CompileError, match=path[-1]):
        compile.compile_instance(instance)


@pytest.mark.parametrize("path", PLACES, ids=lambda p: p[-1])
@pytest.mark.parametrize("value", [0, 0.25, 3, None])
def test_a_licence_weight_is_any_number_of_zero_or_more_and_null_is_absent(lorem, path, value):
    assert not cues.licence_weight_problems(_set(lorem, path, value))


def test_a_relationship_without_them_declares_nothing(lorem):
    doc = copy.deepcopy(lorem)
    del doc["relationships"]["acquired"]["precision"]["licensing_cue"]["weight"]
    del doc["relationships"]["acquired"]["formation"]["clause_licence_weight"]
    assert not cues.licence_weight_problems(doc)
