"""Genre SECTION CLASSES, SUB-REGIONS and ROUTES (sprint-adr108-phase2-20261102 row A0; PRD-129 structural lane).

    python -m scripts.v63.section_classes GENRE.yaml [...]

The genre declares the FORM of each section (`layout_signals.<SECTION>.section_class`, a closed engine
enum), optionally SUB-REGIONS of a section that take their own class (`layout_signals.<SECTION>.sub_regions`,
CTO ruling CTO-20261103-p2-b1: a section is not always one class), and how the engine reads each form
(`section_classes: {<class>: {route: <engine path>}}`). This module is the ONE reader of all three: the genre
conformance gate (`Conformance._section_classes`, which `run_gates` and `genre_candidate` both run) refuses
through it, so every reader refuses with one text. `classify_lines` is the REFERENCE RESOLUTION core D0
implements (and the sprint's region simulation runs).

THE REFUSALS, each by key:

  genre.section_class.unknown             a `section_class` value, or a `section_classes` key, outside the enum
  genre.section_class.route_unknown       a route outside the closed route enum
  genre.section_class.route_names_flow    a route that names a FLOW (a declared flow file, or one the genre's
                                          own `processed_by` routes to): flows are the domain's
  genre.section_class.undeclared_section  a `section_class` or `sub_regions` on a `layout_signals` entry with no
                                          `shape:`: a class never declares a section
  genre.section_class.route_missing       a non-`prose` class in use (section or sub-region) with no route

  genre.sub_regions.pattern_invalid             a `heading_pattern`, incorporation pattern or `referring_heading`
                                                that does not compile
  genre.sub_regions.label_group_missing         a `heading_pattern` / incorporation pattern without `(?P<label>…)`
  genre.sub_regions.class_unknown               a `class_by_label` value or `default_class` outside the class enum
  genre.sub_regions.default_class_missing       `sub_regions` without `default_class`
  genre.sub_regions.label_not_string            a `class_by_label` key that is not a string (YAML read `4` as int)
  genre.sub_regions.referring_section_undeclared  a `referring_section` the genre does not declare, or one that
                                                declares no `heading_patterns` (it has no region to read)
  genre.sub_regions.referring_section_self      a section that incorporates into itself
  genre.sub_regions.field_unknown               a `sub_regions` / incorporation-record key the schema does not
                                                declare, or a missing `heading_pattern` / `patterns`
  genre.sub_regions.next_line_pattern_invalid   a `next_line_pattern` that is not a regex string that compiles
  genre.sub_regions.next_line_pattern_has_label a `next_line_pattern` that captures `label` (the heading line names
                                                the sub-region; the next line only confirms it)
  genre.sub_regions.pattern_unsafe              any sub_regions pattern with an UNBOUNDED quantifier whose body also
                                                holds an unbounded quantifier (the `(a+)+` / `(.*)*` class of
                                                catastrophic backtracking); a bounded outer quantifier (`{3}`) is legal
  genre.sub_regions.pattern_backreference       any sub_regions pattern with a backreference or a group conditional

INDEX-SCOPED LABEL FORMS (CTO-20261103-p2-b8). `index_heading_pattern` / `index_inline_heading_pattern` are ALTERNATE
label forms accepted ONLY inside an INDEX BLOCK: it opens at a line of the section's region that an
`index_open_patterns` entry matches, and it closes at (1) the end of the section's region, or (2) the first
sub-region opening (any form) whose label, read as a number, is LOWER than the previous opening's in the block:
an index lists its entries in ascending order, so a descent means the list has ended. Outside a block only
`heading_pattern` / `inline_heading_pattern` open sub-regions. Refusals:

  genre.sub_regions.index_open_patterns_invalid  `index_open_patterns` that is not a non-empty list of regex strings
  genre.sub_regions.index_scope_incomplete       an index label form without `index_open_patterns`, or
                                                 `index_open_patterns` with no index label form

REGEX SAFETY (CTO-20261103-p2-b5, VP Eng MAJOR-1). Every sub_regions pattern is checked at LOAD, from its parse tree
and never by running it: the two refusals above. At MATCH time each pattern sees at most MAX_LINE_CHARS characters
of a line. `classify_lines` and `incorporated_labels` refuse (ValueError) a genre whose patterns the gate refuses,
before compiling any of them.

ABSENT = PROSE. A section with no `section_class` is `prose`, `prose` with no `section_classes` entry reads by
`default`, and a section with no `sub_regions` is one region: today's behaviour.

SUB-REGION HEADINGS (CTO-20261103-p2-b2). A line opens a sub-region when `heading_pattern` matches it AND, if
`next_line_pattern` is declared, the next non-empty line matches `next_line_pattern` (a bare label never opens one);
or when `inline_heading_pattern` matches it (the label and its description on one line).

SUB-REGION PRECEDENCE (CTO-20261103-p2-b1): a label a referring section incorporates takes that section's class;
else `class_by_label[label]`; else `default_class`. Text before the first sub-region heading keeps the section's
own class. Incorporation is resolved over the WHOLE document before any line is classed; when two incorporation
records capture one label, the first record in list order wins.

The enums are READ FROM THE GENRE SCHEMA TEXT, never restated here. The module names no section, no label, no
heading: it knows the shape of the declaration only.
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import yaml

REPO = Path(__file__).resolve().parents[2]
DESIGN = REPO / "docs" / "reviews" / "cto-v63-design"
GENRE_SCHEMA = DESIGN / "genre-registry.SCHEMA-v6.3.yaml"
FLOW_DIRS = (DESIGN / "flows", DESIGN / "flows" / "experiments", REPO / "references" / "flows")
FLOW_SUFFIX = ".FLOW-v6.3.yaml"

SLOT = "section_classes"
FIELD = "section_class"
SUB = "sub_regions"
ABSENT_CLASS = "prose"
ABSENT_ROUTE = "default"
SKIP_EVENT = "section_scoping/region_skipped"
LABEL_GROUP = "label"
SUB_FIELDS = ("heading_pattern", "next_line_pattern", "inline_heading_pattern", "class_by_label", "default_class",
              "incorporated_by_reference", "index_open_patterns", "index_heading_pattern",
              "index_inline_heading_pattern")
INDEX_LABEL_FIELDS = ("index_heading_pattern", "index_inline_heading_pattern")
INC_FIELDS = ("referring_section", "referring_heading", "patterns")

UNKNOWN = "genre.section_class.unknown"
ROUTE_UNKNOWN = "genre.section_class.route_unknown"
ROUTE_NAMES_FLOW = "genre.section_class.route_names_flow"
UNDECLARED_SECTION = "genre.section_class.undeclared_section"
ROUTE_MISSING = "genre.section_class.route_missing"
SUB_PATTERN_INVALID = "genre.sub_regions.pattern_invalid"
SUB_LABEL_GROUP_MISSING = "genre.sub_regions.label_group_missing"
SUB_CLASS_UNKNOWN = "genre.sub_regions.class_unknown"
SUB_DEFAULT_MISSING = "genre.sub_regions.default_class_missing"
SUB_LABEL_NOT_STRING = "genre.sub_regions.label_not_string"
SUB_REFERRING_UNDECLARED = "genre.sub_regions.referring_section_undeclared"
SUB_REFERRING_SELF = "genre.sub_regions.referring_section_self"
SUB_FIELD_UNKNOWN = "genre.sub_regions.field_unknown"
SUB_NEXT_LINE_INVALID = "genre.sub_regions.next_line_pattern_invalid"
SUB_NEXT_LINE_HAS_LABEL = "genre.sub_regions.next_line_pattern_has_label"
SUB_PATTERN_UNSAFE = "genre.sub_regions.pattern_unsafe"
SUB_PATTERN_BACKREFERENCE = "genre.sub_regions.pattern_backreference"
SUB_INDEX_OPEN_INVALID = "genre.sub_regions.index_open_patterns_invalid"
SUB_INDEX_SCOPE_INCOMPLETE = "genre.sub_regions.index_scope_incomplete"
#: MATCH-TIME BOUND (Eng MAJOR-1): every `sub_regions` pattern — heading, next-line, inline,
#: incorporation, referring heading — sees at most the first MAX_LINE_CHARS characters of a stripped line. Stated in
#: the genre registry schema (`sub_regions` description) and in CONSUMER-MEMO-A0; core D0 applies the same cap.
MAX_LINE_CHARS = 4096
KEYS = (UNKNOWN, ROUTE_UNKNOWN, ROUTE_NAMES_FLOW, UNDECLARED_SECTION, ROUTE_MISSING,
        SUB_PATTERN_INVALID, SUB_LABEL_GROUP_MISSING, SUB_CLASS_UNKNOWN, SUB_DEFAULT_MISSING,
        SUB_LABEL_NOT_STRING, SUB_REFERRING_UNDECLARED, SUB_REFERRING_SELF, SUB_FIELD_UNKNOWN,
        SUB_NEXT_LINE_INVALID, SUB_NEXT_LINE_HAS_LABEL, SUB_PATTERN_UNSAFE, SUB_PATTERN_BACKREFERENCE,
        SUB_INDEX_OPEN_INVALID, SUB_INDEX_SCOPE_INCOMPLETE)


def _enum(value: str) -> tuple[str, ...]:
    body = str(value).strip()
    if not body.lower().startswith("enum "):
        raise ValueError(f"the genre schema declares {body!r}, not an enum")
    return tuple(v.strip() for v in body[5:].split("|") if v.strip())


@lru_cache(maxsize=4)
def enums(schema_path: str = str(GENRE_SCHEMA)) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """(class enum, route enum), as the genre schema declares them."""
    schema = yaml.safe_load(Path(schema_path).read_text(encoding="utf-8"))
    classes = _enum(schema["layout_signals"]["<SECTION_NAME>"][FIELD]["value"])
    routes = _enum(schema[SLOT]["<SECTION_CLASS>"]["route"]["value"])
    return classes, routes


@lru_cache(maxsize=1)
def declared_flows() -> frozenset[str]:
    """Every flow name a flow file on this line declares (the file stem)."""
    names = set()
    for d in FLOW_DIRS:
        if d.is_dir():
            names.update(p.name[: -len(FLOW_SUFFIX)] for p in d.glob(f"*{FLOW_SUFFIX}"))
    return frozenset(names)


def class_of(spec: object) -> str:
    """The structural class a `layout_signals` entry declares; absent = prose."""
    if isinstance(spec, dict) and spec.get(FIELD) is not None:
        return str(spec[FIELD])
    return ABSENT_CLASS


def route_for_class(document: dict, cls: str) -> str:
    entry = ((document or {}).get(SLOT) or {}).get(cls)
    if isinstance(entry, dict) and entry.get("route") is not None:
        return str(entry["route"])
    return ABSENT_ROUTE


def route_of(document: dict, section: str) -> str:
    """The route a section (its body before any sub-region) is read by; absent = default."""
    spec = ((document or {}).get("layout_signals") or {}).get(section)
    return route_for_class(document, class_of(spec))


# -- the gate ----------------------------------------------------------------------------------------------

def _parse_tree(pattern: str):
    try:
        from re import _parser as sre_parse  # Python 3.11+
    except ImportError:  # pragma: no cover
        import sre_parse  # type: ignore[no-redef]
    return sre_parse.parse(pattern), sre_parse


def unsafe_reason(pattern: str) -> tuple[str, str] | None:
    """(key, reason) when the pattern's PARSE TREE holds a construct this gate refuses; None when it is safe.
    Static: the pattern is parsed, never compiled for matching and never run on text."""
    tree, sp = _parse_tree(pattern)
    c = sp  # opcode names live on the parser module in 3.11+ (re._constants re-exported)
    repeats = {c.MAX_REPEAT, c.MIN_REPEAT} | ({c.POSSESSIVE_REPEAT} if hasattr(c, "POSSESSIVE_REPEAT") else set())
    unbounded = c.MAXREPEAT

    def children(op, av):
        if op in repeats:
            return [av[2]]
        if op == c.SUBPATTERN:
            return [av[-1]]
        if op == c.BRANCH:
            return list(av[1])
        if op in (c.ASSERT, c.ASSERT_NOT):
            return [av[1]]
        if op == c.GROUPREF_EXISTS:
            return [x for x in av[1:] if x is not None]
        if hasattr(c, "ATOMIC_GROUP") and op == c.ATOMIC_GROUP:
            return [av]
        return []

    def has_unbounded(seq) -> bool:
        for op, av in seq:
            if op in repeats and av[1] == unbounded:
                return True
            if any(has_unbounded(s) for s in children(op, av)):
                return True
        return False

    def walk(seq):
        for op, av in seq:
            if op in (c.GROUPREF, c.GROUPREF_EXISTS) or (hasattr(c, "GROUPREF_IGNORE") and op == c.GROUPREF_IGNORE):
                return SUB_PATTERN_BACKREFERENCE, "a backreference or group conditional"
            if op in repeats and av[1] == unbounded and has_unbounded(av[2]):
                return SUB_PATTERN_UNSAFE, ("an unbounded quantifier over a body that holds another unbounded "
                                            "quantifier (catastrophic backtracking)")
            for s in children(op, av):
                found = walk(s)
                if found:
                    return found
        return None

    return walk(tree)


def _compile(pattern: object, where: str, out: list, *, label: bool) -> re.Pattern | None:
    if not isinstance(pattern, str) or not pattern:
        out.append((where, SUB_PATTERN_INVALID, f"{SUB_PATTERN_INVALID}: {pattern!r} is not a regex string"))
        return None
    try:
        unsafe = unsafe_reason(pattern)
    except re.error as exc:
        out.append((where, SUB_PATTERN_INVALID, f"{SUB_PATTERN_INVALID}: {pattern!r} does not compile ({exc})"))
        return None
    if unsafe:
        key, why = unsafe
        out.append((where, key, f"{key}: {pattern!r} holds {why}; refused at load, never run"))
        return None
    try:
        rx = re.compile(pattern)
    except re.error as exc:
        out.append((where, SUB_PATTERN_INVALID, f"{SUB_PATTERN_INVALID}: {pattern!r} does not compile ({exc})"))
        return None
    if label and LABEL_GROUP not in rx.groupindex:
        out.append((where, SUB_LABEL_GROUP_MISSING,
                    f"{SUB_LABEL_GROUP_MISSING}: {pattern!r} has no named group `(?P<{LABEL_GROUP}>…)`; a "
                    "sub-region is named by the label it captures"))
    return rx


def _sub_region_problems(section: str, sub: object, signals: dict, classes: tuple, used: dict,
                         out: list) -> None:
    base = f"layout_signals.{section}.{SUB}"
    if not isinstance(sub, dict):
        out.append((base, SUB_FIELD_UNKNOWN, f"{SUB_FIELD_UNKNOWN}: `{SUB}` is a map, not {type(sub).__name__}"))
        return
    for key in sub:
        if key not in SUB_FIELDS:
            out.append((f"{base}.{key}", SUB_FIELD_UNKNOWN,
                        f"{SUB_FIELD_UNKNOWN}: `{key}` is not a sub_regions field ({', '.join(SUB_FIELDS)})"))
    if "heading_pattern" not in sub:
        out.append((base, SUB_FIELD_UNKNOWN, f"{SUB_FIELD_UNKNOWN}: `{SUB}` declares no `heading_pattern`"))
    else:
        _compile(sub["heading_pattern"], f"{base}.heading_pattern", out, label=True)
    if sub.get("inline_heading_pattern") is not None:
        _compile(sub["inline_heading_pattern"], f"{base}.inline_heading_pattern", out, label=True)
    if sub.get("next_line_pattern") is not None:
        nxt, where = sub["next_line_pattern"], f"{base}.next_line_pattern"
        try:
            unsafe = unsafe_reason(nxt) if isinstance(nxt, str) and nxt else None
            rx = re.compile(nxt) if isinstance(nxt, str) and nxt and not unsafe else None
        except re.error:
            unsafe, rx = None, None
        if unsafe:
            out.append((where, unsafe[0], f"{unsafe[0]}: {nxt!r} holds {unsafe[1]}; refused at load, never run"))
        elif rx is None:
            out.append((where, SUB_NEXT_LINE_INVALID,
                        f"{SUB_NEXT_LINE_INVALID}: {nxt!r} is not a regex string that compiles"))
        elif LABEL_GROUP in rx.groupindex:
            out.append((where, SUB_NEXT_LINE_HAS_LABEL,
                        f"{SUB_NEXT_LINE_HAS_LABEL}: {nxt!r} captures `{LABEL_GROUP}`; the label is the heading "
                        "line's, the next line only confirms it"))
    opens = sub.get("index_open_patterns")
    alts = [f for f in INDEX_LABEL_FIELDS if sub.get(f) is not None]
    if opens is not None:
        if not isinstance(opens, list) or not opens or not all(isinstance(x, str) and x for x in opens):
            out.append((f"{base}.index_open_patterns", SUB_INDEX_OPEN_INVALID,
                        f"{SUB_INDEX_OPEN_INVALID}: `index_open_patterns` is a non-empty list of regex strings"))
        else:
            for j, x in enumerate(opens):
                _compile(x, f"{base}.index_open_patterns[{j}]", out, label=False)
    for f in alts:
        _compile(sub[f], f"{base}.{f}", out, label=True)
    if bool(alts) != (opens is not None):
        out.append((base, SUB_INDEX_SCOPE_INCOMPLETE,
                    f"{SUB_INDEX_SCOPE_INCOMPLETE}: an index label form ({', '.join(INDEX_LABEL_FIELDS)}) and "
                    "`index_open_patterns` are declared together or not at all"))
    if "default_class" not in sub:
        out.append((base, SUB_DEFAULT_MISSING,
                    f"{SUB_DEFAULT_MISSING}: `{SUB}` must declare `default_class` (the class of a label neither "
                    "incorporated nor listed)"))
    elif sub["default_class"] not in classes:
        out.append((f"{base}.default_class", SUB_CLASS_UNKNOWN,
                    f"{SUB_CLASS_UNKNOWN}: {sub['default_class']!r} is not a structural class ({' | '.join(classes)})"))
    else:
        used.setdefault(sub["default_class"], []).append(f"{section}.{SUB}.default_class")
    table = sub.get("class_by_label") or {}
    if not isinstance(table, dict):
        out.append((f"{base}.class_by_label", SUB_FIELD_UNKNOWN,
                    f"{SUB_FIELD_UNKNOWN}: `class_by_label` is a map label -> class"))
        table = {}
    for label, cls in table.items():
        where = f"{base}.class_by_label.{label}"
        if not isinstance(label, str):
            out.append((where, SUB_LABEL_NOT_STRING,
                        f"{SUB_LABEL_NOT_STRING}: label {label!r} is {type(label).__name__}; a captured label is "
                        "text, so quote it"))
        if cls not in classes:
            out.append((where, SUB_CLASS_UNKNOWN,
                        f"{SUB_CLASS_UNKNOWN}: {cls!r} is not a structural class ({' | '.join(classes)})"))
        else:
            used.setdefault(cls, []).append(f"{section}.{SUB}[{label}]")
    records = sub.get("incorporated_by_reference") or []
    if not isinstance(records, list):
        out.append((f"{base}.incorporated_by_reference", SUB_FIELD_UNKNOWN,
                    f"{SUB_FIELD_UNKNOWN}: `incorporated_by_reference` is a list of records"))
        records = []
    for i, rec in enumerate(records):
        where = f"{base}.incorporated_by_reference[{i}]"
        if not isinstance(rec, dict):
            out.append((where, SUB_FIELD_UNKNOWN, f"{SUB_FIELD_UNKNOWN}: a record is a map"))
            continue
        for key in rec:
            if key not in INC_FIELDS:
                out.append((f"{where}.{key}", SUB_FIELD_UNKNOWN,
                            f"{SUB_FIELD_UNKNOWN}: `{key}` is not an incorporation field ({', '.join(INC_FIELDS)})"))
        ref = rec.get("referring_section")
        if ref == section:
            out.append((f"{where}.referring_section", SUB_REFERRING_SELF,
                        f"{SUB_REFERRING_SELF}: `{section}` cannot incorporate into itself"))
        elif not isinstance(ref, str) or ref not in signals or not (signals.get(ref) or {}).get("heading_patterns"):
            out.append((f"{where}.referring_section", SUB_REFERRING_UNDECLARED,
                        f"{SUB_REFERRING_UNDECLARED}: {ref!r} is not a section this genre declares with "
                        "`heading_patterns`, so it has no region to read"))
        if rec.get("referring_heading") is not None:
            _compile(rec["referring_heading"], f"{where}.referring_heading", out, label=False)
        pats = rec.get("patterns")
        if not isinstance(pats, list) or not pats:
            out.append((f"{where}.patterns", SUB_FIELD_UNKNOWN,
                        f"{SUB_FIELD_UNKNOWN}: a record declares a non-empty `patterns` list"))
            continue
        for j, p in enumerate(pats):
            _compile(p, f"{where}.patterns[{j}]", out, label=True)


def problems(document: object, *, schema_path: Path | str = GENRE_SCHEMA) -> list[tuple[str, str, str]]:
    """(where, key, message) for every refusal on one genre document. Empty = clean."""
    if not isinstance(document, dict):
        return []
    classes, routes = enums(str(schema_path))
    flows = declared_flows() | {str(f) for f in (document.get("processed_by") or ()) if f}
    out: list[tuple[str, str, str]] = []
    signals = document.get("layout_signals") or {}
    used: dict[str, list[str]] = {}
    if isinstance(signals, dict):
        for section, spec in signals.items():
            if not isinstance(spec, dict) or (FIELD not in spec and SUB not in spec):
                continue
            if not spec.get("shape"):
                out.append((f"layout_signals.{section}", UNDECLARED_SECTION,
                            f"{UNDECLARED_SECTION}: `{section}` carries a section_class or sub_regions but "
                            "declares no `shape:`; a class is the form of a section the genre declares, it "
                            "never declares one"))
            if FIELD in spec:
                value = spec[FIELD]
                if not isinstance(value, str) or value not in classes:
                    out.append((f"layout_signals.{section}.{FIELD}", UNKNOWN,
                                f"{UNKNOWN}: {value!r} is not a structural class ({' | '.join(classes)}); a new "
                                "class is an engine capability, so it is a ruling, never a genre's string"))
                else:
                    used.setdefault(value, []).append(section)
            if SUB in spec:
                _sub_region_problems(section, spec[SUB], signals, classes, used, out)
    table = document.get(SLOT)
    if table is not None and not isinstance(table, dict):
        out.append((SLOT, UNKNOWN, f"{UNKNOWN}: `{SLOT}` is a map of class -> {{route}}, not "
                                   f"{type(table).__name__}"))
        table = {}
    for cls, entry in (table or {}).items():
        where = f"{SLOT}.{cls}"
        if cls not in classes:
            out.append((where, UNKNOWN,
                        f"{UNKNOWN}: {cls!r} is not a structural class ({' | '.join(classes)})"))
            continue
        route = entry.get("route") if isinstance(entry, dict) else None
        if route in routes:
            continue
        if isinstance(route, str) and route in flows:
            out.append((f"{where}.route", ROUTE_NAMES_FLOW,
                        f"{ROUTE_NAMES_FLOW}: {route!r} is a flow; a route names an engine path "
                        f"({' | '.join(routes)}) and flows stay the domain's"))
        else:
            out.append((f"{where}.route", ROUTE_UNKNOWN,
                        f"{ROUTE_UNKNOWN}: {route!r} is not an engine route ({' | '.join(routes)})"))
    for cls, users in sorted(used.items()):
        if cls != ABSENT_CLASS and cls not in (table or {}):
            out.append((f"{SLOT}.{cls}", ROUTE_MISSING,
                        f"{ROUTE_MISSING}: class {cls!r} (on {', '.join(users)}) has no route in "
                        f"`{SLOT}`; only `{ABSENT_CLASS}` reads by `{ABSENT_ROUTE}` when undeclared"))
    return out


# -- the reference resolution (what core D0 implements; the region simulation runs it) ----------------------

@dataclass(frozen=True)
class Line:
    """One line of the text of record, classed. `label` is the open sub-region's label ('' outside one)."""
    number: int
    chars: int          # len(raw line) + 1 for its newline
    section: str        # '' before the first declared heading
    label: str
    cls: str
    route: str
    heading: bool       # the line matched a section heading pattern
    sub_heading: bool   # the line opened a sub-region


