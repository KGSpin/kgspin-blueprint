"""Schema v6.3.24's two compound-mention slots — the refusals both gates share.

sprint-surface-policy-20261003 (CTO plan, EXECUTE; CEO 2026-10-03, rulings A, A2, B, C).

  ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.surface_policy   maker_retaining | core | whole
  compound_formation   {predicate, from: lead, to: remainder, enabled}

ONE READER FOR BOTH GATES, in the form `later_slots` and `roles.unresolved_predicates` set:
`Conformance` (validate) and `compile_v63` (compile) ask this module, so an author is told one
thing wherever they ask. The VALUE SHAPES (the closed `surface_policy` enum, `from`/`to`/`enabled`)
are the dictionary's `value:` lines read through `shapes.check` — the same text the validator's
walk reports — so no vocabulary is restated here. What a shape cannot express is the
DOCUMENT-LEVEL half, and it is the half this module exists for:

  * `compound_formation.predicate` must name a relationship THIS instance declares — a formation
    pointing at nothing forms nothing, and reads exactly like one that works; and the ruling is
    that the switch never ADDS a predicate (predicates come from bootstrap only);
  * `compound_formation.enabled: true` must name a predicate.

Below 6.3.24 neither slot exists: `later_slots` refuses them by name, so nothing runs here.
"""

from __future__ import annotations

from pathlib import Path

from . import dictionary, shapes

SLOT = "surface_policy"
FORMATION_SLOT = "compound_formation"
V6324 = (6, 3, 24)

PREDICATE_UNDECLARED = "validator.compound_formation.predicate.undeclared"
ENABLED_WITHOUT_PREDICATE = "validator.compound_formation.enabled.no_predicate"

ARCHIVE_DIR = Path(__file__).resolve().parents[2] / "references" / "schemas"


def _version(doc: dict) -> tuple[int, ...]:
    raw = str(((doc or {}).get("identity") or {}).get("bundle_schema_version") or "")
    parts = raw.strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else ()


def policy_sites(doc: dict) -> list[tuple[str, object]]:
    """`(dotted path, value)` for every `surface_policy` an instance declares, in document order."""
    out: list[tuple[str, object]] = []
    for parent, block in ((doc or {}).get("ontology") or {}).items():
        if not isinstance(block, dict):
            continue
        for name, spec in block.items():
            if isinstance(spec, dict) and SLOT in spec:
                out.append((f"ontology.{parent}.{name}.{SLOT}", spec[SLOT]))
    return out


def formation_problems(doc: dict) -> list[str]:
    """The document-level refusals of `compound_formation` (what no `value:` shape can say)."""
    block = (doc or {}).get(FORMATION_SLOT)
    if FORMATION_SLOT not in (doc or {}):
        return []
    if not isinstance(block, dict):
        return [f"{FORMATION_SLOT} is {type(block).__name__}; the schema declares a map "
                "{predicate, from, to, enabled}"]
    declared = sorted((doc.get("relationships") or {}) or {})
    out: list[str] = []
    predicate = block.get("predicate")
    if predicate is not None and predicate not in declared:
        out.append(
            f"{PREDICATE_UNDECLARED} {FORMATION_SLOT}.predicate names {predicate!r}, which this "
            f"instance does not declare as a relationship ({', '.join(declared) or 'it declares none'}); "
            "a compound formation forms an EXISTING predicate and never adds one")
    if block.get("enabled") is True and predicate is None:
        out.append(
            f"{ENABLED_WITHOUT_PREDICATE} {FORMATION_SLOT}.enabled is true and names no predicate; "
            "a formation switched on must say which existing predicate it forms")
    return out


def _dictionary_for(doc: dict, archive_dir: Path) -> dictionary.Node | None:
    version = ".".join(str(p) for p in _version(doc))
    path = Path(archive_dir) / f"v{version}.yaml"
    return dictionary.load(path) if path.is_file() else None


def shape_problems(doc: dict, root: dictionary.Node) -> list[str]:
    """Every declared value of either slot against the dictionary's `value:` line (compile side;
    the validator's walk reports the same `shapes` text on its own)."""
    out: list[str] = []
    ontology = root.children.get("ontology")
    spacy = ontology.wildcard_child() if ontology is not None else None
    domain = spacy.wildcard_child() if spacy is not None else None
    slot = domain.children.get(SLOT) if domain is not None else None
    if slot is not None and slot.value:
        for where, value in policy_sites(doc):
            verdict = shapes.check(slot.value, value)
            if verdict.status == shapes.MISMATCH:
                out.append(f"{where}: {verdict.detail}")
    block = (doc or {}).get(FORMATION_SLOT)
    spec = root.children.get(FORMATION_SLOT)
    if isinstance(block, dict) and spec is not None:
        for key, value in block.items():
            child = spec.children.get(key)
            if child is None:
                out.append(f"{FORMATION_SLOT}.{key}: unknown key (the schema declares "
                           f"{', '.join(sorted(spec.children))})")
                continue
            verdict = shapes.check(child.value, value)
            if verdict.status == shapes.MISMATCH:
                out.append(f"{FORMATION_SLOT}.{key}: {verdict.detail}")
    return out


def problems(doc: dict, *, archive_dir: Path | str = ARCHIVE_DIR) -> list[str]:
    """Everything the compile refuses for these two slots. Empty below 6.3.24 (`later_slots`
    owns that refusal) and on an instance that declares neither slot."""
    declares = bool(policy_sites(doc)) or FORMATION_SLOT in (doc or {})
    if not declares:
        return []
    if not _version(doc):
        # A version this module cannot read must REFUSE, never skip: `()` sorts below every
        # version, so without this an unparsable string would wave both slots through
        # (vp-eng test-eval MINOR 3).
        raw = ((doc or {}).get("identity") or {}).get("bundle_schema_version")
        return [f"identity.bundle_schema_version {raw!r} is not a dotted numeric version, so whether "
                f"`{SLOT}` / `{FORMATION_SLOT}` are declared at it cannot be decided"]
    if _version(doc) < V6324:
        return []
    root = _dictionary_for(doc, Path(archive_dir))
    out = shape_problems(doc, root) if root is not None else []
    return out + formation_problems(doc)
