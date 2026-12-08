"""The one URI grammar (ruling A3), and resolution against a linguistic pack.

    <artifact>/<path...>/<list>[@<version>]

Ratified properties: lower_snake segments, arbitrary depth following the target
artifact's tree, artifact in {linguistic, master, calib, genre}. One grammar
shared by the rubric, includes, and the migration map (MODEL.md sect. 6).

Two kinds of failure are reported separately and must not be conflated:

  MALFORMED   — the string is not a URI under the grammar. A gate error.
  UNRESOLVED  — well-formed, but nothing at that address in the artifact given.
                Cross-artifact key validation happens AT COMPILE, where the
                compiler holds the full set (A13); a bundle checked alone cannot
                resolve master/ or calib/ addresses and says so rather than
                guessing.
"""

from __future__ import annotations

import re
from pathlib import Path
from dataclasses import dataclass, field

ARTIFACTS = ("linguistic", "master", "calib", "genre")

# Ratified: lower_snake. Digits allowed inside a segment (v2, en_gb); a segment
# may not start with a digit or an underscore.
SEGMENT = re.compile(r"^[a-z][a-z0-9_]*$")

# The version tail is deliberately permissive (`6`, `current`, `2026-09`): the
# ratified grammar constrains SEGMENTS, and says nothing about version tokens.
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


@dataclass
class Uri:
    artifact: str
    path: tuple[str, ...]
    version: str | None = None
    raw: str = ""

    @property
    def list_name(self) -> str:
        return self.path[-1] if self.path else ""

    def __str__(self) -> str:
        base = "/".join((self.artifact,) + self.path)
        return f"{base}@{self.version}" if self.version else base


@dataclass
class UriProblem:
    raw: str
    reason: str


def parse(raw: str) -> tuple[Uri | None, UriProblem | None]:
    """Parse a URI. Returns (uri, None) or (None, problem)."""
    if not isinstance(raw, str) or not raw.strip():
        return None, UriProblem(str(raw), "not a string")
    text = raw.strip()
    version = None
    if "@" in text:
        text, _, version = text.partition("@")
        if not VERSION.match(version):
            return None, UriProblem(raw, f"version tail {version!r} is empty or malformed")
    parts = text.split("/")
    if len(parts) < 2:
        return None, UriProblem(
            raw, "a URI is <artifact>/<path...>/<list> — this has no path below the artifact"
        )
    artifact, path = parts[0], tuple(parts[1:])
    if artifact not in ARTIFACTS:
        return None, UriProblem(
            raw, f"artifact {artifact!r} is not one of {', '.join(ARTIFACTS)}"
        )
    bad = [p for p in path if not SEGMENT.match(p)]
    if bad:
        return None, UriProblem(
            raw,
            "segment(s) "
            + ", ".join(repr(b) for b in bad)
            + " are not lower_snake (ratified A3 grammar)",
        )
    return Uri(artifact, path, version, raw), None


@dataclass
class PackIndex:
    """Every addressable list in a pack instance, indexed two ways.

    `by_path` is the truth: the full path from the pack root, which is what a
    conforming URI addresses. `by_leaf` exists ONLY to explain a near miss —
    `linguistic/office_titles` resolves nowhere, and a gate that merely says
    "unresolved" leaves the reader to hunt for the section name. It never
    silently accepts a short address.
    """

    by_path: dict[tuple[str, ...], list[str]] = field(default_factory=dict)
    by_leaf: dict[str, list[tuple[str, ...]]] = field(default_factory=dict)

    def tokens(self) -> set[str]:
        out: set[str] = set()
        for values in self.by_path.values():
            out.update(values)
        return out


