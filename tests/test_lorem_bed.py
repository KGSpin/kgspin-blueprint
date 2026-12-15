"""The lorem bed (references/beds/lorem/): complete, current, reproducible, and free of addresses, paths and credentials.

kgspin-core's engine-contract tests read this bed at a pinned blueprint version, so a defect here is a defect in the
engine's test suite. These tests need no model.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from scripts.beds import lorem_manifest

REPO = Path(__file__).resolve().parents[1]
BED = REPO / "references/beds/lorem"
INSTANCE = BED / "bundle/lorem.v6.3.48.yaml"
COMPILED = BED / "bundle/lorem.v6.3.48.compiled.json"
IDEAL_FORMAT = "kgspin-lorem-ideal/1"
PASSAGES = sorted(p for p in (BED / "passages").iterdir() if p.is_dir())


def _bundle() -> dict:
    return yaml.safe_load(INSTANCE.read_text(encoding="utf-8"))


def test_the_manifest_is_current():
    assert (BED / "manifest.json").read_text(encoding="utf-8") == lorem_manifest.dumps(lorem_manifest.build()), (
        "references/beds/lorem/manifest.json is stale: run `python -m scripts.beds.lorem_manifest build`")


def test_every_field_of_the_bundle_has_a_manifest_entry():
    from scripts.v63 import bed_manifest as bm
    manifest = json.loads((BED / "manifest.json").read_text(encoding="utf-8"))
    assert not bm.missing_entries(_bundle(), manifest)
    assert not bm.malformed_entries(manifest)


def test_the_bundle_says_what_it_is_for():
    ident = _bundle()["identity"]
    assert ident["kind"] == "conformance_bed"
    assert ident["description"].startswith("For engine testing, not for use.")
    assert "FOR ENGINE TESTING, NOT FOR USE" in INSTANCE.read_text(encoding="utf-8").splitlines()[0]


# What `bed_manifest.fields()` and `leaf_map()` give for each shipped example. The typed-leaf listing and the cue-token
# `weight` leaf apply to an instance declaring `identity.kind: conformance_bed` only, so these counts must not move
# when the bed's rules change.
_EXAMPLE_FIELDS = {"financial": (321, 0), "twowiki": (745, 0), "twowiki-sr": (748, 0)}


@pytest.mark.parametrize("example", sorted(_EXAMPLE_FIELDS))
def test_the_bed_rules_leave_the_shipped_examples_as_they_were(example: str):
    from scripts.v63 import bed_manifest as bm
    doc = yaml.safe_load((REPO / f"examples/{example}.v6.3.48.yaml").read_text(encoding="utf-8"))
    assert doc["identity"].get("kind") != "conformance_bed"
    fields = bm.fields(doc)
    assert (len(fields), len(bm.leaf_map(doc))) == _EXAMPLE_FIELDS[example]
    weight_slots = {slot for fid, slot in fields if ".cues.tokens[" in fid and fid.endswith(".weight")}
    assert weight_slots <= {"relationships/<REL_NAME>/cues/tokens"}


def test_the_bed_lists_typed_leaves_and_the_cue_weight_leaf():
    from scripts.v63 import bed_manifest as bm
    fields = bm.fields(_bundle())
    assert bm.leaf_map(_bundle())
    assert {slot for fid, slot in fields if ".cues.tokens[" in fid and fid.endswith(".weight")} == {
        "relationships/<REL_NAME>/cues/tokens/weight"}


@pytest.mark.parametrize("pdir", PASSAGES, ids=[p.name for p in PASSAGES])
def test_each_passage_has_its_text_its_fields_and_an_ideal_graph_in_the_bundle_s_terms(pdir: Path):
    doc = _bundle()
    types = {t for parent in doc["ontology"].values() if isinstance(parent, dict)
             for t, v in parent.items() if isinstance(v, dict) and "definition" in v}
    predicates = set(doc["relationships"])
    text = (pdir / "passage.txt").read_text(encoding="utf-8")
    meta = json.loads((pdir / "passage.json").read_text(encoding="utf-8"))
    ideal = json.loads((pdir / "ideal.json").read_text(encoding="utf-8"))
    assert text.strip() and meta["passage"] == ideal["passage"] == pdir.name
    assert meta["fields"], "a passage exercises at least one bundle field"
    assert ideal["format"] == IDEAL_FORMAT
    assert set(ideal) <= {"format", "passage", "entities", "relationships", "absent_entities",
                          "absent_relationships", "no_other_relationships"}
    names = set()
    for e in ideal["entities"]:
        assert e["type"] in types, f"{e['name']}: {e['type']} is not a type of the lorem bundle"
        names |= {e["name"], *e.get("also", [])}
    for r in ideal["relationships"] + ideal.get("absent_relationships", []):
        assert r["predicate"] in predicates, f"{r['predicate']} is not a relationship of the lorem bundle"
    for r in ideal["relationships"]:
        assert {r["subject"], r["object"]} <= names, f"{r}: an endpoint is not one of the ideal graph's entities"
    if meta.get("main_entity"):
        assert meta["main_entity"] in text


def test_the_compiled_bundle_is_what_the_instance_compiles_to(tmp_path):
    pytest.importorskip("kgspin_core", reason="the compiler resolves include lists with kgspin-core's list layer")
    out = tmp_path / "bundle.json"
    proc = subprocess.run([sys.executable, "-m", "scripts.v63.compile_v63", "--instance", str(INSTANCE),
                           "--output", str(out)], cwd=REPO, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    fresh, shipped = json.loads(out.read_text()), json.loads(COMPILED.read_text())
    # the one leaf that names the installed engine rather than the instance
    for doc in (fresh, shipped):
        doc.get("compile_provenance", {}).pop("engine", None)
    assert fresh == shipped


#: The master-data sets the lorem bundle's `master_data` URIs name: set -> (source name, MasterSet kind, record type).
MASTER_SETS = {"master/lorem/commercial_offering": ("lorem_offering", "offering_master", "COMMERCIAL_OFFERING"),
               "master/lorem/company": ("lorem_company", "company_master", "COMPANY")}
#: The program the snapshot pointer records for each source: nobody runs one; the records are kept by hand.
HAND = {"name": "maintained by hand; no script in this repository regenerates it",
        "code_sha": "unresolvable-hand-maintained-rev"}
RULE_VERSION = "none: the lorem master records are maintained by hand; no resolution rules apply"


def expected_snapshot_pointer(master_data: dict) -> dict:
    """The snapshot pointer that is true to master-data.json, derived with kgspin-interface's own rules.

    Each set's MasterSet holds one entity per distinct record id of its record type (name: the id's surface part,
    aliases: the surfaces of its records); `export_hash` is `master_set_export_hash` of it and `entity_count` its
    size; `content_hash` is `sha256_hex` of the records; the id is `MasterSnapshot.seal`'s."""
    from kgspin_interface.graph_store import Entity
    from kgspin_interface.hashing import sha256_hex
    from kgspin_interface.ingest import MasterSet
    from kgspin_interface.master_snapshot import MasterSnapshot, master_set_export_hash
    from kgspin_interface.provenance import ProvenanceTriple

    records = master_data["records"]
    sources = []
    for _set, (name, kind, rtype) in sorted(MASTER_SETS.items()):
        by_id: dict = {}
        for rec in records.values():
            if rec["type"] == rtype:
                by_id.setdefault(rec["id"], []).append(rec["surface"])
        entities = tuple(Entity(entity_id=eid, entity_type=rtype, name=eid.split(":", 2)[2], master_type=kind,
                                aliases=tuple(sorted(surfaces))) for eid, surfaces in sorted(by_id.items()))
        mset = MasterSet(kind=kind, entities=entities, source=ProvenanceTriple(
            code_sha=HAND["code_sha"], bundle_version="lorem", pipeline_version="master-data.json"))
        sources.append({"name": name, "kind": kind, "export_hash": master_set_export_hash(mset),
                        "entity_count": len(entities), "program": dict(HAND)})
    snap = MasterSnapshot.seal(domain="lorem", content_hash=sha256_hex(records), sources=sources,
                               rule_version=RULE_VERSION,
                               sets=[{"name": s, "sources": [n]} for s, (n, _k, _t) in sorted(MASTER_SETS.items())])
    return snap.model_dump(mode="json")


