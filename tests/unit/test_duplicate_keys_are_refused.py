"""A key written twice in one mapping is refused, with the line and column of the second, by the loader and by `lint`.

PyYAML keeps the last of two equal keys and drops the first without a word, so a bundle in which a relationship is
written twice (or one is renamed to an existing name) used to lint with 0 errors and compile with one relationship
fewer. A YAML merge key (`<<:`) is not a repeated key: the mapping's own keys override the merged ones, by YAML's rule.
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import conformance, loader  # noqa: E402


def test_MUST_FAIL_a_repeated_key_is_refused_with_its_line_and_column():
    text = "rels:\n  a: 1\n  b: 2\n  a: 3\nduplicate_key_test: x\n"
    with pytest.raises(yaml.YAMLError) as caught:
        loader.parse(text)
    message = loader.describe(caught.value, text)
    assert message.startswith("line 4 col 3:"), message
    assert "'a' appears twice" in message and "first at line 2 col 3" in message


def test_equal_keys_in_different_mappings_and_merge_keys_still_load():
    text = "x: {a: 1}\ny: {a: 2}\nbase: &b {k: 1, m: 2}\nz:\n  <<: *b\n  k: 9\nmerge_key_test: x\n"
    assert loader.parse(text)["z"] == {"k": 9, "m": 2}


def test_MUST_FAIL_lint_refuses_a_bundle_with_a_relationship_written_twice(tmp_path):
    source = (ROOT / "examples" / "twowiki.yaml").read_text(encoding="utf-8")
    assert source.count("\n  produced_by:\n") == 1
    instance = tmp_path / "twowiki.yaml"
    instance.write_text(source.replace("\n  produced_by:\n", "\n  directed_by:\n"), encoding="utf-8")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = conformance.main([str(instance)])
    printed = out.getvalue()
    assert code == 1, printed
    assert "will not load" in printed and "'directed_by' appears twice" in printed, printed
