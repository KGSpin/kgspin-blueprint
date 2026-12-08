"""Slots a LATER schema version declares — the structured refusal below that version.

sprint-schema-v6313-gliner-aliases-and-sibling-20260917 (CTO-approved plan, items 1-3).

THE PROBLEM. An instance declaring `bundle_schema_version: 6.3.12` that writes a slot
first declared in 6.3.13 is making a claim its own version cannot explain (BUG-333,
forwards). Before this module the two gates disagreed about it, and neither said why:

  * `gliner_label_aliases` (top level) — conformance reported "unknown key", and the
    compile DROPPED it without a word: `compile_v63` builds the artifact from a fixed
    key list, so an undeclared block read exactly like a block nobody wrote.
  * `evidence_weights.<T>.sibling` — conformance said nothing (a cell's family name
    is not modelled by the skeleton) and the compile CARRIED it, so an artifact whose
    version predates the family delivered a weight for it.

THE ANSWER, ONE READER FOR BOTH GATES (`conformance.py` at validate, `compile_v63.py`
at compile), in the form 6.3.12 set for bind kinds:

    validator.gliner_label_aliases.undeclared declared_since=6.3.13
    validator.evidence_weights.sibling.undeclared type=<T> declared_since=6.3.13

`declared_since` is READ FROM THE ARCHIVES — the first archived v6.3 dictionary that
declares the top-level slot, or whose `evidence_family_defaults:` names the family.
No version number and no slot or family name is written here. A MUST-FAIL control
in the tests removes the 6.3.13 archive and the key disappears.

THE FAMILY RULE HAS A FLOOR, AND IT IS READ, NOT WRITTEN. `evidence_family_defaults:`
was a one-family table (`role`) in 6.3.6 and 6.3.7 and became the full roster's
weights in 6.3.8, so "first version whose table names `anchor`" is 6.3.8 although
`anchor` cells are far older. A family is therefore refused only on an instance whose
OWN version's table is a roster table — one that declares `scope: every_type` on a
family, which is the 6.3.8 ruling's mark ("the bootstrap emits EVERY family"). Below
that, the table never claimed to list the families, so its silence proves nothing.

`alias_problems` is the SHAPE of `gliner_label_aliases`, checked the way kgspin-core's
`execution/gliner_label_aliases.py` checks it at load (f148f29): the compile refuses
what core would raise on, so no artifact is produced that core cannot load.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from . import bind as bind_mod
from . import deprecations, dictionary

SLOT_KEY = "validator.{slot}.undeclared"
FAMILY_KEY = "validator.evidence_weights.{family}.undeclared"

_V63 = re.compile(r"^v(?P<v>6\.3\.\d+)$")


def _version_key(version: str) -> tuple[int, ...] | None:
    parts = str(version or "").strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else None


def _signature(archive_dir: Path) -> tuple:
    return tuple(sorted(
        (p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in archive_dir.glob("v6.3.*.yaml")
        if _V63.match(p.stem)))


@lru_cache(maxsize=16)
def _scan(archive_dir: str, signature: tuple) -> tuple[dict, dict, frozenset, dict, dict]:
    """(slot -> first version, family -> first version, roster-table versions,
    (slot, field) -> first version), cached on the archive files' names, mtimes and
    sizes. A FIELD is a named (non-wildcard) child of a top-level GROUP slot — the
    unit a v6.3.14 block's refusal names (`validator.<slot>.<field>.undeclared`)."""
    archive = Path(archive_dir)
    slots: dict[str, str] = {}
    families: dict[str, str] = {}
    fields: dict[tuple[str, str], str] = {}
    #: node path -> first version, for every node that carries a WRITTEN
    #: `declared_since:` in some archive (v6.3.14 onward) — the nested fields the
    #: structured refusal covers. Keyed by the dictionary path, wildcards included.
    marked: dict[tuple[str, ...], str] = {}
    first_seen: dict[tuple[str, ...], str] = {}
    roster_tables: set[str] = set()
    versions = sorted((_version_key(_V63.match(Path(n).stem).group("v")),
                       _V63.match(Path(n).stem).group("v")) for n, _m, _s in signature)
    for _key, version in versions:
        try:
            root = dictionary.load(archive / f"v{version}.yaml")
            table = bind_mod.defaults(root)
        except (bind_mod.BindDefect, ValueError):
            continue
        for node in root.walk():
            if node is not root:
                first_seen.setdefault(node.path, version)
                if node.declared_since:
                    marked.setdefault(node.path, "")
        for slot, node in root.children.items():
            slots.setdefault(slot, version)
            if node.kind == "group":
                for child in node.children.values():
                    if not child.is_wildcard:
                        fields.setdefault((slot, child.name), version)
        for family in table:
            families.setdefault(family, version)
        if any(str(rec.get("scope") or "") == "every_type" for rec in table.values()):
            roster_tables.add(version)
    marked = {path: first_seen[path] for path in marked}
    return slots, families, frozenset(roster_tables), fields, marked


