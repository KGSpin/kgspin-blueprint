"""Schema 6.3.52's `construction` and `agentic_proposal`: a per-source floor map and a weight map each name them, both
gates refuse a map that leaves one out, and every shipped bundle starts them at the values their edges had before."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from scripts.compiler import compile, conformance, rel_mass

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "references" / "schemas" / "v6.3.57.yaml"
LOREM = ROOT / "references" / "beds" / "lorem" / "bundle"
SHIPPED = [LOREM / "lorem.yaml", *sorted((ROOT / "examples").glob("*.yaml"))]
#: The new producer -> the one that stood for it before.
BEFORE = {"construction": "anchor", "agentic_proposal": "model_proposal"}


def _maps(path: Path) -> list[tuple[str, dict]]:
    rels = yaml.safe_load(path.read_text(encoding="utf-8"))["relationships"]
    return [(f"{name}.{slot}", rel[slot]) for name, rel in rels.items()
            for slot in ("confidence_floor", "evidence_weights")
            if isinstance(rel.get(slot), dict) and "mass" not in rel[slot]]


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.name)
def test_every_shipped_bundle_starts_the_two_producers_where_their_edges_stood(path):
    maps = _maps(path)
    assert maps
    for where, cells in maps:
        assert {p: cells[p] for p in BEFORE} == {p: cells[old] for p, old in BEFORE.items()}, where


def test_the_schemas_starting_values_are_those_of_the_producers_they_come_from():
    # 6.3.55 lowered the relation model's floor and left the LLM's; the other starting values hold in both
    schema = yaml.safe_load(SCHEMA.with_name("v6.3.54.yaml").read_text(encoding="utf-8"))
    now = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))
    assert now["relationship_floor_defaults"]["by_source"]["agentic_proposal"] | {"why": ""} == (
        schema["relationship_floor_defaults"]["by_source"]["agentic_proposal"] | {"why": ""})
    assert now["relationships"]["<REL_NAME>"]["evidence_weights"]["bootstrap"] == (
        schema["relationships"]["<REL_NAME>"]["evidence_weights"]["bootstrap"])
    floors = schema["relationship_floor_defaults"]
    weights = schema["relationships"]["<REL_NAME>"]["evidence_weights"]["bootstrap"]
    for new, old in BEFORE.items():
        assert floors["by_source"][new]["value"] == floors["by_source"][old]["value"]
        assert weights[new] == weights[old]
        for name, cells in floors["per_predicate"].items():
            if isinstance(cells, dict) and old in cells:
                assert cells[new]["value"] == cells[old]["value"], name
    assert set(weights) == set(rel_mass.PRODUCERS)


@pytest.mark.parametrize("bundle, relationship, slot", [
    (ROOT / "examples" / "financial.yaml", "offers", "confidence_floor"),
    (ROOT / "examples" / "twowiki.yaml", "directed_by", "evidence_weights")], ids=["floor", "weight"])
@pytest.mark.parametrize("producer", sorted(BEFORE))
def test_MUST_FAIL_a_map_that_leaves_a_producer_out_is_refused_by_both_gates(tmp_path, capsys, bundle, relationship,
                                                                             slot, producer):
    doc = yaml.safe_load(bundle.read_text(encoding="utf-8"))
    del doc["relationships"][relationship][slot][producer]
    path = tmp_path / "bundle.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    said = [f"omits '{producer}'"]
    if slot == "evidence_weights":
        said.append(f"{producer} starts at this map's {BEFORE[producer]} weight")
    assert conformance.main([str(path)]) == 1
    lint = capsys.readouterr().out
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(path)
    for text in said:
        assert text in lint and text in str(refused.value)
