"""The conformance gate at schema 6.3.51 (first written at 6.3.48 for the lorem v31 landing): typed list fields, and a
map-valued node that also declares named children (`ontology.<S>.<D>.evidence_weights` beside `model_label_drop`)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import shapes as S  # noqa: E402
from scripts.compiler.conformance import Conformance  # noqa: E402

RECORDS = "list of {form, aliases?, enabled?, <provenance keys>?} records, `{ref}` and `{not}` records"
STRINGS = "list of strings, `{ref}` and `{not}` records"


def test_a_record_list_takes_records_and_the_two_list_layer_records():
    assert S.check(RECORDS, [{"form": "Ltd"}, {"ref": "linguistic/en@7.0.0#x"}, {"not": "Ltd"}]).ok


def test_a_record_list_refuses_a_bare_string():
    assert S.check(RECORDS, ["Ltd"]).status == S.MISMATCH


def test_a_string_list_refuses_a_record_and_an_empty_ref():
    assert S.check(STRINGS, [{"form": "x"}]).status == S.MISMATCH
    assert S.check(STRINGS, [{"ref": ""}]).status == S.MISMATCH
    assert S.check(STRINGS, ["a", {"ref": "linguistic/en@7.0.0#x"}]).ok


def test_plain_list_prose_is_unchanged():
    assert S.check("list of strings", ["a"]).ok
    assert S.check("list of strings", [{"a": 1}]).status == S.MISMATCH