def _strip(raw: str) -> str:
    return raw.lstrip("#").strip()


def _section_patterns(document: dict) -> dict[str, list[re.Pattern]]:
    return {name: [re.compile(p) for p in spec["heading_patterns"]]
            for name, spec in (document.get("layout_signals") or {}).items()
            if isinstance(spec, dict) and spec.get("heading_patterns")}


def _sections(lines: list[str], pats: dict) -> list[tuple[str, bool]]:
    """Per line: (open section, is a heading line) — core section_scoping @ c3e4ddac, transcribed (ADR-013)."""
    open_, out = "", []
    for raw in lines:
        line = _strip(raw)
        hit = next((n for n, ps in pats.items() if any(p.search(line) for p in ps)), "") if line else ""
        if hit:
            open_ = hit
        out.append((open_, bool(hit)))
    return out


_SAFETY_KEYS = (SUB_PATTERN_INVALID, SUB_PATTERN_UNSAFE, SUB_PATTERN_BACKREFERENCE, SUB_NEXT_LINE_INVALID,
                SUB_LABEL_GROUP_MISSING, SUB_NEXT_LINE_HAS_LABEL, SUB_INDEX_OPEN_INVALID, SUB_INDEX_SCOPE_INCOMPLETE)


def require_safe(document: dict) -> None:
    """Refuse (ValueError) a genre whose sub_regions patterns the gate refuses, BEFORE any of them is run."""
    bad = [f"{where}: {message}" for where, key, message in problems(document) if key in _SAFETY_KEYS]
    if bad:
        raise ValueError("the genre's sub_regions patterns are refused at load:\n  " + "\n  ".join(bad))


