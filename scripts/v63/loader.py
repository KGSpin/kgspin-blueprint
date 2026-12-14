"""Load a v6.3 dictionary, and say exactly why when it will not load.

WHY THIS EXISTS. Three of the four ratified v6.3 dictionaries do not parse as
YAML (2026-08-29 gate run). One defect class, three sites: a data dictionary
states a field's TYPE in prose, and the prose contains YAML-significant
punctuation — `value: enum wired | {excluded: reason}` — unquoted. The scanner
reads the brace as a flow mapping and stops.

Nothing downstream of a dictionary can run until it loads, which makes "the
dictionary loads" the cheapest gate in the set and the one nobody was running.

This module does two things and keeps them separate:

  load()          — parse, or return a precise finding (file, line, the offending
                    scalar, and the exact repair). This is what the gate reports.
  load_repaired() — parse a locally quote-repaired COPY IN MEMORY so the other
                    gates can still say something useful about a file that does
                    not load. Every repair is returned as a finding. The file on
                    disk is never written; the repair is not a fix, it is a way of
                    seeing past the defect to the ones behind it.

Repairing in memory rather than on disk is deliberate: schema files are a separate
step's, and a gate that silently normalised its own input would be reporting on a
file that does not exist.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

KEY_LINE = re.compile(r"^(\s*)((?:<[A-Z_]+>)|[A-Za-z_][\w .\-]*)\s*:\s+(\S.*)$")
BLOCK_STARTERS = ("|", ">", "&", "*", "!")

MAX_REPAIRS = 40


@dataclass
class Repair:
    line: int  # 1-indexed, the key line
    key: str
    original: str  # the scalar as written, joined
    reason: str

    def describe(self) -> str:
        return (
            f"line {self.line}: `{self.key}:` is a plain scalar containing "
            f"YAML-significant punctuation, so the file does not parse. "
            f"Repair: quote it — {self.key}: \"{self.original}\""
        )


@dataclass
class LoadResult:
    path: Path
    data: dict | None
    repairs: list[Repair]
    error: str = ""

    @property
    def parsed_clean(self) -> bool:
        return self.data is not None and not self.repairs and not self.error


def load(path: str | Path) -> LoadResult:
    """Parse as-is. No repair, no tolerance — what CI should run."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    try:
        return LoadResult(p, yaml.safe_load(text) or {}, [])
    except yaml.YAMLError as exc:
        return LoadResult(p, None, [], _describe(exc))


def load_repaired(path: str | Path) -> LoadResult:
    """Parse a quote-repaired copy in memory; report every repair as a finding."""
    p = Path(path)
    lines = p.read_text(encoding="utf-8").splitlines()
    repairs: list[Repair] = []

    for _ in range(MAX_REPAIRS):
        try:
            data = yaml.safe_load("\n".join(lines) + "\n") or {}
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            if mark is None:
                return LoadResult(p, None, repairs, _describe(exc))
            repaired = _quote_scalar_above(lines, mark.line)
            if repaired is None:
                return LoadResult(p, None, repairs, _describe(exc))
            lines, repair = repaired
            repairs.append(repair)
            continue
        return LoadResult(p, data, repairs)

    return LoadResult(p, None, repairs, f"still unparseable after {MAX_REPAIRS} repairs")


def _quote_scalar_above(lines: list[str], error_line: int) -> tuple[list[str], Repair] | None:
    """Find the plain scalar containing `error_line` and rewrite it quoted.

    Candidate key lines are tried nearest-first and VERIFIED: a candidate is
    accepted only if quoting it moves the parse error later in the file (or
    clears it). Without that check the scan mistakes a continuation line for a
    key whenever the prose itself reads like one — "...domains reference in
    their sections: toggles" looks exactly like a mapping, which is why the file
    does not parse in the first place.
    """
    for i in range(min(error_line, len(lines) - 1), -1, -1):
        match = KEY_LINE.match(lines[i])
        if not match:
            continue
        indent, key, first = match.groups()
        if first[0] in BLOCK_STARTERS or first.startswith("#") or first.startswith(("'", '"')):
            continue

        parts = [first.rstrip()]
        end = i + 1
        while end < len(lines):
            line = lines[end]
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                break
            if len(line) - len(line.lstrip()) <= len(indent):
                break
            parts.append(stripped)
            end += 1

        joined = " ".join(parts)
        escaped = joined.replace("\\", "\\\\").replace('"', '\\"')
        candidate = lines[:i] + [f'{indent}{key}: "{escaped}"'] + lines[end:]
        if _progresses(candidate, error_line):
            return candidate, Repair(
                line=i + 1,
                key=key,
                original=joined,
                reason="plain scalar contains YAML-significant punctuation (flow brace or `: `)",
            )
    return None


def _progresses(candidate: list[str], error_line: int) -> bool:
    """Did quoting this candidate clear the error, or push it further down?"""
    try:
        yaml.safe_load("\n".join(candidate) + "\n")
        return True
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return mark is not None and mark.line > error_line


def _describe(exc: yaml.YAMLError) -> str:
    mark = getattr(exc, "problem_mark", None)
    problem = getattr(exc, "problem", str(exc))
    if mark is None:
        return str(exc)
    return f"line {mark.line + 1} col {mark.column + 1}: {problem}"
