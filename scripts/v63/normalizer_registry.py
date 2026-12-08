"""A genre's ingest chain must name REGISTERED normalizers (DESIGN-20261005, lane N2).

    python -m scripts.v63.normalizer_registry check [GENRE.yaml ...]
    python -m scripts.v63.normalizer_registry occurrences

WHY. Every genre names its raw->text chain, and until 2026-10-05 every name carried
`@UNREGISTERED` because nothing resolved a name to code. The demo app (lane N1)
now builds the registry the names resolve against. This module is the blueprint
half: a genre may only pin a `name@version` that registry mints, so changing the
PDF engine is a genre version bump, never a silent swap (CEO 2026-10-05).

THE RULE, per component (`ingest.normalizer` and each `ingest.plugins[i]`):

  normalizer_malformed                       not `name@version`
  normalizer_unregistered_not_grandfathered  `@UNREGISTERED`, and no exact entry
                                             (genre file, field, value) in the
                                             grandfather list
  normalizer_grandfather_stale               listed, but the genre file's sha256
                                             is not the sha the entry was taken at
  normalizer_version_unpinned                a version that is not MAJOR.MINOR.PATCH
                                             (a range, `latest`, `1.28`, ...)
  normalizer_not_registered                  pinned, but `name@version` is not in
                                             references/normalizers.yaml

and per grandfather entry:

  normalizer_grandfather_unused              an entry for this genre file whose
                                             (field, value) the file no longer
                                             carries — the genre registered and the
                                             entry must be removed

GRANDFATHERING IS EXPLICIT AND ONLY SHRINKS. The list was taken once, on
2026-10-05, from every `@UNREGISTERED` on disk. Removing an entry is how a genre
gets registered; nothing in this module writes the list (a generator that could
re-take it would grandfather whatever it found).

`normalizer: null` with `plugins: []` is the DECLARED EMPTY CHAIN (genre schema,
2026-09-28) and carries no component to check. Every other shape problem of the
block (absent `plugins`, absent `text_of_record`) is `ingest.py`'s, reported as a
warning; this module refuses only what it names above.

This module knows the SHAPE of an entry and the files it reads. It names no
normalizer: which names exist is registry content, in references/normalizers.yaml.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "references" / "normalizers.yaml"
GRANDFATHERED = REPO / "references" / "normalizers-grandfathered.yaml"
GENRES = REPO / "references" / "genres"

UNREGISTERED = "UNREGISTERED"

#: `name@version`. A registry name is lower_snake, optionally dotted into a family
#: and an engine (`family.engine`) — the shape N1's registry mints.
ENTRY = re.compile(r"^(?P<name>[a-z0-9_]+(?:\.[a-z0-9_]+)*)@(?P<version>\S+)$")
#: A PINNED version: exactly MAJOR.MINOR.PATCH, optionally a pre-release/build tag.
PINNED = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")

MALFORMED = "normalizer_malformed"
NOT_GRANDFATHERED = "normalizer_unregistered_not_grandfathered"
STALE = "normalizer_grandfather_stale"
UNPINNED = "normalizer_version_unpinned"
NOT_REGISTERED = "normalizer_not_registered"
UNUSED = "normalizer_grandfather_unused"
CODES = (MALFORMED, NOT_GRANDFATHERED, STALE, UNPINNED, NOT_REGISTERED, UNUSED)


@dataclass(frozen=True)
class Refusal:
    code: str
    field: str
    value: str
    message: str

    def __str__(self) -> str:
        return f"{self.code}: {self.field} = {self.value!r} — {self.message}"


@dataclass(frozen=True)
class Grandfathered:
    genre: str          # repo-relative posix path of the genre file
    field: str          # `ingest.normalizer` | `ingest.plugins[i]`
    value: str
    genre_sha256: str


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def record_path(path: Path | str) -> str:
    """The key a grandfather entry is listed under: repo-relative posix, or the
    absolute path for a file outside the repo (which no entry can match)."""
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


@lru_cache(maxsize=None)
def _registry(path: str) -> frozenset[tuple[str, str]]:
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return frozenset((str(e["name"]), str(e["version"]))
                     for e in doc.get("normalizers") or [])


@lru_cache(maxsize=None)
def _grandfathered(path: str) -> tuple[Grandfathered, ...]:
    doc = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return tuple(Grandfathered(genre=str(e["genre"]), field=str(e["field"]),
                               value=str(e["value"]), genre_sha256=str(e["genre_sha256"]))
                 for e in doc.get("entries") or [])


def registry(path: Path | str = REGISTRY) -> frozenset[tuple[str, str]]:
    return _registry(str(path))


def grandfathered(path: Path | str = GRANDFATHERED) -> tuple[Grandfathered, ...]:
    return _grandfathered(str(path))


def components(document: object) -> list[tuple[str, object]]:
    """(field path, declared value) for every component the chain names.
    The declared empty chain (`normalizer: null`) contributes no normalizer."""
    if not isinstance(document, dict) or not isinstance(document.get("ingest"), dict):
        return []
    block = document["ingest"]
    out: list[tuple[str, object]] = []
    if block.get("normalizer") is not None:
        out.append(("ingest.normalizer", block["normalizer"]))
    plugins = block.get("plugins")
    if isinstance(plugins, list):
        out.extend((f"ingest.plugins[{i}]", entry) for i, entry in enumerate(plugins))
    return out


def refusals(document: object, *, path: Path | str, data: bytes | None = None,
             registry_path: Path | str = REGISTRY,
             grandfather_path: Path | str = GRANDFATHERED) -> list[Refusal]:
    """Every refusal for one genre document. `path` keys the grandfather lookup
    (`record_path`); `data` is the file's bytes (read from `path` when omitted)."""
    key = record_path(path)
    if data is None:
        data = Path(path).read_bytes()
    sha = _sha(data)
    known = registry(registry_path)
    listed = [g for g in grandfathered(grandfather_path) if g.genre == key]
    out: list[Refusal] = []
    seen: set[tuple[str, str]] = set()
    for field, raw in components(document):
        value = str(raw if raw is not None else "").strip()
        seen.add((field, value))
        match = ENTRY.match(value)
        if match is None:
            out.append(Refusal(MALFORMED, field, value,
                               "a chain component is `name@version`"))
            continue
        name, version = match["name"], match["version"]
        if version == UNREGISTERED:
            entry = next((g for g in listed if g.field == field and g.value == value), None)
            if entry is None:
                out.append(Refusal(NOT_GRANDFATHERED, field, value,
                                   f"`@{UNREGISTERED}` is accepted only for an exact entry "
                                   f"in {record_path(grandfather_path)}, and {key} has none "
                                   "for this field — name a registered normalizer from "
                                   f"{record_path(registry_path)}"))
            elif entry.genre_sha256 != sha:
                out.append(Refusal(STALE, field, value,
                                   f"grandfathered at {key} sha256 {entry.genre_sha256[:16]}…, "
                                   f"the file is now {sha[:16]}… — register the chain (and "
                                   "remove the entry), or re-confirm the entry in review"))
            continue
        if not PINNED.match(version):
            out.append(Refusal(UNPINNED, field, value,
                               f"version {version!r} is not pinned (MAJOR.MINOR.PATCH)"))
            continue
        if (name, version) not in known:
            out.append(Refusal(NOT_REGISTERED, field, value,
                               f"{name}@{version} is not in {record_path(registry_path)}"))
    for entry in listed:
        if (entry.field, entry.value) not in seen:
            out.append(Refusal(UNUSED, entry.field, entry.value,
                               f"{key} no longer carries this value — remove the entry "
                               f"from {record_path(grandfather_path)}"))
    return out