def _capped(line: str) -> str:
    return line[:MAX_LINE_CHARS]


def incorporated_labels(document: dict, lines: list[str]) -> dict[str, dict[str, tuple[str, str, int, str]]]:
    """section -> {label: (referring section, referring class, line number, matched text)}, first record wins."""
    require_safe(document)
    pats = _section_patterns(document)
    secs = _sections(lines, pats)
    signals = document.get("layout_signals") or {}
    found: dict[str, dict[str, tuple[str, str, int, str]]] = {}
    for section, spec in signals.items():
        sub = (spec or {}).get(SUB) if isinstance(spec, dict) else None
        if not isinstance(sub, dict):
            continue
        labels: dict[str, tuple[str, str, int, str]] = {}
        for rec in sub.get("incorporated_by_reference") or ():
            ref = rec["referring_section"]
            ref_cls = class_of(signals.get(ref))
            narrow = re.compile(rec["referring_heading"]) if rec.get("referring_heading") else None
            rx = [re.compile(p) for p in rec["patterns"]]
            inside = narrow is None
            for n, (raw, (open_, is_head)) in enumerate(zip(lines, secs), 1):
                line = _capped(_strip(raw))
                if narrow is not None and is_head:
                    inside = bool(narrow.search(line))
                if open_ != ref or not inside or not line:
                    continue
                for p in rx:
                    for m in p.finditer(line):
                        labels.setdefault(m.group(LABEL_GROUP), (ref, ref_cls, n, m.group(0)[:80]))
        found[section] = labels
    return found


