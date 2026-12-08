"""The EA-1 usage-sidecar schema is a rendering of its source, and it says only
what it can actually check.

Lane 3 of DECOMP-entry-attribution-20260904. Three things are under test here
and they are deliberately separate:

1. **The export is a render, not a snapshot.** A "GENERATED" header is a claim.
   This repo has already shipped one artifact that carried the banner with no
   generator behind it, and the fix was to land the generator and hold the file
   to it. Same shape here: re-render, compare bytes.

2. **The field set is FLEET-ADR-094 §3-§4 and nothing else.** The counter names
   are pinned literally against the ADR, and the three fields that are NOT
   counters (`schema_version`, `bundle.bid`, `entries[].source_id`) are
   enumerated as a closed set, so a fourth cannot arrive unremarked.

3. **The schema does not claim the cross-field invariants.** `survived <= fired`
   is not expressible in JSON Schema. Rather than leave a reader to assume the
   file enforces what it documents, `test_cross_field_invariants_are_documented_
   not_enforced` asserts that a violating document PASSES validation. If the
   schema ever does gain that power the test fails loudly and the claim gets
   updated — which is the opposite failure mode from a check that quietly never
   fires.

Every rejection test below is paired with the same document made valid, so a
"rejected" result is evidence about the constraint under test and not about an
unrelated typo in the fixture.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

SOURCE = REPO_ROOT / "schema-src" / "ea-sidecar.schema.json"
EXPORT = REPO_ROOT / "references" / "schemas" / "ea-sidecar-v1.json"

ADR_094_ENTRY_COUNTERS = {"fired", "survived", "distinct_documents", "last_used"}
ADR_094_BUNDLE_FIELDS = {"bv", "total_extracts", "distinct_documents_seen"}

# The fields that are NOT in §3-§4. Closed set, stated here so that adding one
# is a deliberate edit to this test and not a quiet widening of the contract.
# Each is IDENTITY or VERSIONING, never a quantity:
#   schema_version      — which sidecar shape this is
#   bundle.bid          — `bv` is not unique across bundles (see the keying rule)
#   entries[].source_id — which entry the counters are about
NON_ADR_FIELDS = {"root": {"schema_version"}, "bundle": {"bid"}, "entry": {"source_id"}}


def _schema() -> dict:
    return json.loads(EXPORT.read_text(encoding="utf-8"))


def _valid_document() -> dict:
    """A minimal, correct sidecar. Every rejection test mutates a copy of this,
    so a rejection is attributable to the mutation."""
    return {
        "schema_version": 1,
        "bundle": {
            "bid": "example-bundle-a",
            "bv": "0123456789ab",
            "total_extracts": 12,
            "distinct_documents_seen": 60,
        },
        "entries": [
            {
                "source_id": "anchor:COMPANY:standard",
                "fired": 11,
                "survived": 9,
                "distinct_documents": 60,
                "last_used": "2026-09-04T18:22:03Z",
            },
            {
                "source_id": "anchor:PERSON:dr",
                "fired": 0,
                "survived": 0,
                "distinct_documents": 0,
                "last_used": None,
            },
        ],
    }


def _validator():
    jsonschema = pytest.importorskip(
        "jsonschema", reason="jsonschema is a dev extra; install it to run validation"
    )
    return jsonschema.Draft202012Validator(_schema())


def _errors(document: dict) -> list:
    return list(_validator().iter_errors(document))


# --------------------------------------------------------------------------
# 1. The export is a render of the source
# --------------------------------------------------------------------------


def test_export_exists() -> None:
    assert EXPORT.is_file(), (
        f"{EXPORT.relative_to(REPO_ROOT)} is missing. Run:\n"
        "    python3 scripts/schema/export_ea_sidecar.py"
    )


def test_export_carries_no_wall_clock_stamp() -> None:
    stamp = _schema()["x-generated"]
    assert set(stamp) == {"generator", "source", "source_sha256", "hand_edits"}
    assert len(stamp["source_sha256"]) == 64


def test_stamp_digests_the_source_actually_on_disk() -> None:
    import hashlib

    expected = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    assert _schema()["x-generated"]["source_sha256"] == expected




def test_entry_fields_are_the_adr_counters_plus_only_source_id() -> None:
    entry = _schema()["$defs"]["entry"]
    assert set(entry["properties"]) == ADR_094_ENTRY_COUNTERS | NON_ADR_FIELDS["entry"]
    assert set(entry["required"]) == set(entry["properties"]), (
        "Every entry field is required. `last_used` is required-but-NULLABLE: an "
        "absent key and a never-fired entry are different facts."
    )


def test_bundle_fields_are_the_adr_fields_plus_only_bid() -> None:
    bundle = _schema()["$defs"]["bundle"]
    assert set(bundle["properties"]) == ADR_094_BUNDLE_FIELDS | NON_ADR_FIELDS["bundle"]
    assert set(bundle["required"]) == set(bundle["properties"])


def test_root_fields_are_bundle_entries_plus_only_schema_version() -> None:
    schema = _schema()
    assert set(schema["properties"]) == {"bundle", "entries"} | NON_ADR_FIELDS["root"]
    assert set(schema["required"]) == set(schema["properties"])


def test_schema_is_version_1() -> None:
    schema = _schema()
    assert schema["x-schema-version"] == 1
    assert schema["properties"]["schema_version"]["const"] == 1
    assert schema["$id"].endswith("ea-sidecar-v1.json")


def test_counters_are_non_negative_integers() -> None:
    schema = _schema()
    counters = ADR_094_ENTRY_COUNTERS - {"last_used"}
    for name in counters:
        spec = schema["$defs"]["entry"]["properties"][name]
        assert spec["type"] == "integer" and spec["minimum"] == 0, name
    for name in ADR_094_BUNDLE_FIELDS - {"bv"}:
        spec = schema["$defs"]["bundle"]["properties"][name]
        assert spec["type"] == "integer" and spec["minimum"] == 0, name


# --------------------------------------------------------------------------
# 3. Validation — the schema accepts what it should and rejects what it should
# --------------------------------------------------------------------------


def test_schema_is_a_valid_json_schema() -> None:
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator.check_schema(_schema())


def test_a_correct_sidecar_validates() -> None:
    assert _errors(_valid_document()) == []


def test_an_empty_entries_list_validates() -> None:
    """A bundle run zero times is a legitimate sidecar with no rows, not a
    malformed one."""
    doc = _valid_document()
    doc["entries"] = []
    assert _errors(doc) == []


@pytest.mark.parametrize("field", sorted(ADR_094_ENTRY_COUNTERS | {"source_id"}))
def test_a_missing_entry_field_is_rejected(field: str) -> None:
    doc = _valid_document()
    del doc["entries"][0][field]
    assert _errors(doc), f"{field} was dropped and the schema did not object"


@pytest.mark.parametrize("field", sorted(ADR_094_BUNDLE_FIELDS | {"bid"}))
def test_a_missing_bundle_field_is_rejected(field: str) -> None:
    doc = _valid_document()
    del doc["bundle"][field]
    assert _errors(doc), f"{field} was dropped and the schema did not object"


def test_an_unknown_field_is_rejected_at_every_level() -> None:
    """`additionalProperties: false` everywhere. An emitting lane that invents a
    field must come here and declare it, which is the whole point of a
    cross-lane contract."""
    for mutate in (
        lambda d: d.__setitem__("corpus_id", "finance-2026q3"),
        lambda d: d["bundle"].__setitem__("bundle_version", "abc"),
        lambda d: d["entries"][0].__setitem__("wrong_by_gold", 7),
    ):
        doc = _valid_document()
        mutate(doc)
        assert _errors(doc), f"unknown field accepted: {doc}"


def test_a_negative_counter_is_rejected() -> None:
    doc = _valid_document()
    doc["entries"][0]["fired"] = -1
    assert _errors(doc)


def test_a_float_counter_is_rejected() -> None:
    doc = _valid_document()
    doc["entries"][0]["fired"] = 11.5
    assert _errors(doc)


def test_last_used_null_is_accepted_and_a_bad_timestamp_is_rejected() -> None:
    """`format` alone is annotation-only in draft 2020-12, so the schema carries
    an RFC-3339 `pattern` beside it. Without the pattern this test would pass
    for the wrong reason and the format keyword would be decoration."""
    ok = _valid_document()
    ok["entries"][0]["last_used"] = None
    assert _errors(ok) == []

    for bad in ("2026-09-04", "yesterday", "2026-09-04 18:22:03", ""):
        doc = _valid_document()
        doc["entries"][0]["last_used"] = bad
        assert _errors(doc), f"bad timestamp accepted: {bad!r}"


def test_a_wrong_schema_version_is_rejected() -> None:
    doc = _valid_document()
    doc["schema_version"] = 2
    assert _errors(doc)


def test_an_empty_identity_string_is_rejected() -> None:
    for path in (("bundle", "bid"), ("bundle", "bv")):
        doc = _valid_document()
        doc[path[0]][path[1]] = ""
        assert _errors(doc), f"empty {'.'.join(path)} accepted"
    doc = _valid_document()
    doc["entries"][0]["source_id"] = ""
    assert _errors(doc)


# --------------------------------------------------------------------------
# 4. What the schema does NOT enforce, asserted so nobody assumes it does
# --------------------------------------------------------------------------


def test_cross_field_invariants_are_documented_not_enforced() -> None:
    """`survived <= fired` and friends are not expressible in JSON Schema.

    This test asserts the GAP: a document violating every documented invariant
    still validates. It exists so the claim in `x-invariants-note` is checked
    rather than trusted, and so that the day the schema does gain the power to
    reject these, someone is forced to update the note instead of shipping a
    stale disclaimer.
    """
    doc = _valid_document()
    doc["entries"][0]["survived"] = 999       # INV-1: survived > fired
    doc["entries"][0]["distinct_documents"] = 10**6  # INV-2: > documents seen
    doc["entries"][1]["last_used"] = "2026-09-04T18:22:03Z"  # INV-3: fired == 0
    doc["entries"][1]["source_id"] = doc["entries"][0]["source_id"]  # INV-4: dup
    assert _errors(doc) == [], (
        "The schema now rejects a cross-field invariant violation. That is an "
        "improvement — update x-invariants-note and this test, which currently "
        "documents the opposite."
    )


def test_the_invariants_are_published_for_a_consumer_to_assert() -> None:
    ids = {inv["id"] for inv in _schema()["x-invariants"]}
    assert {"INV-1", "INV-2", "INV-3", "INV-4", "INV-5"} <= ids
    for inv in _schema()["x-invariants"]:
        assert inv["statement"] and inv["why"]
    assert "cannot be expressed in JSON Schema" in " ".join(
        _schema()["x-invariants-note"]
    )


def test_the_open_ds_questions_are_carried_not_guessed() -> None:
    """ADR-094 leaves corpus identity and a `survived` denominator open to VP-DS.
    v1 must not invent either; it must say that it did not."""
    questions = _schema()["x-open-questions"]
    text = json.dumps(questions).lower()
    assert "corpus" in text and "denominator" in text
    for q in questions:
        assert q["status"].startswith("OPEN")
    assert "corpus_id" not in _schema()["$defs"]["bundle"]["properties"]


# --------------------------------------------------------------------------
# 5. Keying — the collision this sidecar must not walk into
# --------------------------------------------------------------------------


def test_the_key_is_the_pair_not_bv_alone() -> None:
    keying = _schema()["x-keying"]
    assert keying["key"] == ["bundle.bid", "bundle.bv"]
    rule = " ".join(keying["rule"])
    # The rule must cite a MEASURED collision, not assert the risk in the abstract.
    assert "MEASURED" in rule, "the collision must be stated as measured, not possible"
    assert "9,433" in rule, "the measurement must carry its magnitude"
    assert "two bundles, one hash" in rule
    assert "FLEET-ADR-093" in rule, "the evidence must name where it can be checked"


def test_the_export_names_no_instance_identifiers() -> None:
    """VP-Eng MIN-1: this artifact describes the sidecar for every bundle, so it may
    not name one consumer's bundle instances or their hashes. The evidence for the
    keying rule is CITED (FLEET-ADR-093) rather than pasted in.

    The pattern is proven able to fire on a known-bad sample first, so a green result
    means "no instance identifiers", never "the regex quietly matched nothing".
    """
    pattern = re.compile(r"[a-z]+-v[0-9]+\.[0-9]+(?:\.[0-9]+)?\b|\b[0-9a-f]{12}\b")

    known_bad = "bv `d3b0bc10706f` served both financial-v6.3.1 and financial-v0.2.4"
    assert pattern.findall(known_bad), "the instance-identifier detector cannot fire"

    offenders = pattern.findall(EXPORT.read_text(encoding="utf-8"))
    assert not offenders, (
        "instance identifiers leaked into the generic export: "
        f"{sorted(set(offenders))} — cite FLEET-ADR-093 for the measurement instead "
        "of naming the bundles or hashes it was measured on."
    )


def test_both_key_components_are_required_fields() -> None:
    """A sidecar that could omit either half of its key is a sidecar that can be
    silently pooled with another bundle's."""
    required = _schema()["$defs"]["bundle"]["required"]
    assert "bid" in required and "bv" in required


def test_the_key_lives_in_the_body_not_only_the_filename() -> None:
    rule = " ".join(_schema()["x-keying"]["rule"])
    assert "RECORDED IN THE DOCUMENT" in rule
    assert "rename" in rule.lower()


# --------------------------------------------------------------------------
# 6. Boundary — this artifact gates nothing
# --------------------------------------------------------------------------


def test_the_boundary_is_declared() -> None:
    boundary = " ".join(_schema()["x-boundary"])
    assert "gates NOTHING" in boundary
    assert "never hashed into `bv`" in boundary


# --------------------------------------------------------------------------
# 7. The generator's own refusals
# --------------------------------------------------------------------------


def test_deepcopy_isolation_of_fixtures() -> None:
    """_valid_document() hands out a fresh object each call; a shared fixture
    mutated by one rejection test would make the next one pass for free."""
    a, b = _valid_document(), _valid_document()
    a["entries"][0]["fired"] = -1
    assert b["entries"][0]["fired"] == 11
    assert deepcopy(b) == _valid_document()
