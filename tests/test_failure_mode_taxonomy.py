"""The failure codes the schema cites are the ones `references/common/failure-mode-taxonomy-v3.yaml` defines.

The schema's `failure_modes` name, per tunable field, the failure codes the field is a remedy for. The codes are
defined in the taxonomy file; these tests hold the two together and check the file's own shape.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = ROOT / "references" / "common" / "failure-mode-taxonomy-v3.yaml"
CITING = (ROOT / "references" / "schemas" / "v6.3.49.yaml", ROOT / "references" / "schemas" / "v6.3.49.surface.json")
#: a failure code: direction, stage, name (`FN-MEN-MISSED`)
CODE = re.compile(r"\bF[NP]-[A-Z]{3}-[A-Z]+\b")
REQUIRED = {"id", "stage", "direction", "definition", "not"}


def _doc() -> dict:
    return yaml.safe_load(TAXONOMY.read_text(encoding="utf-8"))


def _cited() -> set[str]:
    return {c for path in CITING for c in CODE.findall(path.read_text(encoding="utf-8"))}


def test_every_cited_failure_code_is_defined():
    defined = {m["id"] for m in _doc()["modes"]}
    cited = _cited()
    assert cited, "the code pattern found no failure code in the schema"
    assert not cited - defined, f"cited but not defined: {sorted(cited - defined)}"


def test_the_taxonomy_parses_and_every_mode_is_well_formed():
    doc = _doc()
    assert doc["name"] == "failure-mode-taxonomy" and doc["version"] == 3 and doc["schema_version"] == 1
    stages = set(doc["stages"])
    ids = [m["id"] for m in doc["modes"]]
    assert len(ids) == len(set(ids)), "a failure code is defined twice"
    for mode in doc["modes"]:
        assert REQUIRED <= set(mode), f"{mode.get('id')}: missing {sorted(REQUIRED - set(mode))}"
        assert mode["stage"] in stages, f"{mode['id']}: unknown stage {mode['stage']!r}"
        assert mode["direction"] in ("FN", "FP"), f"{mode['id']}: direction {mode['direction']!r}"
        assert mode["id"] == f"{mode['direction']}-{mode['stage']}-{mode['id'].split('-', 2)[2]}"
        assert CODE.fullmatch(mode["id"]), mode["id"]
        assert isinstance(mode.get("fixable_in_bundle", True), bool)
        assert isinstance(mode.get("phenomena", []), list)
        assert str(mode["definition"]).strip()
        assert mode["phenomena"], f"{mode['id']}: no phenomena"


def test_every_code_a_not_pointer_names_is_defined():
    defined = {m["id"] for m in _doc()["modes"]}
    for mode in _doc()["modes"]:
        named = set(CODE.findall(str(mode["not"])))
        assert named <= defined, f"{mode['id']}: `not:` names undefined {sorted(named - defined)}"


#: sha256 of the modes as data (canonical JSON: sorted keys, no spaces, UTF-8). Every edit to a mode's id, order,
#: stage, direction, phenomena, definition, `not`, `note` or `fixable_in_bundle` moves it; comments do not.
MODES_SHA256 = "1d536698e5d1f38567d81bd0184f4ad8f600571378d8a61ebc6d6680ef13004d"


def test_the_modes_are_pinned_as_data():
    import hashlib
    import json

    modes = json.dumps(_doc()["modes"], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert len(_doc()["modes"]) == 44
    assert hashlib.sha256(modes.encode("utf-8")).hexdigest() == MODES_SHA256, (
        "a mode changed: a changed definition is a new taxonomy version, and the pin moves with it")
