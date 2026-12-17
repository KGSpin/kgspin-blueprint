"""Does the example match the type the dictionary declares for the field?

The v6.3 completeness bar is primitive-depth + example-per-field. Both halves
are already met (every leaf in every ratified dictionary carries an example).
What nothing checked is whether the two AGREE — a field declared `list of
strings` whose example is a map is a dictionary that teaches the wrong shape,
and the reader who copies the example writes an instance the compiler rejects.

The declared type is prose, deliberately: a data dictionary is read by people.
So this module parses the prose into a checker. Prose it cannot parse is
reported as UNPARSEABLE, never as a pass — an unreadable type declaration is a
finding about the dictionary, not a gap in the gate.

A declared type may be a UNION of two shapes, written with a bare `OR`
separator: `float 0-1 OR map <REL_SOURCE> -> float 0-1` (schema v6.3.9). The
separator is the word and not `|`, because `|` is already how an `enum` lists its
alternatives and one symbol meaning both would make `enum a | b` ambiguous with a
union of two types. A value matching EITHER alternative passes; an alternative
this module cannot parse makes the whole declaration UNPARSEABLE even when the
other one matched, because half an unreadable type declaration is still a finding
about the dictionary.

Three verdicts, kept apart:
    ok         the example matches.
    MISMATCH   the example contradicts the declared type. A gate error.
    DEFERRED   the type points at an authority this gate does not hold (the
               engine capability registry, master data). Checkable at compile,
               where the compiler holds the full set — not here, and not
               silently passed either.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from . import uri as uri_mod

MISMATCH = "MISMATCH"
DEFERRED = "DEFERRED"
UNPARSEABLE = "UNPARSEABLE"


@dataclass
class Verdict:
    status: str  # "ok" | MISMATCH | DEFERRED | UNPARSEABLE
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "ok"


OK = Verdict("ok")

_ENUM = re.compile(r"^enum\s+(?P<values>.+)$", re.I)
_LIST_FROM_ENUM = re.compile(r"^list from enum\s+(?P<values>.+)$", re.I)
_MAP = re.compile(r"^map\b(?P<body>.*)$", re.I)
_FLOAT_RANGE = re.compile(r"^float(?:\s+(?P<lo>[\d.]+)-(?P<hi>[\d.]+))?", re.I)
_INT_MIN = re.compile(r"^integer(?:\s*>=\s*(?P<min>\d+))?", re.I)
_FLOAT_MIN = re.compile(r"^float\s*>=\s*(?P<min>\d+(?:\.\d+)?)", re.I)
_FLOAT_MAX = re.compile(r"^float\s*<=\s*(?P<max>\d+(?:\.\d+)?)", re.I)

# Prose that names a list of opaque names: "list of strings", "list of
# DOMAIN_TYPE keys", "list of pipeline names", "ordered chain of threshold
# names". All of them are list-of-str at the primitive level; what the names
# must REFER to is a cross-artifact question, not a shape question.
_STRING_LIST = re.compile(
    r"^(?:ordered\s+)?(?:list|chain)\s+(?:of|from)\s+.+$", re.I
)
_ENTRY_LIST = re.compile(r"^(?:ordered\s+)?(?:list of step entries|entry list|entries)$", re.I)

# A list of RECORDS: "list of cue records" (schema v6.3.7). Distinct from
# `entry list`, which is the ANCHOR-OBJECT construct — a literal, a list of
# literals or a `{ref: ...}` map, with adornments — and distinct from
# `_STRING_LIST`, which would pass a list of maps only by refusing it. A cue
# record is neither: it is a plain record with declared fields and no refs and no
# adornments, and declaring it as an `entry list` would teach the wrong shape to
# exactly the reader this module exists for.
_RECORD_LIST = re.compile(r"^(?:ordered\s+)?list of (?:[\w-]+\s+)?records$", re.I)

# A list of ONE-KEY RECORDS: "list of {include: <file>@X.Y.Z}" (schema 6.3.47's include grammar). Each entry is a map
# holding exactly the named key, with a non-empty string value.
_KEYED_LIST = re.compile(r"^(?:ordered\s+)?list of \{(?P<key>[A-Za-z_]\w*):\s*[^{}]*\}$", re.I)

_TYPED_LIST = re.compile(
    r"^list of (?P<elem>strings|\{[^}]*\} records)(?P<or_strings> or strings)?"
    r"(?P<layer>, `\{ref\}` and `\{not\}` records)?$", re.I)


def _typed_list(match: re.Match, value: object) -> "Verdict":
    if not isinstance(value, list):
        return Verdict(MISMATCH, f"declared a typed list, example is {_kind(value)}")
    strings = match.group("elem").lower() == "strings"
    layer = bool(match.group("layer"))
    bad = []
    for e in value:
        if layer and isinstance(e, dict) and set(e) == {"ref"}:
            if not isinstance(e["ref"], str) or not e["ref"].strip():
                bad.append("a `{ref}` record whose reference is not a string")
            continue
        if layer and isinstance(e, dict) and set(e) == {"not"}:
            continue
        if strings and not isinstance(e, str):
            bad.append(_kind(e))
        elif not strings and not isinstance(e, dict) and not (match.group("or_strings") and isinstance(e, str)):
            bad.append(_kind(e))
    if bad:
        return Verdict(MISMATCH, f"declared a list of {match.group('elem')}{match.group('or_strings') or ''}"
                       + (" (and `{ref}` / `{not}` records)" if layer else "") + f"; found {', '.join(bad)}")
    return OK


def _map_side(declared: str) -> str:
    """The `map ...` alternative of a type written as an `OR` union (`float <= 1 OR map {value: ...}`), or the whole
    type when it is no union: the alternative the record readers below read."""
    prose = " ".join((declared or "").split())
    alternatives = [a.strip() for a in re.split(r"\s+OR\s+", prose) if a.strip()]
    if len(alternatives) > 1:
        return next((a for a in alternatives if _MAP.match(a)), "")
    return prose


def is_open_map(declared: str) -> bool:
    """Whether a declared `map` type leaves its KEYS to the author.

    The schema writes the two kinds of map differently, and this reads that spelling and nothing else:
    `map <KEY> -> <VALUE>` (for example `map LABEL -> float`) is an OPEN map whose keys the author names, and
    `map <KEY> in key_lists.<list> -> <VALUE>` one whose keys are the members of that schema list (`map_key_list`);
    `map {a?, b?}` is a RECORD whose keys the schema lists. Anything that is not a `map` type is not an open map
    either."""
    match = _MAP.match(_map_side(declared))
    return bool(match) and not match.group("body").lstrip().startswith("{")


def record_keys(declared: str) -> frozenset[str] | None:
    """The keys a `map {a?: T, b: T}` RECORD type lists, or None when the type is not such a record.

    The record's keys are the names before each `:` (a trailing `?` marks an optional key), split at the
    top-level commas of the braces. A record whose list cannot be read as plain names is not claimed."""
    match = _MAP.match(_map_side(declared))
    body = match.group("body").strip() if match else ""
    return _braced_keys(body)


def _top_level_alternatives(text: str) -> list[str]:
    """`text` split at the `|` that stand outside every brace and parenthesis."""
    depth, parts, current = 0, [], ""
    for ch in text:
        if ch in "{(":
            depth += 1
        elif ch in "})":
            depth -= 1
        if ch == "|" and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += ch
    return [p.strip() for p in parts + [current]]


def element_record_keys(declared: str) -> frozenset[str] | None:
    """The keys each record of a `list of {a, b?} records` type lists (the `{ref}` / `{not}` layer clause
    aside), or None when the type is not such a list or its record cannot be read as plain names."""
    typed = _TYPED_LIST.match(" ".join((declared or "").split()))
    if not typed or typed.group("elem").lower() == "strings":
        return None
    return _braced_keys(typed.group("elem"))


def map_value_records(declared: str) -> tuple[frozenset[str], ...] | None:
    """The key sets of the records a `map <KEY> -> <VALUE>` type admits as its value, or None.

    The value side is read as its top-level `|` alternatives; each one that is a `{a?, b}` record lists its keys. A
    mapping value at any of the map's keys must hold the keys of one of them (`record_fit`). None when no
    alternative is a record, or when one cannot be read as plain names."""
    match = _MAP.match(" ".join((declared or "").split()))
    body = match.group("body").strip() if match else ""
    if body.startswith("{") or "->" not in body:
        return None
    records = [_braced_keys(alt) for alt in _top_level_alternatives(body.split("->", 1)[1]) if alt.startswith("{")]
    if not records or any(r is None for r in records):
        return None
    return tuple(records)


def record_fit(records: tuple[frozenset[str], ...], keys: object) -> list[str]:
    """The keys of a mapping that no admitted record takes: empty when the keys fit one record; otherwise the keys
    outside the record that shares the most keys with the mapping (the first listed on a tie)."""
    keys = [str(k) for k in keys]
    if any(set(keys) <= record for record in records):
        return []
    best = max(records, key=lambda record: len(record & set(keys)))
    return [k for k in keys if k not in best]


#: A map whose keys are the members of a list the schema names as data: `map <KEY> in key_lists.<list> -> <VALUE>`.
_KEY_LIST = re.compile(r"^map\s+\S+\s+in\s+key_lists\.(?P<name>[a-z][a-z0-9_]*)\s*->", re.I)


def map_key_list(declared: str) -> str | None:
    """The name of the schema list whose members are the keys of a `map <KEY> in key_lists.<list> -> <VALUE>` type,
    or None when the type names no list (its keys are the author's)."""
    match = _KEY_LIST.match(" ".join((declared or "").split()))
    return match.group("name") if match else None


#: The three structural kinds a value can have. A value of the wrong KIND (a string where the schema declares keys, a
#: list where it declares a word) is a shape mismatch that no later stage can read past: the conformance walk reports
#: it at the first such node and the stages after the walk do not run (`conformance.Conformance.check_instance`).
MAP_KIND, LIST_KIND, SCALAR_KIND, NULL_KIND = "a mapping", "a list", "a single value", "null"

_LIST_PROSE = re.compile(r"^(?:ordered\s+)?(?:list|chain)\b|^(?:entry list|entries)$", re.I)
_TYPE_WORD = re.compile(r"^(?:float|integer|string|boolean|uri)$", re.I)
_SCALAR_PROSE = re.compile(r"^(?:float|integer|string|boolean|uri|enum)\b|^[a-z_][a-z0-9_-]*$", re.I)


def kind_of(value: object) -> str:
    """The structural kind of a parsed YAML value."""
    if isinstance(value, dict):
        return MAP_KIND
    if isinstance(value, list):
        return LIST_KIND
    return NULL_KIND if value is None else SCALAR_KIND


def describe(value: object) -> str:
    """What a value is, for a refusal: its type, and a short form of a single value (`a string 'x'`)."""
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        shown = repr(value)
        return f"{_kind(value)} {shown if len(shown) <= 40 else shown[:37] + '...'}"
    return _kind(value)


def kinds(declared: str) -> frozenset[str] | None:
    """The structural kinds a declared type admits (`MAP_KIND`, `LIST_KIND`, `SCALAR_KIND`, `NULL_KIND`), read from
    the same prose `check` reads: every `OR` alternative and every top-level `|` alternative. None when any
    alternative cannot be read, so an unreadable declaration never refuses anything here."""
    prose = " ".join((declared or "").split())
    if not prose:
        return None
    out: set[str] = set()
    for alternative in re.split(r"\s+OR\s+", prose):
        parts = _top_level_alternatives(alternative.strip())
        if len(parts) == 1 and re.fullmatch(r"[a-z_][a-z0-9_-]*", parts[0]) and not _TYPE_WORD.match(parts[0]):
            return None                                 # one bare word that names no type (`-> value`): unreadable
        for part in parts:
            part = re.sub(r"\s*\(.*\)$", "", part).strip()
            if part.startswith("{") or _MAP.match(part):
                out.add(MAP_KIND)
            elif _LIST_PROSE.match(part):
                out.add(LIST_KIND)
            elif part.lower() == "null":
                out.add(NULL_KIND)
            elif _SCALAR_PROSE.match(part):
                out.add(SCALAR_KIND)
            else:
                return None
    return frozenset(out) or None


@dataclass(frozen=True)
class Record:
    """One record a type lists: `{a: T, b?: T}`. `fields` maps each key to its declared type ("" when the record
    names the key without a type); `required` holds the keys written without `?`."""
    fields: dict
    required: frozenset

    def describe(self) -> str:
        return "{" + ", ".join(k if k in self.required else f"{k}?" for k in self.fields) + "}"


def records(declared: str) -> tuple[Record, ...]:
    """The records a type lists with readable keys: a `map {a?: T, b: T}` record, the records of a `list of {a: T}
    records`, and the record alternatives on the value side of a `map <KEY> -> ...`. Empty when it lists none."""
    prose = _map_side(declared)
    match = _MAP.match(prose)
    texts: list[str] = []
    if match:
        body = match.group("body").strip()
        if body.startswith("{"):
            texts = [body]
        elif "->" in body:
            texts = [alt for alt in _top_level_alternatives(body.split("->", 1)[1]) if alt.startswith("{")]
    else:
        typed = _TYPED_LIST.match(prose)
        if typed and typed.group("elem").startswith("{"):
            texts = [typed.group("elem")]
    return tuple(r for r in (_braced_record(t) for t in texts) if r is not None)


def value_records(declared: str) -> tuple[Record, ...]:
    """The records a VALUE type lists as alternatives (`{value: T, lineage?: T} | float`), as `records` reads those of
    a slot's type."""
    return tuple(r for r in (_braced_record(alt) for alt in _top_level_alternatives(" ".join((declared or "").split()))
                             if alt.startswith("{")) if r is not None)


#: A trailing `(<key>, <key>: any sign)` on a map's value side: the schema's statement that the `>= 0` floors of the
#: value type do not apply at those keys (`seat_choice.weights`: `co_member` may be negative).
_ANY_SIGN = re.compile(r"\((?P<keys>[A-Za-z_][\w, ]*):\s*any sign\)\s*$")


def map_values(declared: str, key: str) -> tuple[list[str], tuple[Record, ...]] | None:
    """The value side of a `map <KEY> -> <VALUE>` type, read for the value at `key`: the declared types of its
    single-value alternatives and its record alternatives. None when the type is not such a map."""
    match = _MAP.match(" ".join((declared or "").split()))
    body = match.group("body").strip() if match else ""
    if body.startswith("{") or "->" not in body:
        return None
    side = body.split("->", 1)[1].strip()
    signs = _ANY_SIGN.search(side)
    if signs:
        side = side[:signs.start()].strip()
        if key in {k.strip() for k in signs.group("keys").split(",")}:
            side = re.sub(r"\s*>=\s*0(?:\.0+)?\b", "", side)
    singles, recs = [], []
    for alt in _top_level_alternatives(side):
        if alt.startswith("{"):
            record = _braced_record(alt)
            if record is not None:
                recs.append(record)
        else:
            singles.append(alt)
    return singles, tuple(recs)


def check_value(declared: str, value: object) -> Verdict:
    """One value against a type written inside a record or on a map's value side: a bare `a | b | c` of words is an
    enum, a `{...}` is a record (`check_record`), anything else is `check`'s."""
    prose = " ".join((declared or "").split())
    prose = re.sub(r"\s*\((?:[^()]*)\)$", "", prose).strip()     # a trailing note: `(1 excluded)`, `(a cell record)`
    if not prose:
        return OK
    if prose.startswith("{"):
        record = _braced_record(prose)
        if record is None:
            return OK
        problems = check_record((record,), value)
        return Verdict(MISMATCH, "; ".join(problems)) if problems else OK
    alternatives = _top_level_alternatives(prose)
    if len(alternatives) > 1 and all(re.fullmatch(r"[a-z_][a-z0-9_-]*", a) for a in alternatives):
        prose = "enum " + prose
    elif len(alternatives) > 1:
        verdicts = [check_value(alternative, value) for alternative in alternatives]
        if any(v.ok for v in verdicts):
            return OK
        return Verdict(MISMATCH, " or ".join(v.detail for v in verdicts if v.detail))
    if prose.lower() == "uri":
        # A URI inside a record is one the engine reads (`{table: <uri>}`), so it is held to the engine's grammar
        # (`uri.engine_problem`), not to the wider one the reference checks use.
        problem = uri_mod.engine_problem(value)
        return OK if problem is None else Verdict(MISMATCH, f"not a URI the engine reads — {problem}")
    verdict = check(prose, value)
    return OK if verdict.status != MISMATCH else Verdict(MISMATCH, verdict.detail.replace("example is", "found"))


def check_record(admitted: tuple[Record, ...], value: object, where: str = "") -> list[str]:
    """What is wrong with `value` as one of the `admitted` records: not a mapping; a key no record takes (that is
    `record_fit`'s and the walk's undeclared-key refusal, so it is not repeated here); a required key missing; a field
    whose value its declared type refuses. Empty when the value is one of the records."""
    if not isinstance(value, dict):
        return [f"{where}must be a record {' or '.join(r.describe() for r in admitted)}; found {describe(value)}"]
    keys = {str(k) for k in value}
    fitting = [r for r in admitted if keys <= set(r.fields)]
    if not fitting:
        return []
    complete = [r for r in fitting if r.required <= keys]
    if not complete:
        best = fitting[0]
        missing = sorted(best.required - keys)
        return [f"{where}must hold {', '.join(f'`{k}`' for k in missing)} (a record "
                f"{' or '.join(r.describe() for r in admitted)}); found the keys {sorted(keys)}"]
    problems: list[str] = []
    for record in complete:
        problems = [f"{where}field `{k}`: {v.detail}" for k, v in
                    ((k, check_value(record.fields[str(k)], cell)) for k, cell in value.items()) if not v.ok]
        if not problems:
            return []
    return problems


def untyped_record_list(declared: str) -> bool:
    """Whether the type is a `list of <name> records` whose fields the prose does not type (`list of model records`):
    the schema's own example record is then the only statement of each field's kind."""
    prose = " ".join((declared or "").split())
    return bool(_RECORD_LIST.match(prose)) and "{" not in prose


def _braced_items(body: str) -> list[str] | None:
    """The top-level comma-separated items of the `{...}` record `body` opens with, or None."""
    if not body.startswith("{"):
        return None
    depth, items, current = 0, [], ""
    for ch in body:
        if ch in "{(":
            depth += 1
            if depth == 1 and ch == "{":
                continue
        elif ch in "})":
            depth -= 1
            if depth == 0:
                items.append(current)
                break
        if depth == 1 and ch == ",":
            items.append(current)
            current = ""
        elif depth >= 1:
            current += ch
    return items


def _braced_record(body: str) -> Record | None:
    items = _braced_items(body)
    if not items:
        return None
    fields: dict[str, str] = {}
    required = set()
    for item in items:
        key, _, declared = item.partition(":")
        key = key.strip()
        optional = key.endswith("?")
        key = key.rstrip("?")
        if not re.fullmatch(r"[A-Za-z_]\w*", key):
            return None
        fields[key] = declared.strip()
        if not optional:
            required.add(key)
    return Record(fields, frozenset(required))


def open_record(declared: str) -> Record | None:
    """The record of a `list of {a, b?, <named keys>?} records` type whose braces also admit a set of keys by a
    placeholder (`<provenance keys>?`, keys the schema lists elsewhere): its plainly named fields, and `required`
    the names written without `?`. Every key the record does not name is one of the placeholder's, optional. None
    when the type has no such placeholder (`records` reads the closed records)."""
    typed = _TYPED_LIST.match(" ".join((declared or "").split()))
    if not typed or not typed.group("elem").startswith("{"):
        return None
    items = _braced_items(typed.group("elem")) or []
    if not any(re.fullmatch(r"<[^>]+>\?", item.split(":", 1)[0].strip()) for item in items):
        return None
    named = [item for item in items if not item.strip().startswith("<")]
    record = _braced_record("{" + ", ".join(named) + "}") if named else None
    return record


def _braced_keys(body: str) -> frozenset[str] | None:
    """The plain key names of the `{a?: T, b}` record `body` opens with, or None."""
    items = _braced_items(body)
    if items is None:
        return None
    keys = [item.split(":", 1)[0].strip().rstrip("?") for item in items]
    if not keys or not all(re.fullmatch(r"[A-Za-z_]\w*", k) for k in keys):
        return None
    return frozenset(keys)


def check(declared: str, value: object) -> Verdict:
    """Check one value against one declared type."""
    prose = " ".join((declared or "").split())
    if not prose:
        return Verdict(UNPARSEABLE, "the field declares no `value:` type at all")

    # --- unions -----------------------------------------------------------
    #
    # BEFORE every other branch, because the alternatives are themselves declared
    # types and the branches below are anchored: `float 0-1 OR map ...` would
    # match `lowered.startswith("float")` and report a perfectly legal map as a
    # mismatch against the first half of its own declaration.
    #
    # `OR` IS A WORD-BOUNDED UPPERCASE TOKEN and every alternative is checked;
    # "for" and "or" in prose do not split. Verified across every ratified v6.3
    # dictionary before the separator was chosen: no `value:` prose contained a
    # bare `OR`.
    alternatives = [a.strip() for a in re.split(r"\s+OR\s+", prose) if a.strip()]
    if len(alternatives) > 1:
        verdicts = [check(alt, value) for alt in alternatives]
        unreadable = [alt for alt, v in zip(alternatives, verdicts)
                      if v.status == UNPARSEABLE]
        if unreadable:
            return Verdict(
                UNPARSEABLE,
                f"the declared type is a union and {len(unreadable)} alternative(s) "
                f"cannot be read as a shape: {unreadable}. A union whose other half "
                f"matched is still a dictionary teaching a shape nobody can check.")
        if any(v.ok for v in verdicts):
            return OK
        deferred = next((v for v in verdicts if v.status == DEFERRED), None)
        if deferred is not None:
            return deferred
        return Verdict(
            MISMATCH,
            f"{_kind(value)} matches none of the {len(alternatives)} declared "
            f"alternatives ({' OR '.join(alternatives)}): "
            + "; ".join(v.detail for v in verdicts))

    lowered = prose.lower()

    if "engine-registry" in lowered or "engine registry" in lowered:
        return Verdict(DEFERRED, "values come from the engine capability registry")
    if "provisional authority" in lowered and "registry" in lowered:
        legal = _enum_values(lowered.split("values:", 1)[1]) if "values:" in lowered else set()
        if legal and isinstance(value, dict):
            bad = [f"{k}={v!r}" for k, v in value.items() if v not in legal]
            if bad:
                return Verdict(
                    MISMATCH, f"{', '.join(bad)} not in enum ({', '.join(sorted(legal))})"
                )
        return Verdict(
            DEFERRED,
            "declared PROVISIONAL until the capability registry lands; the "
            "example matches the provisional enum" if legal else
            "declared PROVISIONAL until the capability registry lands",
        )

    # --- primitives -------------------------------------------------------
    if lowered == "string":
        return _expect(value, str, "string")
    if lowered.startswith("string with"):
        return _expect(value, str, "string")
    if lowered == "boolean":
        return _expect(value, bool, "boolean")
    # `null` as a declared shape exists only to be one side of a union (`null OR
    # enum document_author`, genre schema 2026-09-28): a slot whose DECLARED null is
    # a claim, distinct from the key being absent.
    if lowered == "null":
        return OK if value is None else Verdict(
            MISMATCH, f"declared null, example is {_kind(value)}")
    if lowered.startswith("integer"):
        if isinstance(value, bool) or not isinstance(value, int):
            return Verdict(MISMATCH, f"declared integer, example is {_kind(value)}")
        match = _INT_MIN.match(lowered)
        if match and match.group("min") and value < int(match.group("min")):
            return Verdict(MISMATCH, f"declared >= {match.group('min')}, example is {value}")
        return OK
    if lowered.startswith("float"):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return Verdict(MISMATCH, f"declared float, example is {_kind(value)}")
        ceiling = _FLOAT_MAX.match(lowered)
        if ceiling:
            if not math.isfinite(float(value)) or float(value) > float(ceiling.group("max")):
                return Verdict(MISMATCH, f"declared finite <= {ceiling.group('max')}, example is {value}")
            return OK
        floor = _FLOAT_MIN.match(lowered)
        if floor:
            if not math.isfinite(float(value)) or float(value) < float(floor.group("min")):
                return Verdict(MISMATCH, f"declared finite >= {floor.group('min')}, example is {value}")
            return OK
        match = _FLOAT_RANGE.match(lowered)
        if match and match.group("lo"):
            lo, hi = float(match.group("lo")), float(match.group("hi"))
            if not lo <= float(value) <= hi:
                return Verdict(MISMATCH, f"declared {lo}-{hi}, example is {value}")
        return OK

    # --- uris -------------------------------------------------------------
    if lowered in {"uri", "uri@version"}:
        if not isinstance(value, str):
            return Verdict(MISMATCH, f"declared {lowered}, example is {_kind(value)}")
        parsed, problem = uri_mod.parse(value)
        if problem:
            return Verdict(MISMATCH, f"not a URI under the ref grammar — {problem.reason}")
        if lowered.endswith("@version") and not parsed.version:
            return Verdict(MISMATCH, "declared uri@version, example carries no @version tail")
        return OK

    # --- enums ------------------------------------------------------------
    match = _LIST_FROM_ENUM.match(prose)
    if match:
        legal = _enum_values(match.group("values"))
        if not isinstance(value, list):
            return Verdict(MISMATCH, f"declared a list from an enum, example is {_kind(value)}")
        # A NON-STRING MEMBER IS A MISMATCH, NOT A CRASH: an enum's members are words, and `v not in legal`
        # raises `TypeError: unhashable type` on a list or map member, taking the whole gate down (the
        # map branch below has the same guard; found in review).
        bad = [v for v in value if not isinstance(v, str) or v not in legal]
        return OK if not bad else Verdict(
            MISMATCH, f"{bad} not in enum ({', '.join(sorted(legal))})"
        )
    match = _ENUM.match(prose)
    if match:
        body = match.group("values")
        if "{" in body:
            return Verdict(
                DEFERRED,
                "enum admits a structured alternative; legal shapes are the "
                "registry's to declare",
            )
        if "from-engine-registry" in body or "engine-registry" in lowered:
            return Verdict(DEFERRED, "values come from the engine capability registry")
        legal = _enum_values(body)
        if not isinstance(value, str):
            return Verdict(MISMATCH, f"declared an enum, example is {_kind(value)}")
        return OK if value in legal else Verdict(
            MISMATCH, f"{value!r} not in enum ({', '.join(sorted(legal))})"
        )

    # --- containers -------------------------------------------------------
    if _ENTRY_LIST.match(prose):
        if not isinstance(value, list):
            return Verdict(MISMATCH, f"declared an entry list, example is {_kind(value)}")
        bad = [e for e in value if not isinstance(e, (str, dict))]
        return OK if not bad else Verdict(
            MISMATCH, "an entry is a literal, a list of literals, or a ref map; "
            f"found {', '.join(_kind(b) for b in bad)}"
        )
    typed = _TYPED_LIST.match(prose)
    if typed:
        return _typed_list(typed, value)
    keyed = _KEYED_LIST.match(prose)
    if keyed:
        if not isinstance(value, list):
            return Verdict(MISMATCH, f"declared a list of {{{keyed.group('key')}: ...}} records, example is {_kind(value)}")
        key = keyed.group("key")
        bad = [_kind(e) for e in value
               if not (isinstance(e, dict) and set(e) == {key} and isinstance(e[key], str) and e[key].strip())]
        return OK if not bad else Verdict(
            MISMATCH, f"each entry is {{{key}: <name>}}; found {', '.join(bad)}")
    if _RECORD_LIST.match(prose):
        if not isinstance(value, list):
            return Verdict(MISMATCH, f"declared a list of records, example is {_kind(value)}")
        bad = [e for e in value if not isinstance(e, dict)]
        return OK if not bad else Verdict(
            MISMATCH, "a record is a map of declared fields; found "
            f"{', '.join(_kind(b) for b in bad)}"
        )
    match = _MAP.match(prose)
    if match:
        if not isinstance(value, dict):
            return Verdict(MISMATCH, f"declared a map, example is {_kind(value)}")
        body = match.group("body")
        if "enum" in body.lower():
            legal = _enum_values(body.lower().split("enum", 1)[1])
            # UNHASHABLE VALUES ARE SKIPPED, NOT CRASHED ON. A map whose prose
            # mentions an enum may still have COMPOSITE values — an
            # `evidence_weights` cell is `{value, lineage, normalization?}`, and
            # `v not in legal` raises `TypeError: unhashable type: 'dict'` on one.
            # A validator that raises where it should return a verdict takes the
            # WHOLE gate down and reports nothing about any other field, which is
            # strictly worse than the mismatch it was trying to report. Skipping
            # is right rather than merely safe: this branch checks SCALAR
            # membership in a closed vocabulary, and a composite value is not a
            # member of one — it is a shape this rule has nothing to say about.
            bad = [f"{k}={v!r}" for k, v in value.items()
                   if isinstance(v, (str, int, float, bool, type(None)))
                   and v not in legal]
            if bad:
                return Verdict(
                    MISMATCH, f"{', '.join(bad)} not in enum ({', '.join(sorted(legal))})"
                )
        return OK
    if _STRING_LIST.match(prose):
        if not isinstance(value, list):
            return Verdict(MISMATCH, f"declared a list, example is {_kind(value)}")
        bad = [v for v in value if not isinstance(v, str)]
        return OK if not bad else Verdict(
            MISMATCH, f"declared a list of names, found {', '.join(_kind(b) for b in bad)}"
        )

    # --- delegated --------------------------------------------------------
    if lowered in {"target", "spec"} or lowered.endswith("spec"):
        return Verdict(DEFERRED, "the shape is the engine registry's to declare")
    if "domain_type key" in lowered or lowered.endswith("key"):
        return _expect(value, str, "a key name")

    return Verdict(UNPARSEABLE, f"cannot read the declared type {prose!r} as a shape")


def _expect(value: object, want: type, label: str) -> Verdict:
    if want is str and isinstance(value, str):
        return OK
    if want is bool and isinstance(value, bool):
        return OK
    if isinstance(value, want) and not (want is not bool and isinstance(value, bool)):
        return OK
    return Verdict(MISMATCH, f"declared {label}, example is {_kind(value)}")


def _enum_values(body: str) -> set[str]:
    # "…flags: a | b | c; values: enabled | disabled." — the alternatives that
    # matter are the ones after the LAST `values:` label when there is one.
    if "values:" in body:
        body = body.rsplit("values:", 1)[1]
    body = re.split(r"[.(]", body)[0]
    return {v.strip() for v in body.split("|") if v.strip()}


def _kind(value: object) -> str:
    return {
        str: "a string", bool: "a boolean", int: "an integer", float: "a float",
        list: "a list", dict: "a map", type(None): "null",
    }.get(type(value), type(value).__name__)
