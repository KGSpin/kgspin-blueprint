"""The `agentic` block (the prose placed before and after the text in an agentic flow's prompt) reaches the compiled
bundle as written; a bundle that declares none compiles to one that carries none."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from scripts.compiler import compile as compiler

LOREM = Path(__file__).resolve().parents[2] / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml"


@pytest.mark.parametrize("block", [
    {"pre_prompt": "Read only the text.", "post_prompt": "Answer in full."}, {"pre_prompt": "Read only the text."}, None])
def test_the_compiled_bundle_carries_the_declared_block_and_no_other(tmp_path, block):
    doc = yaml.safe_load(LOREM.read_text(encoding="utf-8"))
    assert "agentic" not in doc
    if block:
        doc["agentic"] = block
    instance, output = tmp_path / "lorem.yaml", tmp_path / "lorem.compiled.json"
    instance.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    assert compiler.main(["--instance", str(instance), "--output", str(output)]) == 0
    assert json.loads(output.read_text(encoding="utf-8")).get("agentic") == block
