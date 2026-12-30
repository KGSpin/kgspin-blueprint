"""The fan-out flows on long documents, checked without running the engine.

- No flow caps the distinct names of a whole document (`birth_slugs.policy.top_k`).
- The relation model runs after the last step that finds a name before typing (`claim_spans`).
- The lorem bed's fan-out flow is fan_out_deep with the changes its header states.
- Passage LD01 is long enough for a cap on names to drop the names its relationships are about.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FLOWS = ROOT / "references/flows"
BED = ROOT / "references/beds/lorem"
LOREM_FAN_OUT = BED / "flow/variants/lorem_fan_out.FLOW.yaml"
LOREM_RAPID = BED / "flow/variants/lorem_rapid.FLOW.yaml"
LOREM_FAN_OUT_RAPID = BED / "flow/variants/lorem_fan_out_rapid.FLOW.yaml"
ALL_FLOWS = [*sorted(FLOWS.glob("*.FLOW.yaml")), *sorted((BED / "flow").rglob("*.FLOW.yaml"))]


def _steps(path: Path) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["flow"]


@pytest.mark.parametrize("path", ALL_FLOWS, ids=lambda p: p.name.split(".")[0])
def test_no_flow_caps_the_names_of_a_whole_document(path):
    for step in _steps(path):
        if step["step"] == "birth_slugs":
            assert "top_k" not in step.get("policy", {})


@pytest.mark.parametrize("path", ALL_FLOWS, ids=lambda p: p.name.split(".")[0])
def test_the_relation_model_runs_after_the_span_claim(path):
    names = [s["step"] for s in _steps(path)]
    if {"claim_spans", "enrich_relation_model"} <= set(names):
        assert names.index("claim_spans") < names.index("enrich_relation_model")


@pytest.mark.parametrize("variant,shipped", [(LOREM_FAN_OUT, "fan_out_deep"), (LOREM_RAPID, "discovery_rapid"),
                                             (LOREM_FAN_OUT_RAPID, "fan_out_rapid")])
def test_a_lorem_flow_variant_is_its_shipped_flow_with_its_one_change(variant, shipped):
    lorem, steps = _steps(variant), _steps(FLOWS / f"{shipped}.FLOW.yaml")
    admit = next(s for s in steps if s["step"] == "admit")
    assert admit["graduation"] == {"min_rel_support": 1}
    admit["graduation"] = {"min_rel_support": 0}
    assert lorem == steps


def test_the_long_passage_holds_more_names_than_a_cap_could_keep():
    text = (BED / "passages/LD01/passage.txt").read_text(encoding="utf-8")
    ideal = json.loads((BED / "passages/LD01/ideal.json").read_text(encoding="utf-8"))
    main = json.loads((BED / "passages/LD01/passage.json").read_text(encoding="utf-8"))["main_entity"]
    graded = [e["name"] for e in ideal["entities"] if e["name"] != main]
    rest = text
    for name in [main, *graded]:
        rest = rest.replace(name, "")
    # the other names: capitalised words that do not only open a sentence
    others = {w: n for w, n in Counter(re.findall(r"\b[A-Z][a-z]+\b", rest)).items()
              if re.search(rf"[a-z,] {w}\b", rest)}
    assert len(others) >= 80
    first = min(text.index(name) for name in graded)
    assert sum(text.index(w) < first for w in others) > 50, "a cap in reading order would drop the graded names"
    assert min(others.values()) > max(text.count(name) for name in graded), "a cap by mention count would drop them"