def check_file(path: Path | str, **kwargs) -> list[Refusal]:
    data = Path(path).read_bytes()
    return refusals(yaml.safe_load(data.decode("utf-8")), path=path, data=data, **kwargs)


def occurrences(root: Path = GENRES) -> list[Grandfathered]:
    """Every `@UNREGISTERED` component on disk under `root`, with the file sha.
    A REPORT, never a writer: it is how the list was taken and how a reviewer
    compares it with the tree; it does not touch the grandfather file."""
    out: list[Grandfathered] = []
    for path in sorted(root.rglob("*.yaml")):
        data = path.read_bytes()
        doc = yaml.safe_load(data.decode("utf-8"))
        for field, raw in components(doc):
            value = str(raw or "").strip()
            match = ENTRY.match(value)
            if match and match["version"] == UNREGISTERED:
                out.append(Grandfathered(record_path(path), field, value, _sha(data)))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check", help="refusals for genre files (default: all under references/genres)")
    check.add_argument("paths", nargs="*", type=Path)
    sub.add_parser("occurrences", help="every @UNREGISTERED on disk, with the file sha")
    args = ap.parse_args(argv)
    if args.cmd == "occurrences":
        for g in occurrences():
            print(f"{g.genre}\t{g.field}\t{g.value}\t{g.genre_sha256}")
        return 0
    paths = args.paths or sorted(GENRES.rglob("*.GENRE-*.yaml"))
    failed = 0
    for path in paths:
        found = check_file(path)
        failed += bool(found)
        print(f"{'REFUSED' if found else 'ok     '}  {record_path(path)}")
        for refusal in found:
            print(f"    {refusal}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