def classify_lines(document: dict, lines: Iterable[str]) -> list[Line]:
    """Every line of the text of record with its section, sub-region label, class and route."""
    lines = list(lines)
    require_safe(document)
    pats = _section_patterns(document)
    secs = _sections(lines, pats)
    signals = document.get("layout_signals") or {}
    incorporated = incorporated_labels(document, lines)
    subs = {}
    for s, spec in signals.items():
        if isinstance(spec, dict) and isinstance(spec.get(SUB), dict):
            sub = spec[SUB]
            comp = lambda key: re.compile(sub[key]) if sub.get(key) else None  # noqa: E731
            subs[s] = (re.compile(sub["heading_pattern"]), sub, comp("next_line_pattern"),
                       comp("inline_heading_pattern"),
                       [re.compile(x) for x in sub.get("index_open_patterns") or ()],
                       comp("index_heading_pattern"), comp("index_inline_heading_pattern"))
    nxt: list[str] = [""] * len(lines)
    following = ""
    for i in range(len(lines) - 1, -1, -1):
        nxt[i] = following
        if lines[i].strip():
            following = _capped(_strip(lines[i]))
    out: list[Line] = []
    label, label_section = "", ""
    in_index, last = False, -1   # the INDEX BLOCK and its last opened label
    for n, (raw, (section, is_head)) in enumerate(zip(lines, secs), 1):
        line = _strip(raw)
        if section != label_section:
            in_index, last = False, -1
        if is_head or section != label_section:
            label, label_section = "", section
        opened = False
        if section in subs and line:
            heading, _sub, confirm, inline, opens, alt_heading, alt_inline = subs[section]
            capped = _capped(line)
            if opens and any(o.search(capped) for o in opens):
                in_index, last = True, -1
            elif is_head:
                in_index = False
        if section in subs and line and not is_head:
            capped = _capped(line)

            def confirmed(rx):
                found = rx.search(capped) if rx is not None else None
                if found and rx in (heading, alt_heading) and confirm is not None and not confirm.search(nxt[n - 1]):
                    return None
                return found

            m = confirmed(heading) or confirmed(inline)
            if m is not None:
                if in_index and int(m.group(LABEL_GROUP)) < last:
                    in_index = False                     # the ascending list has ended
                elif in_index:
                    last = int(m.group(LABEL_GROUP))
            elif in_index:
                m = confirmed(alt_heading) or confirmed(alt_inline)
                if m is not None:
                    if int(m.group(LABEL_GROUP)) < last:
                        in_index, m = False, None        # an alternate form below the sequence is not a row
                    else:
                        last = int(m.group(LABEL_GROUP))
            if m:
                label, opened = m.group(LABEL_GROUP), True
        if label:
            sub = subs[section][1]
            inc = incorporated.get(section, {}).get(label)
            cls = inc[1] if inc else (sub.get("class_by_label") or {}).get(label, sub["default_class"])
        else:
            cls = class_of(signals.get(section)) if section else ABSENT_CLASS
        out.append(Line(n, len(raw) + 1, section, label, cls, route_for_class(document, cls), is_head, opened))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("genres", nargs="+", type=Path)
    args = ap.parse_args(argv)
    bad = 0
    for path in args.genres:
        found = problems(yaml.safe_load(path.read_text(encoding="utf-8")))
        bad += len(found)
        print(f"{path}: {len(found)} problems")
        for where, key, message in found:
            print(f"  {key}  {where}  {message}")
    return 1 if bad else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
