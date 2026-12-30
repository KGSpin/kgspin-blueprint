"""Read a v6.3 data dictionary as a walkable tree.

The dictionaries are PRESCRIPTIVE and mirror instance trees ("a dictionary reads
as a skeleton of a valid file"), so a conformance gate can walk
the two side by side. This module turns the yaml into that skeleton.

Two shapes matter:

  SPEC   a leaf field. Declares `value:` (the primitive type, in prose) and an
         `example:`; may declare `issued_only: true`.

  GROUP  a container. May carry its own `description:`, and holds child SPECs or
         GROUPs — `examples:` is a GROUP with `positive`/`negative` SPEC children,
         and the walker must recurse into it. (A previous walker classified any
         node with a description as a leaf and lost nine fields one level down.
         Hence: recurse into every non-reserved dict child, always.)

  WILDCARD KEY  `<SPACY_TYPE>`, `<REL_NAME>`, `<LIST_NAME>`... — the KEY DOMAIN is
         declared in the dictionary and the instance supplies the names. A group
         with a wildcard child matches ANY key at that position.

  SURFACE  from v6.3.5 every slot also declares `surface:` — WHO may change it
         (TUNABLE / BOOTSTRAP_ONLY / AGENTIC / DEPLOYMENT / STRUCTURAL) — with a
         one-line `surface_why:` and, where a slot's INTERIOR differs from the
         slot, `surface_overrides:`. They are metadata about the field, exactly
         as `description:` is, so they are RESERVED: a walker that treated
         `surface:` as a child would put a perfectly good instance key called
         `surface` under every field in the schema.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import loader

# Keys that describe a field rather than being one.
#
# `bootstrap` joined in v6.3.8.
# It is THE VALUE A GENERATOR WRITES INTO THIS SLOT when nobody has measured one
# — metadata about the field, exactly as `example:` is, and it is here rather
# than being read off `example:` because the two are different claims. An
# `example:` teaches the CONVENTION ("the example must teach the
# convention"); a `bootstrap:` is the number that actually lands, and reading a
# lands-in-production value off an illustrative one is the category error this
# repo keeps a `lineage:` field to avoid.
#
# "floors and weights are arbitrary, set them to the appropriate levels"
# (2026-09-12 11:20). These numbers move. With the value in prose only, moving
# one means editing the schema and then editing every generator spec that
# restates it, and the first author to do one and not the other creates a bundle
# whose floor disagrees with the schema that declares it — with nothing to catch
# it. `evidence_family_defaults:` already solved this for the evidence CELLS;
# this is the same fix for a SCALAR slot, and it needs no per-slot header.
#
# `declared_since` joined in v6.3.14.
# The version that first declares a slot, written ON
# the slot so a reader of one dictionary sees it. It is a claim for readers; nothing in this package reads it
# (a bundle below the schema floor is refused whole). Absent from every dictionary before v6.3.14.
#
# `read_site` joined in the same version (2026-09-18): the key kgspin-core READS
# for this slot, where the slot's own name is not that key verbatim (core reads the
# fan-out knobs as `fan_out_<leaf>`), so the tuning workflow's setters resolve the home. A name,
# not a location — the location is in `surface_why`.
#
#
# `tuning_mode` / `tuning_mode_why` joined in v6.3.23: BY WHICH
# MECHANISM a TUNABLE slot moves (calibrated | policy | local), beside `surface:`, which says WHO.
# Metadata about the field exactly as `surface:` is, so reserved for the same reason.
#
# `experimental` joined in v6.3.49: `experimental: true` marks a slot (and every slot under it) experimental, and on a
# map slot with a key domain `experimental: [key, ...]` marks those keys of the domain only. Metadata about the
# field, so reserved; and reserved whatever its body (`ALWAYS_META` below), so no schema can declare a field
# named `experimental` and no instance can write one (a bundle carries no experimental flag of its own).
#
# `required` joined in v6.3.55: a setting a bundle writes, always or under a condition. `scripts/compiler/required.py`
# reads it. Metadata about the field, reserved whatever its body, as `experimental` is.
RESERVED = frozenset(
    {"description", "value", "example", "example_key", "issued_only", "authored", "status",
     "surface", "surface_why", "surface_overrides", "bootstrap", "declared_since",
     "read_site", "read_events", "schema_default", "tuning_mode", "tuning_mode_why",
     "failure_modes",
     "entry_type", "read_by", "map_keys", "provenance_keys",
     "map_entry_type", "experimental", "required"}
)

# Dictionary header keys — file-level, not part of the instance skeleton.
#
# `legacy_key_index` joined in v6.3.3. It is a fact ABOUT this schema version —
# which keys this version renamed, and to what — and not a field any instance
# writes. Left out of this set it would become a perfectly good group in the
# skeleton, and an instance that wrote `legacy_key_index:` would walk into it
# and pass; its `renamed_from` list would also be reported UNPARSEABLE by the
# shape gate, because a list of records has no `value:` type and never should.
#: `surface_contract` joined in v6.3.5. It is a fact ABOUT this schema version —
#: that every slot in it declares `surface:` — and it is what makes the
#: completeness check version-agnostic: v6.3.1 through v6.3.4 declare no surfaces
#: and must not be reported as incomplete, and a future version that forgot the
#: annotations must not pass by simply omitting the header. Presence turns the
#: check on; the check then requires EVERY slot to carry one.
#: `bind_contract` and `evidence_family_defaults` joined in v6.3.6, on the same
#: argument. `bind_contract:` is the CLOSED kind vocabulary for
#: `anchors[].bind` — a fact about what this schema version admits, read by
#: `scripts/compiler/bind.py`. `evidence_family_defaults:` is the bootstrap weight the
#: COMPILER fills for a family an instance does not calibrate. Neither is a field
#: any instance writes; left out of this set they would become perfectly good
#: groups in the skeleton, and an instance that wrote one would walk into it and
#: pass.
#: `role_contract` joined in v6.3.7, on the same argument again. It is the CLOSED
#: role vocabulary an anchor entry's `use:` LIST may name, the fields each role's
#: sub-block carries, and the COMBINATIONS this version supports — a fact about
#: what this schema admits, read by `scripts/compiler/roles.py`. Not a field any
#: instance writes; left out of this set it would become a perfectly good group
#: in the skeleton, and an instance that wrote `role_contract:` would walk into
#: it and pass.
#: `relationship_floor_defaults` joined in v6.3.9, on the same argument a fourth
#: time. It is the BOOTSTRAP FLOOR for `relationships.<REL_NAME>.confidence_floor`
#: — per rel-evidence SOURCE, with the per-PREDICATE exceptions of 6.3.54 and
#: earlier, and from 6.3.55 the one summed floor — and it is a header rather than
#: a `bootstrap:` on the slot because the slot takes three shapes and a
#: `bootstrap:` is one number. Not a
#: field any instance writes; left out of this set it would become a perfectly
#: good group in the skeleton, and an instance that wrote
#: `relationship_floor_defaults:` would walk into it and pass.
#: `scripts/compiler/rel_floors.py` is the one reader.
#
# `required_pack_blocks` joined in v6.3.14: pack blocks the compiled artifact must
# carry for an instance at that version or above (2026-09-18). A fact about the
# VERSION, never a slot an instance writes. The compiler includes no pack at 6.3.48 and does not read it.
#
# `compiled_shape` joined in v6.3.15: the compiled artifact's shape per compiled key — the
# rows core's loader applies.
# A fact about what the compiler makes, never a slot an instance writes.
#
# `tuning_mode_contract` joined in v6.3.23, on `surface_contract`'s argument: presence turns the
# tuning-mode completeness check on (every TUNABLE slot must then carry `tuning_mode:`), and
# v6.3.5 through v6.3.22 — which declare no modes — are earlier, not incomplete.
# A fact about the VERSION (the packs its ruled pin list names), never a slot an instance writes.
HEADER = frozenset({"artifact", "schema_version", "status", "legacy_key_index",
                    "surface_contract", "bind_contract",
                    "evidence_family_defaults", "role_contract",
                    "relationship_floor_defaults", "required_pack_blocks",
                    "compiled_shape", "tuning_mode_contract",
                    "composition_contract", "entry_adornments", "reference_blocks", "entry_effects",
                    "key_lists"})

WILDCARD = re.compile(r"^<[A-Z_]+>$")


@dataclass
class Node:
    name: str
    path: tuple[str, ...]
    kind: str  # "spec" | "group"
    description: str = ""
    value: str = ""
    example: object = None
    example_key: str = ""
    issued_only: bool = False
    children: dict[str, "Node"] = field(default_factory=dict)
    #: The value the SCHEMA fixes for every predicate. Non-empty = no instance may write this slot (a gate error).
    schema_default: str = ""
    #: The slot's own `experimental: true` marker (schema v6.3.49). A slot under a marked slot is experimental too
    #: (`experimental_paths`); this flag is the slot's own marker only.
    experimental: bool = False
    #: `None` is a value of this slot (schema v6.3.55: a `required:` row whose `bootstrap:` is null), so a null written
    #: there stays.
    null_is_a_value: bool = False
    #: The keys of a map slot's key domain that its `experimental: [key, ...]` marker names (schema v6.3.49).
    experimental_keys: tuple[str, ...] = ()
    # Populated on the root only: the quoting defects the loader had to repair.
    repairs: list = field(default_factory=list)
    # Populated on the root only: the dictionary's `legacy_key_index:` header,
    # verbatim. Carried rather than dropped because the conformance gate owes an
    # author who writes a renamed key its DESTINATION, and the only place
    # that fact lives is the version's own dictionary.
    legacy_key_index: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `bind_contract:` header,
    #: verbatim. Carried rather than dropped for the same reason
    #: `legacy_key_index` is: the validator and the compiler both owe an author
    #: the same answer about a `bind` kind name, and the only place that fact
    #: lives is the version's own dictionary. `scripts/compiler/bind.py` is the reader.
    bind_contract: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `evidence_family_defaults:`
    #: header, verbatim. The bootstrap weight the compiler fills for a family an
    #: instance does not calibrate (v6.3.6: `role`).
    evidence_family_defaults: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `role_contract:` header,
    #: verbatim. The closed role vocabulary and supported combinations for a
    #: multi-role `use:` (v6.3.7). Carried rather than dropped for the reason
    #: `bind_contract` is: the validator and the compiler owe an author the same
    #: answer about the same role name. `scripts/compiler/roles.py` is the reader.
    role_contract: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `relationship_floor_defaults:`
    #: header, verbatim (v6.3.9). The bootstrap floor a generator writes into
    #: `relationships.<p>.confidence_floor`, keyed by core's rel-evidence SOURCE
    #: and overridden per predicate. Carried rather than dropped for the reason
    #: `evidence_family_defaults` is: a number that lives in a generator is a
    #: calibration claim no bundle can be read against.
    #: `scripts/compiler/rel_floors.py` is the one reader.
    relationship_floor_defaults: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's own `schema_version:` header.
    #: Read by `scripts/compiler/bind.py` to say, for a kind this version does not
    #: declare, which LATER archived version does (schema v6.3.12).
    schema_version: str = ""
    artifact: str = ""
    #: Populated on the root only: the dictionary's `entry_adornments:` header (v6.3.42), verbatim. Its
    #: `sugars.<sugar>` keys are the adornments an entry of that sugar's list may carry, which is what the
    #: closed-key rule reads for the keys of a list entry.
    entry_adornments: dict = field(default_factory=dict)
    key_lists: dict = field(default_factory=dict)

    @property
    def is_wildcard(self) -> bool:
        return bool(WILDCARD.match(self.name))

    def wildcard_child(self) -> "Node | None":
        for child in self.children.values():
            if child.is_wildcard:
                return child
        return None

    def child_for(self, key: str) -> "Node | None":
        """Resolve an instance key: exact name first, then the wildcard slot."""
        if key in self.children:
            return self.children[key]
        return self.wildcard_child()

    def walk(self):
        yield self
        for child in self.children.values():
            yield from child.walk()


def load(path: str | Path) -> Node:
    """Load a dictionary into a skeleton tree.

    Uses the tolerant loader: three of the four ratified dictionaries do not
    parse as written, and a walker that simply raised would report nothing about
    them at all. `root.repairs` carries the defects forward so the gate reports
    them rather than swallowing them.
    """
    result = loader.load_repaired(path)
    if result.data is None:
        raise ValueError(f"{path}: will not load even after repair — {result.error}")
    raw = result.data
    root = Node(name=Path(path).name, path=(), kind="group")
    root.repairs = result.repairs
    index = raw.get("legacy_key_index")
    root.legacy_key_index = index if isinstance(index, dict) else {}

    contract = raw.get("bind_contract")
    root.bind_contract = contract if isinstance(contract, dict) else {}
    defaults = raw.get("evidence_family_defaults")
    root.evidence_family_defaults = defaults if isinstance(defaults, dict) else {}
    roles = raw.get("role_contract")
    root.role_contract = roles if isinstance(roles, dict) else {}
    floors = raw.get("relationship_floor_defaults")
    root.relationship_floor_defaults = floors if isinstance(floors, dict) else {}
    root.schema_version = _text(raw.get("schema_version"))
    root.artifact = _text(raw.get("artifact"))
    adornments = raw.get("entry_adornments")
    root.entry_adornments = adornments if isinstance(adornments, dict) else {}
    # The named lists a `map <KEY> in key_lists.<list> -> <VALUE>` type takes its keys from (data, not code).
    lists = raw.get("key_lists")
    root.key_lists = {name: tuple(str(m) for m in members) for name, members in lists.items()
                      if not name.startswith("_") and isinstance(members, list)} if isinstance(lists, dict) else {}
    for key, value in raw.items():
        if key in HEADER or key.startswith("_"):
            continue
        root.children[key] = _build(key, (key,), value)
    return root


def _build(name: str, path: tuple[str, ...], raw: object) -> Node:
    if not isinstance(raw, dict):
        # A dictionary key whose body is a scalar/list is a declaration by
        # example only. Kept as a spec so nothing vanishes from the tree.
        return Node(name=name, path=path, kind="spec", example=raw)

    # `description` is metadata when it is prose and a FIELD when it is a spec.
    # The domain bundle declares identity.description — "one sentence on what
    # this domain extracts" — and a walker that treats the name as reserved
    # unconditionally reports a perfectly good field as an unknown key.
    #
    # `status` HAS THE SAME COLLISION AND TAKES THE SAME ANSWER, from schema
    # v6.3.8, which declares `relationships.<REL_NAME>.status`. The name is in
    # `RESERVED` because a dictionary NODE may carry `status: rc` as metadata
    # about itself; it is also the name of a perfectly good instance field. The
    # discriminator is the same one `description` uses and is the only one
    # available: metadata is a SCALAR, a field declaration is a MAPPING carrying
    # `value:`/`description:`. Handled by the generic rule below rather than by a
    # second special case — see the `RESERVED` filter in the loop.
    meta_description = raw.get("description")
    if isinstance(meta_description, dict):
        meta_description = None

    node = Node(
        name=name,
        path=path,
        kind="spec",
        description=_text(meta_description),
        value=_text(raw.get("value")),
        example=raw.get("example"),
        example_key=_text(raw.get("example_key")),
        issued_only=bool(raw.get("issued_only")),
        schema_default=_text(raw.get("schema_default")),
        experimental=_marker(path, raw) is True,
        experimental_keys=_marker_keys(path, raw),
        null_is_a_value="required" in raw and "bootstrap" in raw and raw["bootstrap"] is None,
    )
    # A RESERVED name whose body is a MAPPING is a FIELD DECLARATION, not
    # metadata: metadata is always a scalar (`status: rc`, `value: float 0-1`,
    # `surface: TUNABLE`). Generalised from the `description`-only special case
    # on schema v6.3.8, which declares `relationships.<REL_NAME>.status` — the
    # narrow rule would have dropped that slot from the skeleton in silence, and
    # an instance writing it would then be reported as an unknown key while the
    # dictionary right there declared it.
    #
    # `example`, `bootstrap` and `surface_overrides` are EXEMPT from the
    # generalisation and stay reserved unconditionally: an `example:` is
    # frequently a mapping (it is a sample VALUE), a `bootstrap:` is the same
    # kind of thing one register down (it is the value that LANDS, so a slot
    # whose `value:` is a map has a map for a bootstrap), and
    # `surface_overrides:` is a mapping by definition. Reading any of them as a
    # field would put a slot in the skeleton that no instance writes and that
    # every one of them would then be missing.
    #
    # `bootstrap` JOINED THE EXEMPTION IN v6.3.9 and it was a latent defect
    # rather than a new case. It arrived in v6.3.8 as a scalar on one slot, so
    # the generalisation above never met it as a mapping; the first map-valued
    # bootstrap would have grown a phantom `…confidence_floor.bootstrap` slot in
    # the skeleton, and the failure would have surfaced three steps away as
    # `export_surface` REFUSING the whole version for a slot carrying no
    # `surface:`. v6.3.9 does not in fact use a map bootstrap — the floor
    # defaults live in `relationship_floor_defaults:` because they vary per
    # predicate too — so this is fixed with a planted test rather than found by
    # the next author to try one.
    ALWAYS_META = ("example", "bootstrap", "surface_overrides", "failure_modes", "experimental", "required")
    for key, child in raw.items():
        if key in RESERVED and (key in ALWAYS_META or not isinstance(child, dict)):
            continue
        node.children[key] = _build(key, path + (key,), child)
    if node.children and not node.value and not node.issued_only:
        node.kind = "group"
    return node


#: The slot key that marks a field experimental (schema v6.3.49): `true` for the slot, or a list of keys for those
#: keys of a map slot's key domain.
EXPERIMENTAL = "experimental"


def _marker(path: tuple[str, ...], raw: dict) -> bool | tuple[str, ...]:
    """A slot's own experimental marker: `true`, a non-empty list of key names on a map slot (one whose `value` is a
    `map`), or absent (False). Any other value is a defect of the schema file."""
    if EXPERIMENTAL not in raw:
        return False
    value = raw[EXPERIMENTAL]
    if value is True:
        return True
    is_map = str(raw.get("value", "")).startswith("map")
    if is_map and isinstance(value, list) and value and all(isinstance(k, str) and k for k in value):
        return tuple(value)
    raise ValueError(f"schema slot `{'.'.join(path)}` carries `{EXPERIMENTAL}: {value!r}`; the marker is `true`, or "
                     "on a map slot a list of the key names it marks")


def _marker_keys(path: tuple[str, ...], raw: dict) -> tuple[str, ...]:
    marker = _marker(path, raw)
    return marker if isinstance(marker, tuple) else ()


def experimental_paths(root: Node) -> list[str]:
    """Every experimental field of the schema, as `/`-joined schema paths (the surface export's slot names), sorted: a
    slot that carries `experimental: true`, every slot under one, and `<slot>/<key>` for each key a map slot's
    marker names."""
    out: list[str] = []

    def walk(node: Node, inherited: bool) -> None:
        marked = inherited or node.experimental
        if marked and node.path:
            out.append("/".join(node.path))
        out.extend("/".join(node.path + (key,)) for key in node.experimental_keys)
        for child in node.children.values():
            walk(child, marked)

    walk(root, False)
    return sorted(out)


def experimental_in_use(doc: object, root: Node) -> list[str]:
    """The experimental fields `doc` writes, as dotted paths with the document's own keys, sorted: on each branch the
    highest slot that carries the marker (a marked slot's interior is not listed again), and each marked key a map
    slot's value writes. A key resolves as the walk
    of the conformance gate resolves it: a child the node declares by name, else the node's `<WILDCARD>` child."""
    out: list[str] = []

    def walk(node: object, spec: Node, path: tuple[str, ...]) -> None:
        if not isinstance(node, dict):
            return
        for raw_key, value in node.items():
            key = str(raw_key)
            child = spec.child_for(key)
            if child is None:
                continue
            if child.experimental:
                out.append(".".join(path + (key,)))
                continue
            if child.experimental_keys and isinstance(value, dict):
                out.extend(".".join(path + (key, str(k))) for k in value if str(k) in child.experimental_keys)
            walk(value, child, path + (key,))

    walk(doc, root, ())
    return sorted(out)


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def retired_paths(root: Node) -> dict[tuple[str, ...], str]:
    """{schema path: note} for every slot the schema still lists but marks retired in its `legacy_key_index:`
    (`deprecated:` and `renamed_from:` entries whose `path` names a declared slot). The gates refuse such a slot like
    an undeclared key. A retired key the schema no longer lists needs no entry here: it is undeclared already. The
    note names the replacement, following the chain when a replacement is itself retired."""
    declared = {node.path for node in root.walk() if node.path}
    found: dict[tuple[str, ...], tuple[str, str, str]] = {}
    index = root.legacy_key_index or {}
    for section in ("deprecated", "renamed_from"):
        for entry in index.get(section) or ():
            if not isinstance(entry, dict):
                continue
            replaced_by = _text(entry.get("superseded_by") or entry.get("now"))
            for raw in _text(entry.get("path")).split(" AND "):
                path = tuple(part for part in raw.strip().split(".") if part)
                if path in declared:
                    found[path] = (_text(entry.get("key")), _text(entry.get("since")), replaced_by)
    out: dict[tuple[str, ...], str] = {}
    for path, (key, since, replaced_by) in found.items():
        seen = {path}
        target = tuple(replaced_by.split("."))
        while target in found and target not in seen:
            seen.add(target)
            replaced_by = found[target][2]
            target = tuple(replaced_by.split("."))
        out[path] = f"`{key}` is retired from schema {since}" + (f"; use {replaced_by}" if replaced_by else "")
    return out
