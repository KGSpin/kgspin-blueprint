"""Check one master-SOURCES declaration (`references/masterdata/<domain>/rules/sources-v<n>.yaml`).

    python3 -m scripts.masterdata.sources_check <sources yaml>

FLEET-ADR-108 section 2; CTO R52, R58, R62, R75, R81. Read-only. The contract
(`references/contracts/masterdata-sources.schema.json`) checks each field's shape; this module checks
what a schema cannot: that the parts of the declaration name each other.

REFUSED, each with its structured key:

  masterdata.sources.schema                         the file does not validate against the contract
  masterdata.sources.domain                         `domain` is not the directory the file lives in, or a
                                                    set name's domain segment is not `domain`
  masterdata.sources.undeclared_or_refused_program  a set fed by, a precedence order naming, or a
                                                    merge/filter rule naming a program the file does not
                                                    declare; a program whose name is refused (R50, R63);
                                                    a program feeding a set the file does not declare
  masterdata.sources.seat_type                      a set declared twice, or a set (and its seat type) no
                                                    declared program feeds
  masterdata.sources.surface                        (format 2, CTO R85) a precedence surface not named by alias
                                                    kind: anything but `alias:<kind>` / `first:<s>|<s>...` over
                                                    a kind the file declares in `alias_kinds` — a RAW-ROW name
                                                    (`name`, `aliases`, `brand`) is instance shape, not generic
  masterdata.sources.match_key                      a precedence `key` naming no declared match key; a step
                                                    outside the generic step vocabulary; a content-bearing
                                                    step with empty content; a token list named but not
                                                    declared; a token list whose sha256 is not its tokens'

DOMAIN-GENERIC (R57): no domain, program or seat type is named here. The step vocabulary is mechanism
(what a step DOES); every token list and pattern a step applies is content, and lives in the declaration.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from . import _common

SCHEMA = "masterdata.sources.schema"
DOMAIN = "masterdata.sources.domain"
PROGRAM = "masterdata.sources.undeclared_or_refused_program"
SEAT = "masterdata.sources.seat_type"
MATCH_KEY = "masterdata.sources.match_key"
SURFACE = "masterdata.sources.surface"
FORMAT_2 = "kgspin.blueprint.masterdata-sources/2"

REFUSED_PROGRAM_NAMES = ("census",)

STEPS: dict[str, dict] = {
    "strip_whitespace": {},
    "collapse_whitespace": {},
    "lowercase": {},
    "strip_registry_marker": {"all_of": ("pattern", "strip_when_any")},
    "replace": {"all_of": ("pairs",)},
    "join_intra_token_punctuation": {"all_of": ("pattern",)},
    "strip_punctuation": {"all_of": ("keep",)},
    "drop_leading_tokens": {"any_of": ("tokens", "token_list")},
    "drop_trailing_tokens": {"any_of": ("tokens", "token_list")},
    "empty_is_none": {},
}


def _empty(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


def _token_list_names(step: dict) -> list[str]:
    names = []
    if step.get("token_list"):
        names.append(str(step["token_list"]))
    for cond in step.get("strip_when_any") or ():
        if isinstance(cond, dict) and "head_last_token_in" in cond:
            names.append(str(cond["head_last_token_in"]))
    return names


def _match_key_problems(key: dict) -> list[str]:
    out: list[str] = []
    kid = key.get("id")
    lists = key.get("token_lists") or {}
    for name, body in lists.items():
        tokens = (body or {}).get("tokens") or []
        if _common.sha256_tokens(tokens) != (body or {}).get("sha256"):
            out.append(f"{MATCH_KEY} match_keys.{kid}.token_lists.{name}: sha256 {body.get('sha256')} is not "
                       f"the digest of its {len(tokens)} tokens ({_common.sha256_tokens(tokens)})")
    for field in ("input", "tokenize_after"):
        if key.get(field) and key[field] not in STEPS:
            out.append(f"{MATCH_KEY} match_keys.{kid}.{field} names {key[field]!r}, outside the generic step "
                       f"vocabulary {sorted(STEPS)}")
    for i, step in enumerate(key.get("steps") or ()):
        name = step.get("step")
        where = f"match_keys.{kid}.steps[{i}] ({name})"
        if name not in STEPS:
            out.append(f"{MATCH_KEY} {where}: {name!r} is outside the generic step vocabulary {sorted(STEPS)}")
            continue
        need = STEPS[name]
        for field in need.get("all_of", ()):
            if _empty(step.get(field)):
                out.append(f"{MATCH_KEY} {where}: content-bearing step with empty `{field}`")
        if need.get("any_of") and all(_empty(step.get(f)) for f in need["any_of"]):
            out.append(f"{MATCH_KEY} {where}: content-bearing step with none of {list(need['any_of'])}")
        if name in ("strip_registry_marker", "join_intra_token_punctuation") and step.get("pattern"):
            try:
                re.compile(step["pattern"])
            except re.error as exc:
                out.append(f"{MATCH_KEY} {where}: pattern does not compile ({exc})")
        for ref in _token_list_names(step):
            if ref not in lists:
                out.append(f"{MATCH_KEY} {where}: token list {ref!r} is not declared in token_lists")
    if key.get("tokenize_after") and key["tokenize_after"] not in [s.get("step") for s in key.get("steps") or ()]:
        out.append(f"{MATCH_KEY} match_keys.{kid}.tokenize_after names {key['tokenize_after']!r}, which is not a "
                   "step of the chain")
    return out


def _surface_problems(surface: object, kinds: set[str], where: str) -> list[str]:
    """Format 2 (R85): `alias:<kind>` for a declared kind, or `first:<a>|<b>...` over such surfaces."""
    text = str(surface)
    parts = text[len("first:"):].split("|") if text.startswith("first:") else [text]
    if text.startswith("first:") and len(parts) < 2:
        return [f"{SURFACE} {where}: {text!r} names one surface; `first:` chooses among two or more"]
    out = []
    for part in parts:
        kind = part[len("alias:"):] if part.startswith("alias:") else None
        if kind is None:
            out.append(f"{SURFACE} {where}: {part!r} is not named by alias kind; a surface is `alias:<kind>` or "
                       f"`first:<surface>|<surface>` over the declared kinds {sorted(kinds)} (CTO R85: a raw-row "
                       "name is instance shape)")
        elif kind not in kinds:
            out.append(f"{SURFACE} {where}: alias kind {kind!r} is not declared in alias_kinds {sorted(kinds)}")
    return out


def problems(doc: dict, *, domain_dir: str | None = None) -> list[str]:
    """Everything refused in one declaration. `domain_dir` is the directory name the file lives in."""
    out = _common.schema_problems(doc, "sources", "sources", SCHEMA)
    if out or not isinstance(doc, dict):
        return out
    domain = doc["domain"]
    if domain_dir is not None and domain_dir != domain:
        out.append(f"{DOMAIN} domain {domain!r} is declared in the directory of domain {domain_dir!r}")
    sets = {s["name"]: s for s in doc["sets"]}
    for name in sets:
        if name.split("/")[1] != domain:
            out.append(f"{DOMAIN} set {name!r} is not a set of domain {domain!r} (master/{domain}/<set>)")
    if len(sets) != len(doc["sets"]):
        out.append(f"{SEAT} a set is declared twice")
    programs = {p["name"]: p for p in doc["programs"]}
    if len(programs) != len(doc["programs"]):
        out.append(f"{PROGRAM} a program is declared twice")
    for name, prog in programs.items():
        if any(r in name for r in REFUSED_PROGRAM_NAMES):
            out.append(f"{PROGRAM} program {name!r} is a refused master source name {list(REFUSED_PROGRAM_NAMES)} "
                       "(CTO R50, R63: extracted relation rows are never masters)")
        if prog["set"] not in sets:
            out.append(f"{PROGRAM} program {name!r} feeds set {prog['set']!r}, which is not declared")
    fed = {p["set"] for p in doc["programs"]}
    for name in sets:
        if name not in fed:
            out.append(f"{SEAT} set {name!r} (seat type {sets[name]['seat_type']}) is fed by no declared program")
    keys = {k["id"]: k for k in doc["match_keys"]}
    for key in doc["match_keys"]:
        out.extend(_match_key_problems(key))
    for i, rule in enumerate(doc.get("precedence") or ()):
        where = f"precedence[{i}] ({rule['set']})"
        if rule["set"] not in sets:
            out.append(f"{PROGRAM} {where}: set is not declared")
        for prog in rule["order"]:
            if prog not in programs or any(r in prog for r in REFUSED_PROGRAM_NAMES):
                out.append(f"{PROGRAM} {where}: order names {prog!r}, not a declared program")
            elif programs[prog]["set"] != rule["set"]:
                out.append(f"{PROGRAM} {where}: order names {prog!r}, which feeds {programs[prog]['set']!r}")
        if rule["key"] not in keys:
            out.append(f"{MATCH_KEY} {where}: key {rule['key']!r} names no declared match key {sorted(keys)}")
        if doc["schema"] == FORMAT_2:
            kinds = {k["kind"] for k in doc["alias_kinds"]}
            for side in ("winner_surfaces", "loser_surfaces"):
                for surface in rule[side]:
                    out.extend(_surface_problems(surface, kinds, f"{where}.{side}"))
    for section in ("merge", "filters"):
        for i, rule in enumerate(doc.get(section) or ()):
            if rule["program"] not in programs:
                out.append(f"{PROGRAM} {section}[{i}]: names {rule['program']!r}, not a declared program")
    return out


def summary(doc: dict) -> str:
    """One line naming what the declaration declares (the AC5 line)."""
    progs = ", ".join(sorted(p["name"] for p in doc["programs"]))
    sets = ", ".join(sorted(s["name"] for s in doc["sets"]))
    keys = {k["id"]: k for k in doc["match_keys"]}
    parts = []
    for rule in doc.get("precedence") or ():
        key = keys[rule["key"]]
        lists = "; ".join(f"{n} tokens sha {b['sha256'][:8]} = {b.get('cite', '?')}"
                          for n, b in sorted((key.get("token_lists") or {}).items()))
        parts.append(f"precedence {'>'.join(rule['order'])} on match_key {rule['key']} "
                     f"({len(key['steps'])} steps; {lists})")
    return (f"sources: {len(doc['programs'])} programs ({progs}), {len(doc['sets'])} sets ({sets}), "
            + ", ".join(parts or ["no precedence"]))


def check_file(path: Path | str) -> tuple[list[str], dict | None]:
    path = Path(path)
    doc = _common.load(path)
    domain_dir = path.parent.parent.name if path.parent.name == "rules" else None
    return problems(doc, domain_dir=domain_dir), doc


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    found, doc = check_file(argv[0])
    if found:
        for line in found:
            print(line)
        print(f"sources: {len(found)} problem(s)")
        return 1
    print(summary(doc) + ": OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
