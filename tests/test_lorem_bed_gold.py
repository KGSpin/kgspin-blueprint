"""The lorem bed's ideal graphs (format `kgspin-lorem-ideal/2`): every gold item names the passages it is read from,
and a relationship stated more than once in one graded unit states the same values every time.

Two rules, each general:

- **Gold is tied to its passages.** Every item of an ideal graph (an `entities`, `relationships`,
  `absent_entities`, `absent_relationships` or `mentions` row, and `no_other_relationships`) carries `passages`: the
  non-empty list of passage ids it is read from, each a passage of the graded unit. A passage is extracted and graded
  alone, so its graded unit is that one passage and every item names it; a resolution read across several passages
  would list them all. An item with no passage, or naming a passage outside its unit, is refused.
- **A repeat agrees.** Within one graded unit a relationship (subject, predicate, object) is stated once; where the
  text states it more than once (to show preponderance, or because the repeat is the mechanism under test) every
  statement carries the same values. In the ideal graph that is: one row per relationship, whatever the number of
  statements in the text; that row carries at most one value per field; and no relationship is both stated and
  stated absent. "One relationship" is decided as the scorer decides it (kgspin-core's
  `kgspin_core.wiring_check.score.norm_name`, and an entity row's `also` spellings).

kgspin-core's lorem reader (`kgspin_core.wiring_check.bed`) refuses an item with no passage too; the repeat rule is
checked here, where the passages are written.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest
from kgspin_core.wiring_check.score import norm_name

ROOT = Path(__file__).resolve().parents[1]
PASSAGES = ROOT / "references/beds/lorem/passages"
IDEAL_FORMAT = "kgspin-lorem-ideal/2"
ROW_KEYS = ("entities", "relationships", "absent_entities", "absent_relationships", "mentions")


def _spellings(ideal: Dict[str, Any]) -> Dict[str, frozenset]:
    """Every accepted spelling of an ideal entity -> all its spellings, as the scorer reads them."""
    out: Dict[str, frozenset] = {}
    for e in ideal.get("entities") or ():
        if isinstance(e, dict):
            names = frozenset({norm_name(e.get("name")), *(norm_name(a) for a in e.get("also") or ())})
            for n in names:
                out[n] = names
    return out


def _rel_key(row: Dict[str, Any], spellings: Dict[str, frozenset]) -> tuple:
    """One relationship as the scorer matches it: subject and object up to case, marks and `also` spellings."""
    def side(name: Any) -> frozenset:
        n = norm_name(name)
        return spellings.get(n, frozenset({n}))
    return side(row.get("subject")), str(row.get("predicate")), side(row.get("object"))


def _field_key(item: Dict[str, Any]) -> str:
    if item.get("status") == "unparsed":
        return "unparsed:" + json.dumps(item.get("raw"))
    return json.dumps(item.get("value"), sort_keys=True)


def check_ideal(ideal: Dict[str, Any], unit: List[str]) -> List[str]:
    """Every problem of one ideal graph whose graded unit holds the passages ``unit``; empty when it is sound."""
    problems: List[str] = []
    if ideal.get("format") != IDEAL_FORMAT:
        problems.append(f"format {ideal.get('format')!r}, expected {IDEAL_FORMAT!r}")

    def passages_of(what: str, item: Any) -> None:
        pids = item.get("passages") if isinstance(item, dict) else None
        if not isinstance(pids, list) or not pids or not all(isinstance(p, str) and p for p in pids):
            problems.append(f"{what}: names no passage (`passages` must be a non-empty list of passage ids)")
        elif len(set(pids)) != len(pids):
            problems.append(f"{what}: names a passage twice")
        elif set(pids) - set(unit):
            problems.append(f"{what}: names {sorted(set(pids) - set(unit))}, outside its graded unit {unit}")

    for key in ROW_KEYS:
        for n, row in enumerate(ideal.get(key) or ()):
            passages_of(f"{key}[{n}]", row)
    if "no_other_relationships" in ideal:
        passages_of("no_other_relationships", ideal["no_other_relationships"])

    spellings = _spellings(ideal)
    stated: Dict[tuple, List[Dict[str, Any]]] = {}
    for row in ideal.get("relationships") or ():
        if isinstance(row, dict):
            stated.setdefault(_rel_key(row, spellings), []).append(row)
    for rows in stated.values():
        edge = f"{rows[0].get('subject')} -{rows[0].get('predicate')}-> {rows[0].get('object')}"
        if len(rows) > 1:
            # a relationship the text states several times still has one gold row
            problems.append(f"{edge} has {len(rows)} rows; a relationship has one row however often it is stated")
        # One value per field: a repeat in the text states the same values every time, so the relationship's row
        # holds one. A statement that legitimately carries two values of one field (two titles held at once, for
        # instance) would need this rule revisited; no passage writes one today.
        values: Dict[str, set] = {}
        for r in rows:
            for f in r.get("fields") or ():
                values.setdefault(str(f.get("field")), set()).add(_field_key(f))
        for fname, vals in sorted(values.items()):
            if len(vals) > 1:
                problems.append(f"{edge}: field {fname} has {len(vals)} values {sorted(vals)}; a repeated "
                                "relationship states the same values every time")
    for row in ideal.get("absent_relationships") or ():
        if isinstance(row, dict) and _rel_key(row, spellings) in stated:
            problems.append(f"{row.get('subject')} -{row.get('predicate')}-> {row.get('object')} is both stated "
                            "and stated absent")
    return problems


def _passage_ids() -> List[str]:
    return sorted(p.name for p in PASSAGES.iterdir() if p.is_dir())


def _passage(pid: str) -> Dict[str, Any]:
    return json.loads((PASSAGES / pid / "passage.json").read_text(encoding="utf-8"))


def test_the_bed_has_passages():
    assert len(_passage_ids()) > 100


@pytest.mark.parametrize("pid", _passage_ids())
def test_a_lorem_ideal_ties_every_item_to_its_passage_and_repeats_agree(pid):
    ideal = json.loads((PASSAGES / pid / "ideal.json").read_text(encoding="utf-8"))
    assert ideal.get("passage") == pid
    # a passage is extracted and graded alone: its graded unit is itself
    assert check_ideal(ideal, [pid]) == []


def test_the_manifest_names_the_passages_there_are_at_the_fields_they_name():
    manifest = json.loads((PASSAGES.parent / "manifest.json").read_text(encoding="utf-8"))
    tagged = {pid: set() for pid in _passage_ids()}
    for field, entry in manifest["fields"].items():
        for pid in entry.get("passages") or ():
            assert pid in tagged, f"{field} names {pid}, a passage with no file"
            tagged[pid].add(field)
        assert (entry["status"] == "TAGGED") is bool(entry.get("passages")), field
    assert tagged == {pid: set(_passage(pid)["fields"]) for pid in tagged}
    assert manifest["summary"]["passages"] == len(tagged)


def test_a_reading_a_passage_is_there_for_is_a_fact_of_its_gold():
    """`readings` in passage.json: kgspin-core's wiring check asks that each is made; the gold states each one."""
    flows = {"lorem_deep", *(p.name.split(".")[0] for p in (PASSAGES.parent / "flow/variants").glob("*.FLOW.yaml"))}
    seen = set()
    for pid in _passage_ids():
        ideal = json.loads((PASSAGES / pid / "ideal.json").read_text(encoding="utf-8"))
        stated = {_rel_key(r, _spellings(ideal)) for r in ideal["relationships"]}
        for reading in _passage(pid).get("readings") or ():
            assert set(reading) == {"flow", "subject", "predicate", "object", "reason"}, pid
            assert reading["flow"] in flows and _rel_key(reading, _spellings(ideal)) in stated, (pid, reading)
            seen.add(reading["reason"])
    assert {"list_unit", "compound_formation", "co_member_list", "officer_table"} <= seen


