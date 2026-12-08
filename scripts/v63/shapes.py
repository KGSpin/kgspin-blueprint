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
               where the compiler holds the full set (A13) — not here, and not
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

# Prose that names a list of opaque names: "list of strings", "list of
# DOMAIN_TYPE keys", "list of pipeline names", "ordered chain of threshold
# names". All of them are list-of-str at the primitive level; what the names
# must REFER to is a cross-artifact question (A13), not a shape question.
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
    r"^list of (?P<elem>strings|\{[^}]*\} records)(?P<layer>, `\{ref\}` and `\{not\}` records)?$", re.I)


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
        elif not strings and not isinstance(e, dict):
            bad.append(_kind(e))
    if bad:
        return Verdict(MISMATCH, f"declared a list of {match.group('elem')}"
                       + (" (and `{ref}` / `{not}` records)" if layer else "") + f"; found {', '.join(bad)}")
    return OK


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
    # bare `OR` (tests/test_agreement_quorum_v639.py pins that).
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
        return Verdict(DEFERRED, "values come from the engine capability registry (R6)")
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
            "declared PROVISIONAL until the capability registry lands (A5); the "
            "example matches the provisional enum" if legal else
            "declared PROVISIONAL until the capability registry lands (A5)",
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
            return Verdict(MISMATCH, f"not a URI under the A3 grammar — {problem.reason}")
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
        # map branch below has the same guard; found in review, Eng F1).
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
                "registry's to declare (R2/R6)",
            )
        if "from-engine-registry" in body or "engine-registry" in lowered:
            return Verdict(DEFERRED, "values come from the engine capability registry (R6)")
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
        return Verdict(DEFERRED, "the shape is the engine registry's to declare (R1/R5)")
    if "domain_type key" in lowered or lowered.endswith("key"):
        return _expect(value, str, "a key name")

    return Verdict(UNPARSEABLE, f"cannot read the declared type {prose!r} as a shape")


def check_node(node) -> Verdict:
    """Check a dictionary node, distinguishing the structural cases.

    A node may declare a type AND hold children (`flow:` is "ordered list of step
    entries" and holds the entry skeleton). Its example lives in the children, so
    the absence of one at the container is structure, not a gap. A leaf with no
    example IS a gap, and says so.
    """
    if node.issued_only:
        return Verdict("ok", "issued-only: compiler-stamped, no authored example expected")
    if node.example is None:
        if node.children:
            return Verdict("ok", "container: the example lives in the children")
        if not node.value and "registry" in node.description.lower():
            return Verdict(DEFERRED, "shape and values are the capability registry's (R2)")
        return Verdict(MISMATCH, "leaf declares no example (completeness bar: example per field)")
    if not node.value and "registry" in node.description.lower():
        return Verdict(DEFERRED, "shape and values are the capability registry's (R2)")
    return check(node.value, node.example)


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