def index_pack(pack: dict) -> PackIndex:
    """Index every `values:` list in a pack instance by its path from the root.

    Walks generically: the pack's SECTIONS are schema-declared (vocabulary,
    word_classes, morphology, semantics) and have changed twice in one week, so
    the index is derived from the instance's shape rather than from a section
    list this module would have to keep chasing.
    """
    index = PackIndex()

    def walk(node: object, path: tuple[str, ...]) -> None:
        if not isinstance(node, dict):
            return
        # A list-bearing node declares `values:` (vocabulary style) or IS a bare
        # list under its name (word_classes/semantics style).
        values = node.get("values")
        if isinstance(values, list):
            _record(index, path, [v for v in values if isinstance(v, str)])
            return
        for key, child in node.items():
            if key.startswith("_") or key in {"description", "consumers", "provenance", "example"}:
                continue
            if isinstance(child, list):
                _record(index, path + (key,), [v for v in child if isinstance(v, str)])
            elif isinstance(child, dict):
                walk(child, path + (key,))

    for section, node in pack.items():
        if section.startswith("_") or section == "identity":
            continue
        walk(node, (section,))
    return index


def _record(index: PackIndex, path: tuple[str, ...], values: list[str]) -> None:
    index.by_path[path] = values
    index.by_leaf.setdefault(path[-1], []).append(path)


#: The include-era entry reference, schema 6.3.47 on: `<file>@<X.Y.Z>#<list>`, as kgspin-core's include resolver
#: (`kgspin_core.compile.includes._REF_RE`) reads it when the compiler hands it the bundle. The file is
#: `<file>@<X.Y.Z>.yaml` under `references/common/`, and `<list>` is a key of its `lists:` (a class is a dotted key,
#: `honorifics.suffixes`). Copied, not imported, so the checker runs without the engine installed.
INCLUDE_REF = re.compile(r"^(?P<file>[A-Za-z0-9_][A-Za-z0-9_./-]*)@(?P<version>[0-9]+\.[0-9]+\.[0-9]+)"
                         r"#(?P<list>[A-Za-z0-9_][A-Za-z0-9_.-]*)$")
#: Where the compiler's list layer reads included files from (`compile_v63.LIST_ROOT`).
INCLUDE_ROOT = Path(__file__).resolve().parents[2] / "references" / "common"


def resolve_include_ref(raw: str, root: Path = INCLUDE_ROOT) -> tuple[bool, UriProblem | None]:
    """Is `raw` an include-era reference, and does it name a list that exists?

    Returns (False, None) for a string of any other shape, so the caller falls back to the URI grammar above;
    (True, None) when the file exists under `root` and its `lists:` has the named list; (True, problem) otherwise,
    with the same reasons the compiler's list layer refuses for."""
    m = INCLUDE_REF.match(raw) if isinstance(raw, str) else None
    if m is None:
        return False, None
    if any(part in ("", ".", "..") for part in m["file"].split("/")):
        return True, UriProblem(raw, "a file path is relative, with no empty, '.' or '..' segment")
    path = root / f"{m['file']}@{m['version']}.yaml"
    if not path.is_file():
        return True, UriProblem(raw, f"no included file {m['file']}@{m['version']} under {root.name}/")
    import yaml
    lists = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("lists") or {}
    if m["list"] not in lists:
        return True, UriProblem(raw, f"{m['file']}@{m['version']} has no list {m['list']!r}")
    return True, None


def resolve(raw: str, pack_index: PackIndex) -> tuple[list[str] | None, UriProblem | None]:
    """Resolve a linguistic/ URI against a pack index.

    Non-linguistic artifacts return (None, None): well-formed and NOT our
    business — cross-artifact validation is the compiler's, holding the full set.
    """
    uri, problem = parse(raw)
    if problem:
        return None, problem
    assert uri is not None
    if uri.artifact != "linguistic":
        return None, None
    values = pack_index.by_path.get(uri.path)
    if values is not None:
        return values, None
    near = pack_index.by_leaf.get(uri.list_name)
    if near:
        suggestion = ", ".join("linguistic/" + "/".join(p) for p in near)
        return None, UriProblem(
            raw,
            f"no list at {'/'.join(uri.path)} in the pack; the pack has that list "
            f"name at {suggestion} — the address omits the section",
        )
    return None, UriProblem(raw, f"no list at {'/'.join(uri.path)} in the pack")
