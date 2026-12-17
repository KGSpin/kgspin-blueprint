"""`loader.parse` parses each distinct text once per process, keyed by the sha256 of the exact text.

The caller always gets its own deep copy, a changed text is a different key (so no entry can be stale), and a text
that does not parse is never kept: each call parses it afresh and raises with that parse's own line and column.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import loader  # noqa: E402


def test_a_text_is_parsed_once_and_each_caller_gets_its_own_copy(monkeypatch):
    calls = []
    real = yaml.load
    monkeypatch.setattr(loader.yaml, "load", lambda text, Loader: calls.append(text) or real(text, Loader=Loader))
    text = "a: {b: [1, 2]}\nunique_to_this_test: 1\n"
    first = loader.parse(text)
    first["a"]["b"].append(3)
    second = loader.parse(text)
    assert second == {"a": {"b": [1, 2]}, "unique_to_this_test": 1}
    assert calls == [text]


def test_a_changed_text_is_parsed_again():
    assert loader.parse("k: 1\nchanged_text_test: x\n")["k"] == 1
    assert loader.parse("k: 2\nchanged_text_test: x\n")["k"] == 2


def test_MUST_FAIL_a_text_that_does_not_parse_is_refused_afresh_every_time(monkeypatch):
    calls = []
    real = yaml.load
    monkeypatch.setattr(loader.yaml, "load", lambda text, Loader: calls.append(text) or real(text, Loader=Loader))
    text = "a: 1\nb: [\n"
    for _ in range(2):
        with pytest.raises(yaml.YAMLError) as caught:
            loader.parse(text)
        assert loader.describe(caught.value, text).startswith("line 3 col 1:")
    assert calls == [text, text]
