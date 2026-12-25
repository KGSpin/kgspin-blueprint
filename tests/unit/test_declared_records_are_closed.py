"""A record whose keys the schema's type lists is closed wherever it sits: the compiler and the linter refuse a key
the type does not list.

One rule in the walk both gates share (`Conformance._unlisted_record_keys`): a `map {a?, b}` leaf, each record of a
`list of {a, b?} records`, and each mapping value of a `map <KEY> -> ... {a?, b}` whose value side lists one record.
The cases are the records the schema once described only in prose (example pairs, contradictors, scenario questions)
and the record cells inside open maps (seat-choice weights, embedded-master genre overrides).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance

TWOWIKI = ROOT / "examples" / "twowiki.yaml"
FINANCIAL = ROOT / "examples" / "financial.yaml"
LOREM = ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml"
FACTOR = {"value": 0.5, "lineage": "bootstrap"}


def _node(doc: dict, path: str):
    node = doc
    for part in path.split("."):
        node = node[int(part)] if isinstance(node, list) else node.setdefault(part, {})
    return node


def _edited(tmp_path: Path, source: Path, parent: str, key: str, value: object) -> Path:
    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    _node(doc, parent)[key] = value
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


# (source bundle, parent path, the dotted path the refusal names)
REFUSED = {
    "a positive example pair": (FINANCIAL, "relationships.acquired.positive_examples.0",
                                "relationships.acquired.positive_examples[0].zzz_unknown"),
    "a negative example pair": (FINANCIAL, "relationships.acquired.negative_examples.0",
                                "relationships.acquired.negative_examples[0].zzz_unknown"),
    "a contradictor record": (FINANCIAL, "relationships.acquired.contradictors.0",
                              "relationships.acquired.contradictors[0].zzz_unknown"),
    "a scenario question": (FINANCIAL, "scenarios.questions.0", "scenarios.questions[0].zzz_unknown"),
    "a predicate's seat-choice weight cell": (FINANCIAL, "relationships.offers.seat_choice.weights.co_member",
                                              "relationships.offers.seat_choice.weights.co_member.zzz_unknown"),
    "a default seat-choice weight cell": (TWOWIKI, "relationship_defaults.seat_choice.weights.anchor_attachment",
                                          "relationship_defaults.seat_choice.weights.anchor_attachment.zzz_unknown"),
    "an embedded-master genre override": (LOREM, "embedded_master_factors.by_genre.press_release",
                                          "embedded_master_factors.by_genre.press_release.zzz_unknown"),
}

# (source bundle, parent path, a declared key, its value)
ACCEPTED = {
    "a question flagged multi-hop": (FINANCIAL, "scenarios.questions.0", "multi_hop", True),
    "an example pair's note": (FINANCIAL, "relationships.offers.positive_examples.0", "note", "a second note"),
    "a genre override's factor": (LOREM, "embedded_master_factors.by_genre.press_release", "naked_bound", FACTOR),
}


def _text(dotted: str) -> str:
    return f"{conformance.UNDECLARED}: `{dotted}` is not declared in schema 6.3.53"


@pytest.mark.parametrize("case", sorted(REFUSED))
def test_MUST_FAIL_compile_exits_2_on_a_key_the_record_does_not_list(tmp_path, capsys, case):
    source, parent, dotted = REFUSED[case]
    instance = _edited(tmp_path, source, parent, "zzz_unknown", 1)
    out = tmp_path / "bundle.json"
    assert compile.main(["--instance", str(instance), "--output", str(out)]) == 2
    assert _text(dotted) in capsys.readouterr().out
    assert not out.exists()


@pytest.mark.parametrize("case", sorted(REFUSED))
def test_MUST_FAIL_lint_exits_1_on_a_key_the_record_does_not_list(tmp_path, capsys, case):
    source, parent, dotted = REFUSED[case]
    instance = _edited(tmp_path, source, parent, "zzz_unknown", 1)
    assert conformance.main([str(instance)]) == 1
    assert _text(dotted) in capsys.readouterr().out


@pytest.mark.parametrize("case", sorted(ACCEPTED))
def test_a_key_the_record_lists_passes_both_gates(tmp_path, capsys, case):
    source, parent, key, value = ACCEPTED[case]
    instance = _edited(tmp_path, source, parent, key, value)
    assert compile.main(["--instance", str(instance), "--output", str(tmp_path / "bundle.json")]) == 0
    assert conformance.main([str(instance)]) == 0
    assert conformance.UNDECLARED not in capsys.readouterr().out
