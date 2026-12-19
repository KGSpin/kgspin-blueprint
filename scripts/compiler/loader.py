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

import copy
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

KEY_LINE = re.compile(r"^(\s*)((?:<[A-Z_]+>)|[A-Za-z_][\w .\-]*)\s*:\s+(\S.*)$")
BLOCK_STARTERS = ("|", ">", "&", "*", "!")

MAX_REPAIRS = 40

class SafeLoader(yaml.SafeLoader):
    """PyYAML's pure-Python safe loader, the one loader every reader here uses (never libyaml: what parses must not
    depend on how PyYAML was built), refusing two things it would let through, each where it stands, with its line and
    column:

      * a key written twice in one mapping (PyYAML keeps the last and drops the first without a word);
      * a string holding an unpaired surrogate escape (`"\\ud83d"`), which is no character and cannot be written as
        UTF-8."""

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            first: dict = {}
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    continue
                key = self.construct_object(key_node, deep=True)
                try:
                    seen = first.setdefault(key, key_node.start_mark)
                except TypeError:
                    continue  # an unhashable key: the base constructor refuses it with its own message
                if seen is not key_node.start_mark:
                    raise yaml.constructor.ConstructorError(
                        "while constructing a mapping", node.start_mark,
                        f"key {key!r} appears twice in one mapping (first at line {seen.line + 1} col "
                        f"{seen.column + 1}); the second would silently replace the first",
                        key_node.start_mark)
        return super().construct_mapping(node, deep=deep)

    def construct_scalar(self, node):
        value = super().construct_scalar(node)
        if isinstance(value, str) and any("\ud800" <= ch <= "\udfff" for ch in value):
            raise yaml.constructor.ConstructorError(
                None, None, "an unpaired surrogate escape is not a character (a bundle's text is UTF-8)",
                node.start_mark)
        return value


#: Successful parses of this process, keyed by the sha256 of the exact text parsed. The key is the text itself, not
#: a path or a time, so an entry can never be stale: a changed text is a different key.
_PARSED: dict[str, object] = {}


def parse(text: str) -> object:
    """`yaml.load(text, SafeLoader)`: the one parse every reader here uses, done once per distinct text per process.
    The caller gets a deep copy, so what it changes is its own. A text that does not parse is not kept: it raises a
    `yaml.YAMLError` from a fresh parse every time, with that parse's own line, column and message."""
    key = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
    if key not in _PARSED:
        _PARSED[key] = yaml.load(text, Loader=SafeLoader)
    return copy.deepcopy(_PARSED[key])


def read_text(path: str | Path) -> str:
    """A file's text as UTF-8; a file that is not UTF-8 raises `NotUtf8`, a `yaml.YAMLError` naming the line and
    column of the first byte that is not, so every reader refuses it as text that does not parse."""
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        before = raw[:exc.start]
        line = before.count(b"\n")
        column = exc.start - (before.rfind(b"\n") + 1)
        raise NotUtf8(f"line {line + 1} col {column + 1}: byte 0x{raw[exc.start]:02x} is not UTF-8 text") from None


class NotUtf8(yaml.YAMLError):
    """A file that is not UTF-8 text (`read_text`)."""


def describe(exc: yaml.YAMLError, text: str = "") -> str:
    """A parse error as `line L col C: problem`, with the line and column of the parser's own mark; a reader error
    (a character YAML does not allow) carries only an offset, which is turned into the line and column in `text`."""
    if isinstance(exc, NotUtf8):
        return str(exc)
    mark = getattr(exc, "problem_mark", None) or getattr(exc, "context_mark", None)
    problem = getattr(exc, "problem", None) or getattr(exc, "context", None)
    if mark is not None:
        return f"line {mark.line + 1} col {mark.column + 1}: {problem or ' '.join(str(exc).split())}"
    if isinstance(exc, yaml.reader.ReaderError):
        before = text[:exc.position]
        line = before.count("\n")
        column = exc.position - (before.rfind("\n") + 1)
        what = f"character #x{exc.character:04x}" if isinstance(exc.character, int) else f"byte {exc.character!r}"
        return f"line {line + 1} col {column + 1}: {what} is not allowed in YAML ({exc.reason})"
    return " ".join(str(exc).split())


@dataclass
class Repair:
    line: int  # 1-indexed, the key line
    key: str
    original: str  # the scalar as written, joined
    reason: str

    def describe(self) -> str:
        return (
            f"line {self.line}: `{self.key}:` is a plain scalar the parser cannot read as written; "
            f"quoted, the file parses. Repair: quote it — {self.key}: \"{self.original}\""
        )


@dataclass
class LoadResult:
    path: Path
    data: dict | None
    repairs: list[Repair]
    error: str = ""

def load(path: str | Path) -> LoadResult:
    """Parse as-is. No repair, no tolerance — what CI should run."""
    p = Path(path)
    text = ""
    try:
        text = read_text(p)
        return LoadResult(p, parse(text) or {}, [])
    except yaml.YAMLError as exc:
        return LoadResult(p, None, [], describe(exc, text))


def load_repaired(path: str | Path) -> LoadResult:
    """Parse the file as written; when it does not parse, look for quote repairs that make a copy IN MEMORY parse.

    `error` is the parser's own error on the file as written (`describe`: line, column, problem), whenever there is
    one. A repair is reported, and the repaired data returned, only when the repairs together make the whole copy
    parse; a search that does not end in a parse reports no repair (`repairs` empty, `data` None), so a repair printed
    is always one that works. Only a scanner or parser error is searched: a character YAML does not allow, a second
    document or an unpaired surrogate escape is not a quoting defect."""
    p = Path(path)
    raw = ""
    try:
        raw = read_text(p)
        return LoadResult(p, parse(raw) or {}, [])
    except yaml.YAMLError as exc:
        first = exc
    error = describe(first, raw)
    if not isinstance(first, (yaml.scanner.ScannerError, yaml.parser.ParserError)) \
            or getattr(first, "problem_mark", None) is None:
        return LoadResult(p, None, [], error)
    lines = raw.splitlines()
    repairs: list[Repair] = []
    exc = first
    for _ in range(MAX_REPAIRS):
        repaired = _quote_scalar_above(lines, exc.problem_mark.line)
        if repaired is None:
            break
        lines, repair = repaired
        repairs.append(repair)
        try:
            return LoadResult(p, parse("\n".join(lines) + "\n") or {}, repairs, error)
        except yaml.YAMLError as again:
            if not isinstance(again, (yaml.scanner.ScannerError, yaml.parser.ParserError)) \
                    or getattr(again, "problem_mark", None) is None:
                break
            exc = again
    return LoadResult(p, None, [], error)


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
                reason="a plain scalar the parser cannot read as written; quoted, the file parses",
            )
    return None


def _progresses(candidate: list[str], error_line: int) -> bool:
    """Did quoting this candidate clear the error, or push it further down?"""
    try:
        yaml.load("\n".join(candidate) + "\n", Loader=SafeLoader)
        return True
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        return mark is not None and mark.line > error_line