# --- the rules on made-up ideals ----------------------------------------------------------------------------------

def _ideal(**kw):
    base = {"format": IDEAL_FORMAT, "passage": "P1",
            "entities": [{"name": "Alpha Corporation", "type": "COMPANY", "passages": ["P1"]},
                         {"name": "Beta Corporation", "type": "COMPANY", "passages": ["P1"]}],
            "relationships": []}
    base.update(kw)
    return base


def _acq(*fields, passages=("P1",)):
    row = {"subject": "Alpha Corporation", "predicate": "acquired", "object": "Beta Corporation",
           "passages": list(passages)}
    if fields:
        row["fields"] = [{"field": "when", "value": {"on": y}} for y in fields]
    return row


def test_a_sound_ideal_passes():
    assert check_ideal(_ideal(relationships=[_acq("2018")], no_other_relationships={"passages": ["P1"]}), ["P1"]) == []


def test_an_item_with_no_passage_is_refused():
    ideal = _ideal(relationships=[{"subject": "Alpha Corporation", "predicate": "acquired",
                                   "object": "Beta Corporation"}])
    assert any("relationships[0]: names no passage" in p for p in check_ideal(ideal, ["P1"]))
    ideal = _ideal(absent_entities=["Gamma Corporation"])
    assert any("absent_entities[0]: names no passage" in p for p in check_ideal(ideal, ["P1"]))
    ideal = _ideal(no_other_relationships=True)
    assert any("no_other_relationships: names no passage" in p for p in check_ideal(ideal, ["P1"]))
    ideal = _ideal(relationships=[_acq(passages=())])
    assert any("names no passage" in p for p in check_ideal(ideal, ["P1"]))


