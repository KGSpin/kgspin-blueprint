"""Every sha256 this package declares for one of its own files is checked, so a changed file fails the suite.

Covered here: the flow checksums (`references/flows/PUBLIC-CHECKSUMS.json`), the genre hashes the grandfathered
normalizer entries pin (`references/normalizers-grandfathered.yaml`), the hashes `examples/README.md` states for
the shipped compiled bundles, and `references/FILE-CHECKSUMS.json`, which declares every other shipped file under
`references/` and `examples/` (genres, language packs, pipelines, contracts, examples, the failure codes, the lorem
bed, the WordNet 3.0 word list). The word list's own `manifest.json` is also held to its files. The schema files and
the sidecar schema are covered by `test_schema_archive_immutability.py`.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _flow_checksums() -> dict:
    return json.loads((ROOT / "references/flows/PUBLIC-CHECKSUMS.json").read_text(encoding="utf-8"))["files"]


def test_every_shipped_flow_is_in_the_flow_checksums():
    shipped = sorted(p.name for p in (ROOT / "references/flows").glob("*.FLOW-v6.3.yaml"))
    assert shipped and sorted(_flow_checksums()) == shipped


@pytest.mark.parametrize("name", sorted(_flow_checksums()))
def test_a_flow_hashes_to_its_declared_checksum(name):
    assert _sha(ROOT / "references/flows" / name) == _flow_checksums()[name]["sha256"], name


def test_every_grandfathered_genre_hash_matches_its_genre_file():
    entries = yaml.safe_load((ROOT / "references/normalizers-grandfathered.yaml").read_text(encoding="utf-8"))["entries"]
    assert entries
    for entry in entries:
        assert _sha(ROOT / entry["genre"]) == entry["genre_sha256"], (entry["genre"], entry["field"])


#: the shipped compiled bundles whose sha256 `examples/README.md` states (the other hashes it states are of the
#: benchmarked bundles, which are not shipped)
README_STATED = ("twowiki.v6.3.48.compiled.json", "financial.v6.3.48.compiled.json")


@pytest.mark.parametrize("name", README_STATED)
def test_the_readme_states_the_shipped_compiled_bundles_hash(name):
    text = (ROOT / "examples/README.md").read_text(encoding="utf-8")
    stated = set(re.findall(r"sha256 `([0-9a-f]{64})`", text))
    assert _sha(ROOT / "examples" / name) in stated, f"examples/README.md does not state the sha256 of {name}"


# -- every other shipped reference and example file: references/FILE-CHECKSUMS.json -----------------------------

def _file_checksums() -> dict:
    return json.loads((ROOT / "references/FILE-CHECKSUMS.json").read_text(encoding="utf-8"))["files"]


#: files an operating system or editor leaves behind; never shipped, never declared
OS_JUNK = frozenset({".DS_Store", "Thumbs.db", "desktop.ini"})
#: a folder with its own checksum file: every file in it but that file and its README is declared there
OWN_CHECKSUMS = ("references/schemas", "references/flows")


def _shipped(folder: str) -> list[str]:
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / folder).rglob("*")
                  if p.is_file() and p.name not in OS_JUNK)


def _shipped_unlisted_elsewhere() -> list[str]:
    out = []
    for rel in _shipped("references") + _shipped("examples"):
        if (rel.endswith("/README.md") or rel == "references/FILE-CHECKSUMS.json"
                or rel.startswith(tuple(f + "/" for f in OWN_CHECKSUMS))):
            continue
        out.append(rel)
    return sorted(out)


def test_every_shipped_reference_and_example_file_is_declared():
    assert sorted(_file_checksums()) == _shipped_unlisted_elsewhere(), (
        "references/FILE-CHECKSUMS.json must name every shipped file under references/ and examples/ that no other "
        "checksum file covers, and nothing else")


@pytest.mark.parametrize("folder", OWN_CHECKSUMS)
def test_a_folder_with_its_own_checksums_ships_only_declared_files(folder):
    declared = set(json.loads((ROOT / folder / "PUBLIC-CHECKSUMS.json").read_text(encoding="utf-8"))["files"])
    shipped = {rel[len(folder) + 1:] for rel in _shipped(folder)} - {"PUBLIC-CHECKSUMS.json", "README.md"}
    assert shipped == declared, f"{folder}: shipped but undeclared {sorted(shipped - declared)}, " \
                                f"declared but absent {sorted(declared - shipped)}"


@pytest.mark.parametrize("rel", sorted(_file_checksums()))
def test_a_reference_or_example_file_hashes_to_its_declared_checksum(rel):
    assert _sha(ROOT / rel) == _file_checksums()[rel], f"{rel} no longer hashes to its declared sha256"


# -- the ordinary-word list: references/lexicon/wordnet-3.0/manifest.json ----------------------------------------

LEXICON = ROOT / "references/lexicon/wordnet-3.0"


def test_the_word_list_ships_its_licence_and_only_the_files_its_manifest_declares():
    declared = json.loads((LEXICON / "manifest.json").read_text(encoding="utf-8"))["files"]
    assert "LICENSE" in declared
    assert set(declared) == {p.name for p in LEXICON.iterdir() if p.is_file() and p.name not in OS_JUNK} - {"manifest.json"}


@pytest.mark.parametrize("name", sorted(json.loads((LEXICON / "manifest.json").read_text(encoding="utf-8"))["files"]))
def test_a_word_list_file_hashes_to_its_manifest_entry(name):
    want = json.loads((LEXICON / "manifest.json").read_text(encoding="utf-8"))["files"][name]
    data = (LEXICON / name).read_bytes()
    assert (hashlib.sha256(data).hexdigest(), len(data)) == (want["sha256"], want["bytes"]), name
