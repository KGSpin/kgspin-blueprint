"""The language-pack contract fixtures conform to the contract note's field list.

Until the pack-list compile lands, these tests check the fixtures against the contract note's own field list. Once it
lands, a further test compares the sample with a real 6.3.44 compile (a dated contract amendment records any change).
"""
import hashlib
import json
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "adr110"
SAMPLE = FIX / "compiled-linguistic-packs-sample.json"
NEGATIVE = FIX / "compiled-linguistic-packs-negative.json"

#: The contract: no per-entry `case`, no `override`; one `case` in the block's attributes.
ENTRY_KEYS = {"form", "enabled", "elf_codes", "languages", "jurisdictions", "source", "source_kind", "aliases"}
LP_KEYS = {"pinned", "packs", "included", "vocabulary", "vocabulary_digest", "refs_resolved", "literals", "attributes",
           "sources"}  # `sources`: one source per inlined block
RETIRED = {"corporate_suffixes", "corporate_legal_suffixes"}


def _load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def _digest(vocab):
    return hashlib.sha256(json.dumps(vocab, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def _key(form):
    """The contract's matching key: NFC, casefold, letters and digits only."""
    return "".join(c for c in unicodedata.normalize("NFC", form).casefold() if c.isalnum())


@pytest.fixture(scope="module")
def sample():
    return _load(SAMPLE)


def test_envelope(sample):
    assert sample["artifact_format"] == 4
    assert sample["bundle_schema_version"] == "6.3.44"
    assert "linguistic_pack" not in sample, "singular key is absent at format 4"
    assert "pack_digest" not in sample["compile_provenance"]
    assert set(sample["linguistic_packs"]) == LP_KEYS


def test_pins_packs_and_included(sample):
    lp = sample["linguistic_packs"]
    assert lp["pinned"] == ["linguistic/global@1.0.0", "linguistic/en@7.0.0"]
    names = [p["name"] for p in lp["packs"]]
    assert names == ["global-linguistic", "en-linguistic"]
    union = sorted({b for p in lp["packs"] for b in p["included"]})
    assert lp["included"] == union == sorted(lp["vocabulary"])
    seen = [b for p in lp["packs"] for b in p["included"]]
    assert len(seen) == len(set(seen)), "a block name appears in two packs"
    glob = lp["packs"][0]
    assert all(set(i) == {"pack", "version", "block"} and i["block"] == "legal_forms" for i in glob["imports"])
    assert "imports" not in lp["packs"][1]


def test_vocabulary_digest_formula(sample):
    lp = sample["linguistic_packs"]
    assert lp["vocabulary_digest"] == _digest(lp["vocabulary"])


def test_retired_blocks_absent(sample):
    assert not RETIRED & set(sample["linguistic_packs"]["vocabulary"])
    assert not RETIRED & set(sample["linguistic_packs"]["included"])


def test_legal_form_entries(sample):
    forms = sample["linguistic_packs"]["vocabulary"]["corporate_legal_forms"]
    assert forms, "block present"
    for e in forms:
        assert set(e) == ENTRY_KEYS, e["form"]
        assert e["enabled"] is True, "compile inlines enabled entries only"
        assert e["source_kind"] in {"published", "corpus-observed"}
        assert unicodedata.normalize("NFC", e["form"]) == e["form"]
        for a in e["aliases"]:
            assert _key(a) == _key(e["form"]), f"alias {a!r} is not in the class of {e['form']!r}"
    assert [e["form"] for e in forms] == sorted(e["form"] for e in forms), "codepoint order of NFC form"
    keys = [_key(e["form"]) for e in forms]
    assert len(keys) == len(set(keys)), "one entry per normalised key"
    # the fixture carries what the contract promises consumers will meet
    assert any(" " in e["form"] for e in forms), "a multi-token form"
    assert any(e["aliases"] for e in forms), "an alias class"
    assert any(e["source_kind"] == "corpus-observed" for e in forms)


def test_no_evidence_pointers_beyond_opaque_ids(sample):
    for e in sample["linguistic_packs"]["vocabulary"]["corporate_legal_forms"]:
        for s in e["source"]:
            if s.startswith("corpus-observed:"):
                assert s.split(":", 1)[1].startswith("EV-"), "opaque evidence row id only"
                assert "@" not in s and "/" not in s


def test_attributes(sample):
    lp = sample["linguistic_packs"]
    a = lp["attributes"]["corporate_legal_forms"]
    assert a["position"] == "end_of_name"
    assert "case" not in a and "final_period" not in a, "one key, case and punctuation ignored"
    assert a["consolidated_from"] == [i["pack"] for i in lp["packs"][0]["imports"]]


def test_pack_digests_cover_declared_and_imported(sample):
    lp = sample["linguistic_packs"]
    pds = sample["compile_provenance"]["pack_digests"]
    want = set(lp["pinned"]) | {i["pack"] for i in lp["packs"][0]["imports"]}
    assert set(pds) == want
    assert all(len(v) == 16 and int(v, 16) >= 0 for v in pds.values())


def test_company_anchors(sample):
    lp = sample["linguistic_packs"]
    anchors = sample["ontology"]["effective_lists"]["COMPANY"]["anchors"]
    legal = [a for a in anchors if a["source"] == "linguistic/vocabulary/corporate_legal_forms"]
    cue = [a for a in anchors if a["source"] == "linguistic/vocabulary/company_cue_words"]
    assert len(legal) == 1 and len(cue) == 1
    expect = [t for e in lp["vocabulary"]["corporate_legal_forms"] for t in [e["form"], *e["aliases"]]]
    assert legal[0]["tokens"] == expect
    assert "case" not in legal[0], "no per-case anchor split; case is looked up in the block"
    assert cue[0]["tokens"] == lp["vocabulary"]["company_cue_words"]
    assert cue[0]["surface"] == "keep", "cue words are typing-only"
    assert lp["vocabulary"]["company_cue_words"] == ["Association", "Bancorp", "Bank", "Company", "Partners"]


def test_negative_differs_by_one_disabled_entry(sample):
    neg = _load(NEGATIVE)
    sv = sample["linguistic_packs"]["vocabulary"]["corporate_legal_forms"]
    nv = neg["linguistic_packs"]["vocabulary"]["corporate_legal_forms"]
    extra = [e for e in nv if e not in sv]
    assert len(extra) == 1 and len(nv) == len(sv) + 1
    bad = extra[0]
    assert bad["enabled"] is False and bad["disabled_reason"]
    assert bad["form"] in sample["linguistic_packs"]["vocabulary"]["company_cue_words"], "a company cue word is the disabled kind"
    # a reader's enabled filter recovers the sample's block exactly
    assert [e for e in nv if e.get("enabled", True)] == sv
    assert neg["linguistic_packs"]["vocabulary_digest"] == _digest(neg["linguistic_packs"]["vocabulary"])
    # everything outside the block is identical
    s2, n2 = json.loads(json.dumps(sample)), json.loads(json.dumps(neg))
    for d in (s2, n2):
        d["linguistic_packs"]["vocabulary"].pop("corporate_legal_forms")
        d["linguistic_packs"].pop("vocabulary_digest")
    assert s2 == n2