def test_an_item_naming_a_passage_outside_its_unit_is_refused():
    assert any("outside its graded unit" in p for p in check_ideal(_ideal(relationships=[_acq(passages=("P2",))]), ["P1"]))
    # a resolution read across two passages of one unit names both
    assert check_ideal(_ideal(relationships=[_acq(passages=("P1", "P2"))]), ["P1", "P2"]) == []


def test_the_first_format_is_refused():
    assert any("format" in p for p in check_ideal(_ideal(format="kgspin-lorem-ideal/1"), ["P1"]))


def test_a_repeat_with_disagreeing_dates_is_refused():
    # one relationship stated in two sentences with two dates: the shape a misaligned repeat takes in gold
    problems = check_ideal(_ideal(relationships=[_acq("2018", "2021")]), ["P1"])
    assert any("field when has 2 values" in p for p in problems)


def test_a_relationship_stated_twice_in_the_text_has_one_gold_row():
    # the text may state it twice with the same date; the gold states it once
    assert check_ideal(_ideal(relationships=[_acq("2018")]), ["P1"]) == []
    for rows in ([_acq("2018"), _acq("2018")], [_acq("2018"), _acq("2021")], [_acq(), _acq()]):
        assert any("has 2 rows" in p for p in check_ideal(_ideal(relationships=rows), ["P1"])), rows


def test_one_relationship_is_decided_as_the_scorer_decides_it():
    other = dict(_acq("2018"), subject="the ALPHA  corporation®", object="Beta Co")
    ideal = _ideal(relationships=[_acq("2018"), other])
    ideal["entities"][1]["also"] = ["Beta Co"]
    assert any("has 2 rows" in p for p in check_ideal(ideal, ["P1"]))
    # a different object is a different relationship
    assert check_ideal(_ideal(relationships=[_acq("2018"), dict(_acq("2018"), object="Gamma Corporation")]),
                       ["P1"]) == []


def test_a_relationship_stated_and_stated_absent_is_refused():
    ideal = _ideal(relationships=[_acq()], absent_relationships=[_acq()])
    assert any("both stated and stated absent" in p for p in check_ideal(ideal, ["P1"]))
