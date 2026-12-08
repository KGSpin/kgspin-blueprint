"""Check a domain's master-binding service declaration: `<domain dir>/binding-service.json`.

    python3 -m scripts.masterdata.binding_service <domain dir>       every problem, then a summary line

The declaration (contract: references/contracts/masterdata-binding-service.schema.json) is the DATA the binding
service binds under: coverage per entity type, the key-shape table, the name-alias guards and the suffix policy.
It was migrated verbatim from the demo-app sibling (CTO-20261103-p2-c21: domain content lives in blueprint). The
rules below are the refusals the demo's loader (`masterdata/coverage.py` `load_coverage`, `binding_service.py`
`_load_policy`) applies, so a declaration this checker passes is one that loader accepts, plus two cross-checks
on the suffix policy the policy file itself declares.

REFUSED, each with its own key:

  masterdata.binding.schema        the file does not validate against the contract
  masterdata.binding.domain        `domain` is not the directory it sits in
  masterdata.binding.authority     a type names one authority twice
  masterdata.binding.condition     a duplicate condition id within a type; a condition id equal to
                                   `uncovered_condition` (reserved for uncovered types); a trailing_token or
                                   token_route with no tokens; a token_route with no to_authorities; a
                                   hierarchy_child_seat naming a predicate `hierarchy` does not declare
  masterdata.binding.hierarchy     a predicate declared twice in `hierarchy`
  masterdata.binding.key_shape     a structured field maps to an identity kind `identity_kinds` does not declare
  masterdata.binding.suffix_tiers  a token in both `safe` and `ambiguous`; or a `safe` token that a trailing_token
                                   out-of-coverage condition lists (a form the coverage refuses to bind must
                                   never be peeled by the normalizer: the policy file's "variant (b)")

DOMAIN-GENERIC (CTO R57): no domain, authority, token or type of record is named here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import _common

FILE = "binding-service.json"


def problems(domain_dir: Path | str, root: Path | str | None = None) -> list[str]:
    domain_dir = Path(domain_dir)
    path = domain_dir / FILE
    if not path.is_file():
        return []
    where = _common.rel(path, Path(root)) if root is not None else str(path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [f"masterdata.binding.schema {where}: not JSON ({exc})"]
    out = _common.schema_problems(doc, "binding_service", where, "masterdata.binding.schema")
    if not isinstance(doc, dict):
        return out
    if doc.get("domain") != domain_dir.name:
        out.append(f"masterdata.binding.domain {where}: declares domain {doc.get('domain')!r} in the directory of "
                   f"{domain_dir.name!r}")
    hierarchy: dict[str, str] = {}
    for h in doc.get("hierarchy") or ():
        pred = (h or {}).get("predicate") if isinstance(h, dict) else None
        if pred in hierarchy:
            out.append(f"masterdata.binding.hierarchy {where}: predicate {pred!r} declared twice")
        if isinstance(pred, str):
            hierarchy[pred] = (h or {}).get("parent_seat")
    uncovered = doc.get("uncovered_condition")
    trailing_tokens: set[str] = set()
    for tname, t in (doc.get("types") or {}).items():
        if not isinstance(t, dict):
            continue
        at = f"{where} types/{tname}"
        auths = [a for a in t.get("authorities") or () if isinstance(a, str)]
        if len(set(auths)) != len(auths):
            out.append(f"masterdata.binding.authority {at}: an authority is named twice ({auths})")
        ids: list[str] = []
        for c in t.get("out_of_coverage") or ():
            if not isinstance(c, dict):
                continue
            cid, kind = c.get("id"), c.get("kind")
            ids.append(cid)
            if cid == uncovered:
                out.append(f"masterdata.binding.condition {at}/{cid}: {cid!r} is reserved for uncovered types "
                           "(uncovered_condition)")
            if kind in ("trailing_token", "token_route") and not c.get("tokens"):
                out.append(f"masterdata.binding.condition {at}/{cid}: a {kind} needs a non-empty token set")
            if kind == "token_route" and not c.get("to_authorities"):
                out.append(f"masterdata.binding.condition {at}/{cid}: a token_route names to_authorities")
            for p in c.get("predicates") or ():
                if p not in hierarchy:
                    out.append(f"masterdata.binding.condition {at}/{cid}: predicate {p!r} is not a declared "
                               "hierarchy predicate")
            if kind == "trailing_token":
                trailing_tokens |= {str(x).casefold() for x in c.get("tokens") or ()}
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            out.append(f"masterdata.binding.condition {at}: duplicate condition id(s) {dup}")
    ks = doc.get("key_shapes") if isinstance(doc.get("key_shapes"), dict) else {}
    kinds = ks.get("identity_kinds") if isinstance(ks.get("identity_kinds"), dict) else {}
    for field, kind in (ks.get("structured_fields") or {}).items():
        if kind not in kinds:
            out.append(f"masterdata.binding.key_shape {where}: structured field {field!r} maps to identity kind "
                       f"{kind!r}, which identity_kinds does not declare")
    tiers = doc.get("suffix_tiers") if isinstance(doc.get("suffix_tiers"), dict) else {}
    safe = {str(x).casefold() for x in tiers.get("safe") or ()}
    ambiguous = {str(x).casefold() for x in tiers.get("ambiguous") or ()}
    if safe & ambiguous:
        out.append(f"masterdata.binding.suffix_tiers {where}: token(s) in both safe and ambiguous: "
                   f"{sorted(safe & ambiguous)}")
    if safe & trailing_tokens:
        out.append(f"masterdata.binding.suffix_tiers {where}: safe-tier token(s) {sorted(safe & trailing_tokens)} "
                   "are forms a trailing_token condition keeps out of coverage; the normalizer would peel what "
                   "coverage refuses to bind")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    found = problems(Path(argv[0]))
    for line in found:
        print(line)
    print(f"binding_service: {Path(argv[0]).name}, {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
