"""Schema 6.3.55: in-document name matching per entity type, and the language's words it reads.

A type without the record merges nothing; both gates refuse the same bad records, and so does kgspin-core at load.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml

from scripts.compiler import compile, conformance
from scripts.compiler import document_name_matching as names

REPO = Path(__file__).resolve().parents[2]
SCHEMA = REPO / "references/schemas/v6.3.55.yaml"
FINANCE = REPO / "examples/financial.yaml"
GOOD = {"key_steps": ["strip_titles", "fold_accents", "fold_case", "split_initials", "ordered_tokens", "lone_token"],
        "min_matched_tokens": 2, "min_full_words": 1, "naming": "fullest_tokens"}
PLAIN = {"key_steps": ["fold_case"], "naming": "longest_form"}


def _instance(tmp_path: Path, edit) -> Path:
    doc = yaml.safe_load(FINANCE.read_text(encoding="utf-8"))
    edit(doc)
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def _refused(path: Path, text: str) -> None:
    errors = [f.message for f in conformance.Conformance(SCHEMA).check_instance(path) if f.level == conformance.ERROR]
    assert any(text in m for m in errors), errors
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(path)
    assert text in str(refused.value)


BAD = {
    "no steps": ({"naming": "longest_form"}, names.STEP), "an unknown step": ({**PLAIN, "key_steps": ["guess"]}, names.STEP),
    "a repeated step": ({**PLAIN, "key_steps": ["fold_case", "fold_case"]}, names.STEP),
    "a pass before a spelling step": ({**PLAIN, "key_steps": ["lone_token", "fold_case"]}, names.ORDER),
    "the passes the other way round": ({**GOOD, "key_steps": ["lone_token", "ordered_tokens"]}, names.ORDER),
    "a step that is gone": ({**PLAIN, "key_steps": ["fold_case", "family_name", "initials"]}, names.STEP),
    "no minimum of words": ({k: v for k, v in GOOD.items() if k != "min_matched_tokens"}, names.MINIMUM),
    "no minimum of whole words": ({k: v for k, v in GOOD.items() if k != "min_full_words"}, names.MINIMUM),
    "a minimum of nothing": ({**GOOD, "min_matched_tokens": 0}, names.MINIMUM),
    "a minimum that is no number": ({**GOOD, "min_full_words": True}, names.MINIMUM),
    "a minimum nothing reads": ({**PLAIN, "min_full_words": 1}, names.MINIMUM),
    "slots nothing fills": ({**PLAIN, "naming": "fullest_tokens"}, names.NAMING_KEY),
    "a spelling step after a document step": ({**PLAIN, "key_steps": ["cut_form", "fold_case"]}, names.ORDER),
    "no naming": ({"key_steps": ["fold_case"]}, names.NAMING_KEY),
    "an unknown naming": ({**GOOD, "naming": "shortest"}, names.NAMING_KEY),
    "a naming with no step": ({"key_steps": [], "naming": "longest_form"}, names.NAMING_KEY),
    "another key": ({**GOOD, "threshold": 1}, names.RECORD), "no record": (["fold_case"], names.RECORD),
}


@pytest.mark.parametrize("name", BAD)
def test_MUST_FAIL_a_bad_record_is_refused(name):
    record, code = BAD[name]
    assert any(p.startswith(code) for p in names.record_problems("r", record)), names.record_problems("r", record)


@pytest.mark.parametrize("record", [GOOD, {"key_steps": []}, {"key_steps": ["cut_form"], "naming": "first_mention"}])
def test_a_good_record_is_accepted(record):
    assert names.record_problems("r", record) == []


@pytest.mark.parametrize("name", BAD)
def test_the_rules_agree_with_the_engines_reader(name):
    parse = pytest.importorskip("kgspin_core.flow.document_names")
    record, _code = BAD[name]
    with pytest.raises(parse.DocumentNameMatchingError):
        parse.parse_record(copy.deepcopy(record), "r")
    assert (parse.KEY_STEPS, parse.NAMING, parse.MINIMUMS) == (names.KEY_STEPS, names.NAMING, names.MINIMUMS)


def test_both_gates_refuse_it_in_a_bundle(tmp_path):
    def edit(doc):
        doc["ontology"]["PERSON"]["PERSON"][names.SLOT] = {"key_steps": ["fold_case"]}
        doc["ontology"]["ORG"]["COMPANY"][names.GENRE_SLOT] = {"no_such_genre": GOOD}
    path = _instance(tmp_path, edit)
    _refused(path, names.NAMING_KEY)
    _refused(path, names.GENRE_UNKNOWN)


def test_a_step_whose_words_an_instance_without_an_include_does_not_write_is_refused():
    doc = {"ontology": {"PERSON": {"PERSON": {names.SLOT: GOOD}}}, "vocabulary": {"name_titles": ["Ms."]}}
    said = names.problems(doc)
    assert {p.split()[0] for p in said} == {names.VOCABULARY}
    assert all(any(field in p for p in said) for field in ("initial_patterns", "joined_initials_patterns",
                                                           "generation_suffixes"))
    assert names.problems({**doc, "include": [{"include": "linguistic/en-defaults@1.1.0"}]}) == []


def test_the_compiled_bundle_carries_both_keys_as_written_and_neither_when_absent(tmp_path):
    by_genre = {"news_article": {"key_steps": []}}

    def edit(doc):
        doc["ontology"]["PERSON"]["PERSON"][names.GENRE_SLOT] = by_genre
        del doc["ontology"]["ORG"]["COMPANY"][names.SLOT]
    compiled = compile.compile_instance(_instance(tmp_path, edit)).artifact["ontology"]["effective_lists"]
    assert compiled["PERSON"][names.GENRE_SLOT] == by_genre and names.SLOT in compiled["PERSON"]
    assert not {names.SLOT, names.GENRE_SLOT} & set(compiled["COMPANY"])


def test_the_schemas_vocabulary_is_the_validators():
    record = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))["ontology"]["<SPACY_TYPE>"]["<DOMAIN_TYPE>"][names.SLOT]
    assert record["key_steps"]["value"] == "list from enum " + " | ".join(names.KEY_STEPS)
    assert record["naming"]["value"] == "enum " + " | ".join(names.NAMING)
    assert {k: record[k]["value"] for k in names.MINIMUMS} == {k: f"integer >= {v}" for k, v in names.MINIMUMS.items()}


def test_the_english_titles_hold_no_given_name():
    en = yaml.safe_load((REPO / "references/common/linguistic/en@7.0.0.yaml").read_text(encoding="utf-8"))["lists"]
    titles = en["name_titles"]["entries"]
    assert "Don" not in titles and len(titles) == len({t.lower() for t in titles})


def test_the_2wiki_example_joins_people_as_the_finance_example_does_but_never_by_one_word():
    lists = json.loads((REPO / "examples/twowiki.compiled.json").read_text(encoding="utf-8"))["ontology"]["effective_lists"]
    assert all(names.SLOT in spec for spec in lists.values())
    assert lists["INDIVIDUAL_PERSON"][names.SLOT] == {**GOOD, "key_steps": [k for k in GOOD["key_steps"] if k != "lone_token"]}
    lists = json.loads(FINANCE.with_suffix(".compiled.json").read_text(encoding="utf-8"))["ontology"]["effective_lists"]
    want = {**GOOD, "key_steps": [*GOOD["key_steps"], "cut_form"]}
    assert lists["PERSON"][names.SLOT] == lists["CORPORATE_LEADER"][names.SLOT] == want


def test_the_generation_words_are_closed_and_hold_no_initial():
    en = yaml.safe_load((REPO / "references/common/linguistic/en@7.0.0.yaml").read_text(encoding="utf-8"))["lists"]
    words = en["generation_suffixes"]["entries"]
    assert {"Jr.", "Sr.", "II", "III", "IV"} <= set(words) and len(words) == len({w.lower() for w in words})
    assert not set(words) & set(en["name_titles"]["entries"])