def declared_versions(archive_dir: Path | str = deprecations.ARCHIVE) -> dict[str, dict[str, str]]:
    """{"slots": {slot: first version}, "families": {family: first version}}."""
    archive_dir = Path(archive_dir)
    slots, families, _, fields, marked = _scan(str(archive_dir.resolve()),
                                               _signature(archive_dir))
    return {"slots": dict(slots), "families": dict(families),
            "fields": {f"{slot}.{name}": v for (slot, name), v in fields.items()},
            "marked": {".".join(path): v for path, v in marked.items()}}


def _later(since: str | None, version: str) -> bool:
    here, then = _version_key(version), _version_key(since or "")
    return here is not None and then is not None and then > here


def undeclared(doc: dict, archive_dir: Path | str = deprecations.ARCHIVE, *,
               version: str | None = None) -> list[tuple[str, str]]:
    """(where, message) for every slot or family this instance writes that its OWN
    version does not declare and a LATER archived version does. Empty when the
    instance names no version, or one with no archive — conformance already reports
    that instance as a wall of unknown keys.

    `version` overrides the instance's own `bundle_schema_version`: the landing gate
    judges an instance against the dictionary it was HANDED, which is the version
    whose silence the message must describe. A top-level slot's `where` is the bare
    slot name; a family's is its dotted path."""
    if version is None:
        version = str((doc.get("identity") or {}).get("bundle_schema_version") or "")
    version = str(version).strip()
    archive_dir = Path(archive_dir)
    path = deprecations.archive_for(version, archive_dir)
    if not version or not path.is_file():
        return []
    slots, families, roster_tables, _fields, _marked = _scan(str(archive_dir.resolve()),
                                                             _signature(archive_dir))
    root = dictionary.load(path)
    out: list[tuple[str, str]] = []
    for key in doc:
        if key in root.children or key in dictionary.HEADER:
            continue
        since = slots.get(key)
        if _later(since, version):
            out.append((key, (
                f"{SLOT_KEY.format(slot=key)} declared_since={since} — `{key}` is not "
                f"declared by schema {version}; schema {since} declares it. Raise "
                f"`bundle_schema_version` to {since} or remove the key: a slot the "
                "instance's own version cannot explain must not travel into its "
                "artifact.")))
    out.extend(_later_nested_fields(doc, root, archive_dir, version))
    if version not in roster_tables:
        return out
    own = set(bind_mod.defaults(root))
    for parent, body in sorted((doc.get("ontology") or {}).items()):
        if not isinstance(body, dict):
            continue
        for type_name, spec in sorted(body.items()):
            if not (str(type_name).isupper() and isinstance(spec, dict)):
                continue
            weights = spec.get("evidence_weights")
            for family in sorted(weights) if isinstance(weights, dict) else ():
                since = families.get(family)
                if family in own or not _later(since, version):
                    continue
                out.append((f"ontology.{parent}.{type_name}.evidence_weights.{family}", (
                    f"{FAMILY_KEY.format(family=family)} type={type_name} "
                    f"declared_since={since} — the evidence family `{family}` is not "
                    f"declared by schema {version}; schema {since} declares it. Raise "
                    f"`bundle_schema_version` to {since} or remove the cell.")))
    return out


# -- gliner_label_aliases: the shape core checks at load ---------------------------

ALIAS_SLOT = "gliner_label_aliases"


def declared_types(doc: dict) -> list[str]:
    """The instance's extracted DOMAIN types (`ontology.<SPACY_TYPE>.<DOMAIN_TYPE>`)."""
    return sorted(
        name for body in (doc.get("ontology") or {}).values() if isinstance(body, dict)
        for name, spec in body.items() if str(name).isupper() and isinstance(spec, dict))


def alias_problems(doc: dict) -> list[str]:
    """Every reason kgspin-core would refuse this instance's `gliner_label_aliases`
    at load, plus the schema's own `list` shape. Empty when the key is absent."""
    if ALIAS_SLOT not in doc:
        return []
    raw = doc[ALIAS_SLOT]
    if not isinstance(raw, dict):
        return [f"{ALIAS_SLOT} is {type(raw).__name__}; the schema declares a map "
                "DOMAIN_TYPE -> list of label texts"]
    types = declared_types(doc)
    known = {t.casefold(): t for t in types}
    problems: list[str] = []
    claimed: dict[str, str] = {}
    for type_id, labels in raw.items():
        type_id = str(type_id)
        where = f"{ALIAS_SLOT}.{type_id}"
        if type_id not in types:
            problems.append(f"{where}: {type_id!r} is not a declared extracted type of this "
                            f"instance {types} — the type id is the world-graph join key "
                            "and an alias must map back to one")
        if not isinstance(labels, list) or not labels:
            problems.append(f"{where} must be a non-empty list of label texts; got {labels!r}")
            continue
        for label in labels:
            text = str(label).strip() if isinstance(label, str) else ""
            if not text:
                problems.append(f"{where} carries an empty or non-text label {label!r}")
                continue
            key = text.casefold()
            prior = claimed.get(key)
            if prior is not None and prior != type_id:
                problems.append(f"{where}: label {text!r} is also claimed by {prior!r} — "
                                "a label must map to exactly one type")
            claimed.setdefault(key, type_id)
            shadowed = known.get(key)
            if shadowed is not None and shadowed != type_id:
                problems.append(f"{where}: label {text!r} spells the distinct type id "
                                f"{shadowed!r}")
    return problems



