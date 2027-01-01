"""Schema 6.3.57: experimental fields, the relationship fields, the mentions record switch and master growth.

One mechanism: a schema slot carries `experimental: true` (and every slot under it is experimental), or a map slot
carries `experimental: [key, ...]` for those keys of its key domain. A bundle carries no experimental flag of its own
and is refused by name when it writes a key `experimental` where the schema declares none. The compiler copies the marker into each
relationship field's compiled entry and lists the experimental slots a bundle writes in `experimental_fields`.

The expected values below are written by hand from the schema's text and the lorem bundle's declarations; none is
copied from compiler output.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import (
    compile,
    conformance,
    dictionary,
    master_growth,
    mentions_record,
    rel_fields,
)

SCHEMA = ROOT / "references" / "schemas" / "v6.3.57.yaml"
SURFACE = ROOT / "references" / "schemas" / "v6.3.57.surface.json"
LOREM = ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml"
LOREM_COMPILED = ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.compiled.json"
TWOWIKI = ROOT / "examples" / "twowiki.yaml"
EXAMPLES = sorted((ROOT / "examples").glob("*.compiled.json"))

FIELDS = ("when", "tense", "version", "amount", "title")
GROWTH_RECORD = ("mode", "match", "match/threshold", "match/ranking", "match/blend_weight", "match/maker_must_agree",
                 "admission", "admission/min_documents", "admission/min_genres", "admission/min_same_maker_documents")
TYPE = "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>"
SEAT_CHOICE = ("relationship_defaults/seat_choice", "relationships/<REL_NAME>/seat_choice")
#: The key a map slot's marker names: `sentence_distance`, a key of `seat_choice.weights`.
KEY_MARKED = sorted(f"{s}/weights/sentence_distance" for s in SEAT_CHOICE)
LICENSING = ("refuse_cross_clause", "require_cue_in_clause", "clause_separators", "bare_and_is_a_boundary", "weight")
#: Every experimental field of 6.3.57 (added in 6.3.49, the timeline in 6.3.51, the licensing window's settings in
#: 6.3.52, the two licence weights in 6.3.53), written out by hand.
EXPERIMENTAL_SLOTS = sorted(
    [f"relationships/<REL_NAME>/fields/{f}" for f in FIELDS]
    + ["relationships/<REL_NAME>/timeline", "relationships/<REL_NAME>/timeline/family",
       "relationships/<REL_NAME>/timeline/marks"]
    + [f"{level}/precision/licensing_cue/{k}" for level in ("relationship_defaults", "relationships/<REL_NAME>")
       for k in LICENSING if (level, k) != ("relationships/<REL_NAME>", "clause_separators")]
    + ["relationships/<REL_NAME>/formation/clause_licence_weight"]
    + [f"{s}/sentence_window" for s in SEAT_CHOICE] + KEY_MARKED
    + ["mentions_record", "mentions_record/enabled", "mentions_record/labels"]
    + [f"{TYPE}/master_growth"] + [f"{TYPE}/master_growth/{p}" for p in GROWTH_RECORD]
    + [f"{TYPE}/master_growth_by_genre", f"{TYPE}/master_growth_by_genre/<GENRE_ID>"]
    + [f"{TYPE}/master_growth_by_genre/<GENRE_ID>/{p}" for p in GROWTH_RECORD])


@pytest.fixture(scope="module")
def schema() -> dictionary.Node:
    return dictionary.load(SCHEMA)


def _instance(tmp_path: Path, source: Path, edit) -> Path:
    doc = yaml.safe_load(source.read_text(encoding="utf-8"))
    edit(doc)
    out = tmp_path / "instance.yaml"
    out.write_text(yaml.safe_dump(doc, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def _lint_errors(path: Path) -> list[str]:
    return [f.message for f in conformance.Conformance(SCHEMA).check_instance(path) if f.level == conformance.ERROR]


def _refused(path: Path, text: str) -> None:
    """Both gates refuse `path`, each naming `text`."""
    assert any(text in m for m in _lint_errors(path)), _lint_errors(path)
    with pytest.raises(compile.CompileError) as refused:
        compile.compile_instance(path)
    assert text in str(refused.value)


# -- the marker -----------------------------------------------------------------------------------------------------

def test_the_schema_marks_exactly_the_new_slots_experimental(schema):
    assert dictionary.experimental_paths(schema) == EXPERIMENTAL_SLOTS


def test_each_relationship_field_carries_its_own_marker_so_it_graduates_alone(schema):
    specs = rel_fields.field_specs(schema)
    assert tuple(specs) == FIELDS
    assert all(spec.experimental for spec in specs.values())
    assert not schema.children["relationships"].wildcard_child().children["fields"].experimental


def test_the_marker_is_metadata_never_a_field(schema):
    assert all("experimental" not in node.children for node in schema.walk())


def test_a_key_marker_marks_that_key_of_the_domain_only(schema):
    weights = schema.children["relationship_defaults"].children["seat_choice"].children["weights"]
    assert weights.experimental_keys == ("sentence_distance",) and not weights.experimental


MARKER_DEFECTS = [("mentions_record", False), ("mentions_record", "yes"), ("mentions_record", 1),
                  ("mentions_record", {"value": True}), ("mentions_record", []),
                  ("relationship_defaults/seat_choice/weights", [""]),
                  ("relationships/<REL_NAME>/fields/when", ["when"])]


@pytest.mark.parametrize(("slot", "value"), MARKER_DEFECTS, ids=lambda v: repr(v))
def test_MUST_FAIL_a_marker_other_than_true_or_a_map_slots_key_list_is_a_schema_defect(tmp_path, slot, value):
    raw = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))
    node = raw
    for part in slot.split("/"):
        node = node[part]
    node["experimental"] = value
    path = tmp_path / "v6.3.57.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="the marker is `true`, or on a map slot a list of the key names it marks"):
        dictionary.load(path)


def test_the_surface_export_lists_every_experimental_slot_and_every_slot(schema):
    surface = json.loads(SURFACE.read_text(encoding="utf-8"))
    assert surface["experimental"]["slots"] == EXPERIMENTAL_SLOTS
    assert surface["experimental"]["count"] == len(EXPERIMENTAL_SLOTS)
    marked = [k for k, v in surface["slots"].items() if v.get("experimental") is True]
    keyed = [f"{k}/{key}" for k, v in surface["slots"].items() if isinstance(v.get("experimental"), list)
             for key in v["experimental"]]
    assert sorted(marked + keyed) == EXPERIMENTAL_SLOTS
    walked = {"/".join(node.path) for node in schema.walk() if node.path}
    assert walked <= set(surface["slots"])


def test_the_surface_records_of_the_new_slots_are_the_schemas(schema):
    raw = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))
    surface = json.loads(SURFACE.read_text(encoding="utf-8"))["slots"]
    for path in [p for p in EXPERIMENTAL_SLOTS if p not in KEY_MARKED] + ["relationships/<REL_NAME>/fields"]:
        node = raw
        for part in path.split("/"):
            node = node[part]
        record = surface[path]
        assert record["surface"] == node["surface"], path
        assert record["why"] == " ".join(str(node["surface_why"]).split()), path
        assert record["overrides"] == (node.get("surface_overrides") or {}), path
        assert record.get("tuning_mode") == node.get("tuning_mode"), path
    for path in KEY_MARKED:
        assert surface[path.rsplit("/", 1)[0]]["experimental"] == ["sentence_distance"]


# -- a bundle carries no experimental flag ----------------------------------------------------------------------------

FLAG_PLACES = {
    "top level": ("", "experimental"),
    "identity": ("identity", "identity.experimental"),
    "a relationship": ("relationships.acquired", "relationships.acquired.experimental"),
    "relationship fields": ("relationships.acquired.fields", "relationships.acquired.fields.experimental"),
    "an entity type": ("ontology.PRODUCT.COMMERCIAL_OFFERING", "ontology.PRODUCT.COMMERCIAL_OFFERING.experimental"),
    "a growth record": ("ontology.PRODUCT.COMMERCIAL_OFFERING.master_growth",
                        "ontology.PRODUCT.COMMERCIAL_OFFERING.master_growth.experimental"),
    "the mentions record": ("mentions_record", "mentions_record.experimental"),
}


def test_a_key_from_a_key_domain_gets_its_domains_message_not_the_flags(tmp_path):
    def edit(doc):
        doc["ontology"]["PRODUCT"]["experimental"] = {}
    messages = _lint_errors(_instance(tmp_path, LOREM, edit))
    mine = [m for m in messages if "ontology.PRODUCT.experimental" in m]
    assert mine and all(m.startswith(f"{conformance.UNDECLARED}: ") and "key domain" in m for m in mine), mine


@pytest.mark.parametrize("place", sorted(FLAG_PLACES))
def test_MUST_FAIL_a_bundle_level_experimental_flag_is_refused_by_name(tmp_path, place):
    parent, dotted = FLAG_PLACES[place]

    def edit(doc):
        node = doc
        for part in parent.split(".") if parent else ():
            node = node[part]
        node["experimental"] = True
    _refused(_instance(tmp_path, LOREM, edit), f"{conformance.EXPERIMENTAL_IN_BUNDLE}: `{dotted}`")


# -- the relationship fields ------------------------------------------------------------------------------------------

def test_declared_fields_compile_to_entries_carrying_the_schemas_marker():
    rels = json.loads(LOREM_COMPILED.read_text(encoding="utf-8"))["relationships"]
    on = {"experimental": True}
    assert rels["holds_position_at"]["fields"] == {"when": on, "tense": on, "title": on}
    assert rels["acquired"]["fields"] == {"when": on, "tense": on, "amount": on}
    assert rels["divested"]["fields"] == {"when": on, "tense": on, "amount": on}
    assert rels["offers"]["fields"] == {"tense": on, "version": on}
    assert "fields" not in rels["advises"]


def test_the_compiled_entries_follow_the_schemas_order_and_drop_false(schema):
    block = {"title": True, "when": True, "amount": False}
    assert list(rel_fields.compiled(block, schema)) == ["when", "title"]


def test_MUST_FAIL_an_undeclared_field_is_refused(tmp_path):
    def edit(doc):
        doc["relationships"]["acquired"]["fields"]["price"] = True
    _refused(_instance(tmp_path, LOREM, edit),
             f"{conformance.UNDECLARED}: `relationships.acquired.fields.price` is not declared in schema 6.3.")


def test_MUST_FAIL_a_field_that_is_not_a_boolean_is_refused(tmp_path):
    def edit(doc):
        doc["relationships"]["acquired"]["fields"]["when"] = "yes"
    path = _instance(tmp_path, LOREM, edit)
    findings = [f for f in conformance.Conformance(SCHEMA).check_instance(path) if f.level == conformance.ERROR]
    assert [(f.where.split("/", 1)[1], f.message) for f in findings] == [
        ("relationships/acquired/fields/when", "declared boolean, example is a string")]
    with pytest.raises(compile.CompileError):
        compile.compile_instance(path)


# -- what the compiled bundle lists -----------------------------------------------------------------------------------

def _slots(relationships, *slots):
    return [f"relationships.{r}.{slot}" for r in relationships for slot in slots]


#: The licensing window's settings, written once for every relationship.
SHARED_LICENSING = [f"relationship_defaults.precision.licensing_cue.{k}" for k in LICENSING]


def test_the_lorem_bundle_lists_the_experimental_slots_it_writes():
    compiled = json.loads(LOREM_COMPILED.read_text(encoding="utf-8"))
    with_fields = ("acquired", "divested", "holds_position_at", "offers")
    assert compiled["experimental_fields"] == sorted(
        ["mentions_record", "ontology.PRODUCT.COMMERCIAL_OFFERING.master_growth",
         "ontology.PRODUCT.COMMERCIAL_OFFERING.master_growth_by_genre"]
        + _slots((*with_fields, "competes_with", "is_subsidiary_of"), *(f"fields.{f}" for f in FIELDS))
        + _slots(("acquired", "divested", "is_subsidiary_of"), "seat_choice.sentence_window",
                 "seat_choice.weights.sentence_distance")
        + _slots(("acquired", "advises", "competes_with", "divested", "holds_position_at", "is_subsidiary_of",
                  "offers"), "timeline")
        + SHARED_LICENSING
        + _slots(("acquired", "advises", "bound_leader", "bound_offering", "bound_person", "bound_subsidiary",
                  "overlap_floor_high", "overlap_floor_low"), "precision.licensing_cue.weight")
        + _slots(("acquired", "divested"), "formation.clause_licence_weight"))
    # the shared lorem bundle leaves the record off; the bed's variant bundle/variants/mentions-record switches it on
    assert compiled["mentions_record"] == {"enabled": False, "labels": ["DATE", "MONEY", "PERCENT", "TIME"]}
    import yaml
    overlay = yaml.safe_load((LOREM_COMPILED.parent / "variants" / "mentions-record.yaml").read_text())
    assert overlay == {"mentions_record": {"enabled": True}}


FINANCIAL = ("acquired", "competes_with", "divested", "holds_position_at", "is_subsidiary_of", "offers")
#: What every example writes: the mentions record (off) and the defaults of the sentence window (all widths 0).
EVERY_EXAMPLE = ["mentions_record", "relationship_defaults.seat_choice.sentence_window",
                 "relationship_defaults.seat_choice.weights.sentence_distance"]
TWOWIKI_SLOTS = EVERY_EXAMPLE + _slots(("based_in", "detained_in", "employed_by", "manufactured_by", "member_of",
                                        "presented_by", "spouse_of"), "timeline")
#: The relationship fields each example switches on, on every relationship it declares.
EXAMPLE_FIELDS = {"financial.compiled.json": {"when", "tense"}}
EXAMPLE_LISTINGS = {
    "financial.compiled.json": sorted(
        EVERY_EXAMPLE + SHARED_LICENSING + _slots(FINANCIAL, "timeline", *(f"fields.{f}" for f in FIELDS))
        + _slots(("acquired", "divested"), "formation.clause_licence_weight")),
    "twowiki.compiled.json": sorted(TWOWIKI_SLOTS + SHARED_LICENSING),
}


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_the_examples_list_only_the_experimental_fields_they_write(path):
    compiled = json.loads(path.read_text(encoding="utf-8"))
    assert compiled.get("experimental_fields") == EXAMPLE_LISTINGS[path.name]
    assert compiled["mentions_record"] == {"enabled": False}
    assert all(set(rel.get("fields", ())) == EXAMPLE_FIELDS.get(path.name, set())
               for rel in compiled["relationships"].values())
    assert not any(slot in block for block in compiled["ontology"]["effective_lists"].values()
                   for slot in master_growth.SLOTS)


# -- master growth ----------------------------------------------------------------------------------------------------

#: The calibrated growth values (measured by a growth readout, read at ingest) and the ones a person sets.
GROWTH_CALIBRATED = ("match/threshold", "match/blend_weight", "admission/min_documents", "admission/min_genres",
                     "admission/min_same_maker_documents")
GROWTH_SET_BY_A_PERSON = ("mode", "match/ranking", "match/maker_must_agree")


@pytest.mark.parametrize("base", [f"{TYPE}/master_growth", f"{TYPE}/master_growth_by_genre/<GENRE_ID>"])
def test_growth_values_are_calibrated_and_its_choices_are_set_by_a_person(base):
    surface = json.loads(SURFACE.read_text(encoding="utf-8"))["slots"]
    for leaf in GROWTH_CALIBRATED:
        record = surface[f"{base}/{leaf}"]
        assert (record["surface"], record["tuning_mode"]) == ("TUNABLE", "calibrated"), leaf
        assert "growth readout, not by an extraction sweep" in record["why"], leaf
    for leaf in GROWTH_SET_BY_A_PERSON:
        assert surface[f"{base}/{leaf}"]["surface"] == "BOOTSTRAP_ONLY", leaf
        assert "tuning_mode" not in surface[f"{base}/{leaf}"], leaf
    raw = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))
    for leaf in GROWTH_CALIBRATED:
        node = raw
        for part in f"{base}/{leaf}".split("/"):
            node = node[part]
        assert node["read_site"].startswith("ingest:"), leaf


def test_growth_is_off_by_default_and_the_compiled_slice_is_the_settings_file():
    compiled = json.loads(LOREM_COMPILED.read_text(encoding="utf-8"))
    assert master_growth.settings_file(compiled) == {
        "format": "kgspin-growth-settings/1",
        "types": {"COMMERCIAL_OFFERING": {
            "master_growth": {"mode": "snap_only", "match": {"threshold": 0.85, "ranking": "core",
                                                                   "maker_must_agree": True}},
            "master_growth_by_genre": {"news_article": {
                "mode": "grow",
                "match": {"threshold": 0.9, "ranking": "blend", "blend_weight": 0.25, "maker_must_agree": True},
                "admission": {"min_documents": 2, "min_genres": 1, "min_same_maker_documents": 0}}}}}}


GOOD_RECORDS = {
    "off": {"mode": "off"},
    "snap_only": {"mode": "snap_only", "match": {"threshold": 0.85, "maker_must_agree": False}},
    "grow": {"mode": "grow", "match": {"threshold": 1, "ranking": "source", "maker_must_agree": True},
             "admission": {"min_documents": 1, "min_genres": 1, "min_same_maker_documents": 0}},
    "blend": {"mode": "snap_only", "match": {"threshold": 0.123456, "ranking": "blend", "blend_weight": 0,
                                             "maker_must_agree": True}},
}

BAD_RECORDS = {
    "no mode": ({"match": {"threshold": 0.8, "maker_must_agree": True}}, master_growth.MISSING),
    "match under off": ({"mode": "off", "match": {"threshold": 0.8, "maker_must_agree": True}}, master_growth.MATCH),
    "no match under snap_only": ({"mode": "snap_only"}, master_growth.MATCH),
    "admission under snap_only": ({"mode": "snap_only", "match": {"threshold": 0.8, "maker_must_agree": True},
                                   "admission": {"min_documents": 1, "min_genres": 1, "min_same_maker_documents": 0}},
                                  master_growth.ADMISSION),
    "no admission under grow": ({"mode": "grow", "match": {"threshold": 0.8, "maker_must_agree": True}},
                                master_growth.ADMISSION),
    "no threshold": ({"mode": "snap_only", "match": {"maker_must_agree": True}}, master_growth.MISSING),
    "no maker rule": ({"mode": "snap_only", "match": {"threshold": 0.8}}, master_growth.MISSING),
    "seven places": ({"mode": "snap_only", "match": {"threshold": 0.1234567, "maker_must_agree": True}},
                     master_growth.DECIMAL),
    "above one": ({"mode": "snap_only", "match": {"threshold": 1.5, "maker_must_agree": True}}, master_growth.DECIMAL),
    "weight without blend": ({"mode": "snap_only", "match": {"threshold": 0.8, "blend_weight": 0.5,
                                                             "maker_must_agree": True}}, master_growth.BLEND_WEIGHT),
    "blend without weight": ({"mode": "snap_only", "match": {"threshold": 0.8, "ranking": "blend",
                                                             "maker_must_agree": True}}, master_growth.BLEND_WEIGHT),
    "zero documents": ({"mode": "grow", "match": {"threshold": 0.8, "maker_must_agree": True},
                        "admission": {"min_documents": 0, "min_genres": 1, "min_same_maker_documents": 0}},
                       master_growth.INTEGER),
    "a missing count": ({"mode": "grow", "match": {"threshold": 0.8, "maker_must_agree": True},
                         "admission": {"min_documents": 1, "min_genres": 1}}, master_growth.MISSING),
}


@pytest.mark.parametrize("name", sorted(GOOD_RECORDS))
def test_a_good_growth_record_is_accepted(name):
    assert master_growth.record_problems("r", GOOD_RECORDS[name]) == []


@pytest.mark.parametrize("name", sorted(BAD_RECORDS))
def test_MUST_FAIL_a_bad_growth_record_is_refused(name):
    record, code = BAD_RECORDS[name]
    assert any(p.startswith(code) for p in master_growth.record_problems("r", record))


def test_MUST_FAIL_growth_is_refused_on_a_person_type_and_on_an_unknown_genre(tmp_path):
    def edit(doc):
        doc["ontology"]["PERSON"]["PERSON"]["master_growth"] = {"mode": "off"}
        doc["ontology"]["PRODUCT"]["COMMERCIAL_OFFERING"]["master_growth_by_genre"]["no_such_genre"] = {"mode": "off"}
    path = _instance(tmp_path, LOREM, edit)
    _refused(path, master_growth.PARENT)
    _refused(path, master_growth.GENRE_UNKNOWN)


def test_MUST_FAIL_a_value_the_settings_file_does_not_know_is_refused(tmp_path):
    def edit(doc):
        doc["ontology"]["PRODUCT"]["COMMERCIAL_OFFERING"]["master_growth"]["authority"] = "grown"
    _refused(_instance(tmp_path, LOREM, edit), conformance.UNDECLARED)


def test_the_growth_rules_agree_with_the_interface_reader():
    """Every record the gates accept, kgspin-interface's settings reader accepts, and every record they refuse, it
    refuses: the bundle fields and the settings file cannot disagree."""
    try:
        from kgspin_interface import master_growth as growth
        growth.MasterGrowthSettings  # noqa: B018 - the reader this test needs
    except (ImportError, AttributeError) as missing:
        # CI on the experimental branch installs the interface's experimental commit and sets the variable, so there
        # the test cannot skip in silence; elsewhere the released interface has no reader yet.
        if os.environ.get("KGSPIN_REQUIRE_INTERFACE_GROWTH"):
            pytest.fail(f"KGSPIN_REQUIRE_INTERFACE_GROWTH is set and kgspin-interface has no growth reader: {missing}")
        pytest.skip("the installed kgspin-interface has no growth settings reader")
    for record in GOOD_RECORDS.values():
        growth.MasterGrowthSettings.from_source(record)
    for record, _ in BAD_RECORDS.values():
        with pytest.raises(growth.GrowthRefused):
            growth.MasterGrowthSettings.from_source(record)
    compiled = json.loads(LOREM_COMPILED.read_text(encoding="utf-8"))
    types = growth.growth_settings_types(master_growth.settings_file(compiled))
    genres = sorted(master_growth.embedded_master_mod.genre_ids())
    news = growth.resolve_master_growth(types, "news_article", genres_of_record=genres)["COMMERCIAL_OFFERING"]
    other = growth.resolve_master_growth(types, "sec_filing", genres_of_record=genres)["COMMERCIAL_OFFERING"]
    assert (news.mode, news.match.threshold_ppm, news.match.blend_weight_ppm) == ("grow", 900000, 250000)
    assert (other.mode, other.match.threshold_ppm, other.admission) == ("snap_only", 850000, None)


# -- the mentions record ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("block, code", [
    ({"enabled": True}, mentions_record.LABELS),
    ({"enabled": True, "labels": []}, mentions_record.LABELS),
    ({"enabled": True, "labels": ["DATE", "DATE"]}, mentions_record.REPEATED),
    ({"enabled": False, "labels": ["NOT_A_LABEL"]}, mentions_record.LABEL_UNKNOWN),
])
def test_MUST_FAIL_a_bad_mentions_record_is_refused(tmp_path, block, code):
    def edit(doc):
        doc["mentions_record"] = block
    _refused(_instance(tmp_path, LOREM, edit), code)


def test_an_off_mentions_record_needs_no_labels(tmp_path):
    path = _instance(tmp_path, TWOWIKI, lambda doc: doc.__setitem__("mentions_record", {"enabled": False}))
    assert _lint_errors(path) == []
    assert compile.compile_instance(path).artifact["mentions_record"] == {"enabled": False}
