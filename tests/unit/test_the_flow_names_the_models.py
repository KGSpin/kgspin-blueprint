"""The flow names the models; a bundle says what their labels mean, and may carry a tuning tool's record of the models
that ran. No model is loaded here."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml

from scripts.compiler import mentions_record, ner_models, tuned_with
from scripts.compiler.compile import CompileError, compile_instance
from scripts.compiler.conformance import Conformance

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples" / "twowiki.yaml"
FLOWS = sorted([*(ROOT / "references/flows").glob("*.FLOW.yaml"), *(ROOT / "references/beds/lorem/flow").rglob("*.FLOW.yaml")])
LABELS = next(iter(v for k, v in ner_models.label_sets().items() if k.startswith("en_core_web_sm@")))


def _doc() -> dict:
    return yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))


def _codes(block, parents=None) -> list[str]:
    return [p.split()[0] for p in ner_models.declaration_problems(block, parents=parents)]


def test_every_flow_names_its_packages_with_the_registrys_archive():
    registered = {f"{name}@{version}": e for (name, version), e in ner_models.entries().items()}
    seen = 0
    for path in FLOWS:
        flow = yaml.safe_load(path.read_text(encoding="utf-8"))
        for ref, archive in (flow["dependencies"].get("model_archives") or {}).items():
            seen += 1
            assert archive["sha256"] == registered[ref]["artifact_sha256"], path.name
            assert archive["url"] == registered[ref]["artifact_url"], path.name
    assert seen == sum("syntax_model" in yaml.safe_load(p.read_text(encoding="utf-8"))["dependencies"] for p in FLOWS) > 0


@pytest.mark.parametrize("name", ["discovery_rapid", "fan_out_rapid", "lorem_rapid", "lorem_fan_out_rapid"])
def test_a_rapid_flow_names_no_detector_but_spacy(name):
    (path,) = [p for p in FLOWS if p.name == f"{name}.FLOW.yaml"]
    flow = yaml.safe_load(path.read_text(encoding="utf-8"))["flow"]
    assert {f for step in flow for f in step.get("models") or {}} == {"spacy"}
    assert [step["step"] for step in flow if step.get("models") == {}], "the choice to ask none is written"
    assert not [step for step in flow if "model" in step or "nli_model" in step]


def test_no_flow_names_a_moving_revision():
    for path in FLOWS:
        for step in yaml.safe_load(path.read_text(encoding="utf-8"))["flow"]:
            named = [m for models in (step.get("models") or {}).values() for m in models] + [
                step[k] for k in ("model", "nli_model") if k in step]
            for model in named:
                revision = model.rpartition("@")[2]
                assert ner_models.PINNED.match(revision) or (len(revision) == 40 and set(revision) <= set("0123456789abcdef"))


def test_a_complete_map_is_accepted_and_each_departure_is_refused():
    whole = {label: "drop" for label in LABELS} | {"ORG": "ORG"}
    assert _codes({"label_map": whole, "merge": "vote"}, {"ORG"}) == []
    short = dict(whole)
    del short["DATE"]
    assert _codes({"label_map": short}) == ["ner_models.label_map"]
    assert _codes({"label_map": {**whole, "GADGET": "ORG"}}) == ["ner_models.label_map"]
    assert _codes({"label_map": {**whole, "PERSON": "OTHER"}}) == ["ner_models.label_map"]
    assert _codes({"label_map": {**whole, "PERSON": "HUMAN"}}) == ["ner_models.label_map"]
    assert _codes({"label_map": {**whole, "PERSON": "PERSON"}}, {"ORG"}) == ["ner_models.dangling_parent"]
    assert _codes({"label_map": whole, "merge": "nearest"}) == ["ner_models.merge"]
    assert _codes({"merge": "vote"}) == ["ner_models.label_map"]


def test_a_bundle_that_names_a_model_is_refused_saying_the_flow_does(tmp_path):
    doc = _doc()
    doc["ner_models"]["models"] = [{"name": "en_core_web_sm", "version": "3.8.0"}]
    path = tmp_path / "b.yaml"
    path.write_text(yaml.safe_dump(doc, sort_keys=False), encoding="utf-8")
    with pytest.raises(CompileError, match="a bundle names no model; the flow does"):
        compile_instance(path)


def test_a_label_of_another_registered_model_derives_its_parent():
    doc = {"ner_models": {"label_map": {"DISEASE": "DISEASE", "CHEMICAL": "drop"}}}
    assert ner_models.declared_model_parents(doc) == {"DISEASE"}
    assert ner_models.declared_model_parents({"ner_models": {"label_map": {"ORG": "ORG"}}}) == frozenset()


def test_the_mentions_record_keeps_only_labels_the_map_names():
    doc = {"ner_models": {"label_map": {"ORG": "ORG", "DATE": "drop"}}, "mentions_record": {"enabled": True, "labels": ["DATE"]}}
    assert mentions_record.problems(doc) == []
    doc["mentions_record"]["labels"] = ["DATE", "GADGET"]
    assert any("GADGET" in p for p in mentions_record.problems(doc))


# --- tuned_with -----------------------------------------------------------------------------------------------------

def _stamp(**over) -> dict:
    block = {"written_by": "example-tuning-tool 1.0", "engine": "0123abcd",
             "models": [{"role": "detector", "model": "acme/detector", "revision": "r1",
                         "reads": ["acme/encoder@e1"], "flows": ["fan_out_deep"]}]}
    block["digest"] = tuned_with.digest(block)
    return {**block, **over}


def _compiled(tmp_path, stamp):
    path = tmp_path / "b.yaml"
    path.write_text(EXAMPLE.read_text(encoding="utf-8") + yaml.safe_dump({"tuned_with": stamp}), encoding="utf-8")
    return compile_instance(path)


def test_the_record_is_copied_as_written_and_nothing_else_moves(tmp_path):
    (tmp_path / "plain").mkdir()
    (tmp_path / "stamped").mkdir()
    plain_source = tmp_path / "plain" / "b.yaml"
    plain_source.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    plain, stamped = compile_instance(plain_source), _compiled(tmp_path / "stamped", _stamp())
    assert stamped.artifact["compile_provenance"].pop("tuned_with") == _stamp()
    assert "tuned_with" not in plain.artifact["compile_provenance"] and "tuned_with" not in stamped.artifact
    for result in (plain, stamped):
        del result.artifact["compile_provenance"]["source_digest"]
    assert json.dumps(stamped.artifact, sort_keys=True) == json.dumps(plain.artifact, sort_keys=True)
    assert stamped.warnings == plain.warnings


def test_a_record_edited_by_hand_is_carried_with_a_warning(tmp_path):
    edited = copy.deepcopy(_stamp())
    edited["models"][0]["model"] = "acme/another"
    result = _compiled(tmp_path, edited)
    assert result.artifact["compile_provenance"]["tuned_with"] == edited
    assert any("tuned_with.digest is not the digest of the block" in w for w in result.warnings)


@pytest.mark.parametrize("bad", [[], {}, {"written_by": "x"}, _stamp(models=[]), _stamp(engine=""),
                                 _stamp(models=[{"role": "detector", "model": "m"}]),
                                 _stamp(models=[{"role": "detector", "model": "m", "revision": "r", "flows": ["f"]}]),
                                 _stamp(models=[{"role": "detector", "model": "m", "revision": "r", "reads": "e@1",
                                                 "flows": ["f"]}]), {**_stamp(), "note": "x"}])
def test_a_record_of_another_shape_is_refused_by_both_gates(tmp_path, bad):
    with pytest.raises(CompileError, match="tuned_with"):
        _compiled(tmp_path, bad)
    assert tuned_with.problems({"tuned_with": bad})


def test_no_shipped_bundle_carries_a_record():
    for path in [*(ROOT / "examples").glob("*.yaml"), ROOT / "references/beds/lorem/bundle/lorem.yaml"]:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert "tuned_with" not in doc, path.name


def test_the_linter_accepts_a_written_record(tmp_path):
    path = tmp_path / "b.yaml"
    path.write_text(EXAMPLE.read_text(encoding="utf-8") + yaml.safe_dump({"tuned_with": _stamp()}), encoding="utf-8")
    assert not [f for f in Conformance(ROOT / "references/schemas/v6.3.55.yaml").check_instance(path) if "tuned_with" in str(f)]