def test_the_master_data_snapshot_pointer_is_true_to_master_data_json():
    pytest.importorskip("kgspin_interface", reason="the pointer is derived with kgspin-interface's snapshot model")
    want = expected_snapshot_pointer(json.loads((BED / "master-data.json").read_text(encoding="utf-8")))
    pointers = sorted((REPO / "references/masterdata/lorem/snapshots").glob("*.manifest.json"))
    assert [p.name for p in pointers] == [f"{want['snapshot_id']}.manifest.json"]
    assert json.loads(pointers[0].read_text(encoding="utf-8")) == want
    uris = {f"{s}@sha256-{want['snapshot_id']}" for s in MASTER_SETS}
    assert uris >= set(re.findall(r"master/lorem/[a-z_]+@sha256-[0-9a-f]{64}", INSTANCE.read_text(encoding="utf-8")))


def test_every_master_record_is_named_by_a_passage():
    md = json.loads((BED / "master-data.json").read_text(encoding="utf-8"))
    assert md["n_records"] == len(md["records"])
    texts = {p.name: (p / "passage.txt").read_text(encoding="utf-8") for p in PASSAGES}
    for key, rec in md["records"].items():
        named = sorted(pid for pid, t in texts.items() if rec["surface"].casefold() in t.casefold())
        assert named, f"master record {key!r} is named by no passage"
        assert md["provenance"][key]["passages"] == named


#: Generic leak patterns for the files this bed adds: e-mail addresses, absolute host paths, credentials in a URL.
DENY = {
    "e-mail address": re.compile(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", re.IGNORECASE),
    "absolute host path": re.compile(r"(?<![\w.])(/Users/|/home/|/private/|/Volumes/|[A-Za-z]:\\Users\\)"),
    "credentials in a URL": re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]+:[^/\s@]+@", re.IGNORECASE),
}
SCANNED = [p for root in (BED, REPO / "references/masterdata/lorem", REPO / "scripts/beds")
           for p in sorted(root.rglob("*")) if p.is_file() and p.suffix != ".pyc"]


@pytest.mark.parametrize("path", SCANNED, ids=[p.relative_to(REPO).as_posix() for p in SCANNED])
def test_no_leaked_addresses_paths_or_credentials(path: Path):
    hits = []
    for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        for rule, rx in DENY.items():
            if rx.search(line):
                hits.append(f"{path.relative_to(REPO)}:{n}: {rule}")
    assert not hits, "\n".join(hits[:20])