# -- nested fields a later version declares (v6.3.14 onward) -----------------------

def _resolves(root: dictionary.Node, path: tuple[str, ...]) -> bool:
    """Whether `root` declares the dictionary path (wildcard segments by NAME)."""
    node = root
    for part in path:
        child = node.children.get(part)
        if child is None:
            return False
        node = child
    return True


def _instances(doc: object, path: tuple[str, ...], concrete: tuple[str, ...] = ()):
    """Every concrete key path in `doc` matching the dictionary `path` (a `<WILDCARD>`
    segment matches any key)."""
    if not path:
        yield concrete
        return
    if not isinstance(doc, dict):
        return
    head, rest = path[0], path[1:]
    keys = list(doc) if dictionary.WILDCARD.match(head) else ([head] if head in doc else [])
    for key in keys:
        yield from _instances(doc[key], rest, concrete + (str(key),))


def _later_nested_fields(doc: dict, root: dictionary.Node, archive_dir: Path,
                         version: str) -> list[tuple[str, str]]:
    """A NESTED field (below a top-level slot the instance's version declares) that a
    later archive declares and marks with a written `declared_since:`. Only marked
    fields: every older nested addition keeps the generic unknown-key finding it
    always had, so no earlier gate's message moves."""
    _s, _f, _r, _fields, marked = _scan(str(Path(archive_dir).resolve()),
                                        _signature(Path(archive_dir)))
    out: list[tuple[str, str]] = []
    for path, since in sorted(marked.items()):
        if len(path) < 2 or path[0] not in root.children or not _later(since, version):
            continue
        if _resolves(root, path):
            continue
        pattern = ".".join(path)
        for concrete in _instances(doc, path):
            where = ".".join(concrete)
            out.append((where, (
                f"{SLOT_KEY.format(slot=pattern)} declared_since={since} at={where} — "
                f"`{pattern}` is not declared by schema {version}; schema {since} "
                f"declares it. Raise `bundle_schema_version` to {since} or remove the "
                "field.")))
    return out


# -- sections.<SECTION_NAME>.key_value_templates (v6.3.14): core's parser's shape ---

KV_FIELD = "key_value_templates"


def kv_template_problems(doc: dict) -> list[str]:
    """Every template `execution/metadata_kv_blocks.build_kv_template_index` (core
    1496df52) would SKIP — a record that is not a mapping, a blank template or one
    without `{value}` — plus a `split` that is not a list of non-empty strings.
    Core logs and skips; an artifact carrying one reads as a declared template that
    never fires, so the compile refuses it instead."""
    problems: list[str] = []
    for name, section in sorted((doc.get("sections") or {}).items()):
        if not isinstance(section, dict) or KV_FIELD not in section:
            continue
        where = f"sections.{name}.{KV_FIELD}"
        templates = section[KV_FIELD]
        if not isinstance(templates, dict) or not templates:
            problems.append(f"{where} must be a non-empty map KEY -> template record; "
                            f"got {templates!r}")
            continue
        for key, spec in templates.items():
            at = f"{where}.{key}"
            if not str(key).strip():
                problems.append(f"{at}: the key is blank")
            if not isinstance(spec, dict):
                problems.append(f"{at} must be a mapping with `template` (and optional "
                                f"`split`); got {spec!r}")
                continue
            unknown = sorted(set(spec) - {"template", "split"})
            if unknown:
                problems.append(f"{at} unknown keys {unknown}")
            template = spec.get("template")
            if not isinstance(template, str) or "{value}" not in template:
                problems.append(f"{at}.template must be a string containing `{{value}}`; "
                                f"got {template!r}")
            split = spec.get("split")
            if split is not None and not (isinstance(split, list) and split
                                          and all(isinstance(d, str) and d for d in split)):
                problems.append(f"{at}.split must be a non-empty list of non-empty "
                                f"strings; got {split!r}")
    return problems


# -- required_pack_blocks (v6.3.14): read from the instance's own version --------------

def required_pack_blocks(version: str, archive_dir: Path | str = deprecations.ARCHIVE
                         ) -> tuple[str, ...]:
    """The pack blocks the dictionary AT `version` requires of a compiled artifact
    (its `required_pack_blocks:` header). Empty for any version whose dictionary
    declares none, so no artifact below the declaring version moves."""
    path = deprecations.archive_for(str(version), Path(archive_dir))
    if not path.is_file():
        return ()
    import yaml
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    header = raw.get("required_pack_blocks") or {}
    return tuple(str(b["block"]) for b in header.get("blocks") or () if b.get("block"))
