"""Read a v6.3 data dictionary as a walkable tree.

The dictionaries are PRESCRIPTIVE and mirror instance trees ("a dictionary reads
as a skeleton of a valid file", MODEL.md sect. 2), so a conformance gate can walk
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
# `bootstrap` joined in v6.3.8 (AMENDMENT-2).
# It is THE VALUE A GENERATOR WRITES INTO THIS SLOT when nobody has measured one
# — metadata about the field, exactly as `example:` is, and it is here rather
# than being read off `example:` because the two are different claims. An
# `example:` teaches the CONVENTION ("N7: the example must teach the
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
# the slot so a reader of one dictionary sees it. It is a CLAIM, never an authority:
# the refusal below a version reads `declared_since` from the ARCHIVES
# (`scripts/v63/later_slots.py`), and a test fails any slot whose written claim
# disagrees with that read. Absent from every dictionary before v6.3.14.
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
RESERVED = frozenset(
    {"description", "value", "example", "example_key", "issued_only", "authored", "status",
     "surface", "surface_why", "surface_overrides", "bootstrap", "declared_since",
     "read_site", "read_events", "schema_default", "tuning_mode", "tuning_mode_why",
     "failure_modes",
     "entry_type", "read_by", "map_keys", "provenance_keys",
     "map_entry_type"}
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
#: `scripts/v63/bind.py`. `evidence_family_defaults:` is the bootstrap weight the
#: COMPILER fills for a family an instance does not calibrate. Neither is a field
#: any instance writes; left out of this set they would become perfectly good
#: groups in the skeleton, and an instance that wrote one would walk into it and
#: pass.
#: `role_contract` joined in v6.3.7, on the same argument again. It is the CLOSED
#: role vocabulary an anchor entry's `use:` LIST may name, the fields each role's
#: sub-block carries, and the COMBINATIONS this version supports — a fact about
#: what this schema admits, read by `scripts/v63/roles.py`. Not a field any
#: instance writes; left out of this set it would become a perfectly good group
#: in the skeleton, and an instance that wrote `role_contract:` would walk into
#: it and pass.
#: `relationship_floor_defaults` joined in v6.3.9, on the same argument a fourth
#: time. It is the BOOTSTRAP FLOOR for `relationships.<REL_NAME>.confidence_floor`
#: — per rel-evidence SOURCE, with the per-PREDICATE exceptions — and it is a
#: header rather than a `bootstrap:` on the slot because neither dimension fits
#: there: the slot sits under a `<REL_NAME>` wildcard, so one declaration governs
#: every predicate, and a per-predicate exception written on it would be a number
#: for `holds_position_at` standing in the declaration for `acquired`. Not a
#: field any instance writes; left out of this set it would become a perfectly
#: good group in the skeleton, and an instance that wrote
#: `relationship_floor_defaults:` would walk into it and pass.
#: `scripts/v63/rel_floors.py` is the one reader.
#
# `required_pack_blocks` joined in v6.3.14: pack blocks the compiled artifact must
# carry for an instance at that version or above (2026-09-18). A fact about the
# VERSION, read by `scripts/v63/pack_blocks.py`, never a slot an instance writes.
#
# `compiled_shape` joined in v6.3.15: the compiled artifact's shape per compiled key — the
# rows core's loader applies (request BLUEPRINT-REQ-20260918-compiled-shape-declaration).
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
                    "composition_contract", "entry_adornments", "reference_blocks", "entry_effects"})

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
    #: WHO may change this slot, from the dictionary's own `surface:` declaration.
    #: Empty on every dictionary before v6.3.5, which declared none.
    surface: str = ""
    surface_why: str = ""
    #: v6.3.23: BY WHICH MECHANISM a TUNABLE slot moves — calibrated | policy | local — and why.
    #: Empty on every node before v6.3.23 and on every non-TUNABLE node.
    tuning_mode: str = ""
    tuning_mode_why: str = ""
    #: The version that first declares this slot, as WRITTEN on it (v6.3.14 onward).
    #: A claim: `scripts/v63/later_slots.py` refuses from the ARCHIVES' answer, and a
    #: test holds the two together. Empty on every node before v6.3.14.
    declared_since: str = ""
    #: v6.3.15: the value the SCHEMA fixes for every predicate. Non-empty = no instance
    #: may write this slot (a gate error). Empty on every node before v6.3.15.
    schema_default: str = ""
    #: The value a GENERATOR writes into this slot when nobody has measured one
    #: (schema v6.3.8). `None` where the dictionary declares none, which is every
    #: slot but one today — an absent bootstrap means "this slot has no default
    #: and a generator must not invent one", which is the standing rule
    #: (RCA 2026-08-10) and must stay distinguishable from a bootstrap of 0.
    bootstrap: object = None
    #: Sub-paths BENEATH this slot that carry a different surface, as declared
    #: `{"<dotted suffix, `*` matches one segment>": SURFACE}`. One slot needs it
    #: today: an `evidence_weights` CELL is tunable in its `.value` and
    #: bootstrap-only in its `.lineage`, and the two live inside one leaf whose
    #: interior the skeleton does not model.
    surface_overrides: dict = field(default_factory=dict)
    failure_modes: dict = field(default_factory=dict)
    read_events: tuple = ()
    # Populated on the root only: the quoting defects the loader had to repair.
    repairs: list = field(default_factory=list)
    # Populated on the root only: the dictionary's `legacy_key_index:` header,
    # verbatim. Carried rather than dropped because the conformance gate owes an
    # author who writes a renamed key its DESTINATION (G-E), and the only place
    # that fact lives is the version's own dictionary.
    legacy_key_index: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `surface_contract:` header.
    #: Non-empty means this version declares a surface for every slot, which is
    #: what `scripts/v63/surface.py` checks rather than assumes.
    surface_contract: str = ""
    #: Populated on the root only: the dictionary's `tuning_mode_contract:` header (v6.3.23).
    #: Non-empty means every TUNABLE slot declares a `tuning_mode:`, which
    #: `scripts/v63/surface.py` checks rather than assumes.
    tuning_mode_contract: str = ""
    #: Populated on the root only: the dictionary's `bind_contract:` header,
    #: verbatim. Carried rather than dropped for the same reason
    #: `legacy_key_index` is: the validator and the compiler both owe an author
    #: the same answer about a `bind` kind name, and the only place that fact
    #: lives is the version's own dictionary. `scripts/v63/bind.py` is the reader.
    bind_contract: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `evidence_family_defaults:`
    #: header, verbatim. The bootstrap weight the compiler fills for a family an
    #: instance does not calibrate (v6.3.6: `role`).
    evidence_family_defaults: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `role_contract:` header,
    #: verbatim. The closed role vocabulary and supported combinations for a
    #: multi-role `use:` (v6.3.7). Carried rather than dropped for the reason
    #: `bind_contract` is: the validator and the compiler owe an author the same
    #: answer about the same role name. `scripts/v63/roles.py` is the reader.
    role_contract: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's `relationship_floor_defaults:`
    #: header, verbatim (v6.3.9). The bootstrap floor a generator writes into
    #: `relationships.<p>.confidence_floor`, keyed by core's rel-evidence SOURCE
    #: and overridden per predicate. Carried rather than dropped for the reason
    #: `evidence_family_defaults` is: a number that lives in a generator is a
    #: calibration claim no bundle can be read against (RCA 2026-08-10).
    #: `scripts/v63/rel_floors.py` is the one reader.
    relationship_floor_defaults: dict = field(default_factory=dict)
    #: Populated on the root only: the dictionary's own `schema_version:` header.
    #: Read by `scripts/v63/bind.py` to say, for a kind this version does not
    #: declare, which LATER archived version does (schema v6.3.12).
    schema_version: str = ""
    artifact: str = ""

    @property
    def is_wildcard(self) -> bool:
        return bool(WILDCARD.match(self.name))

    @property
    def has_example(self) -> bool:
        return self.example is not None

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
    root.surface_contract = _text(raw.get("surface_contract"))
    root.tuning_mode_contract = _text(raw.get("tuning_mode_contract"))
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
        surface=_text(raw.get("surface")),
        surface_why=_text(raw.get("surface_why")),
        tuning_mode=_text(raw.get("tuning_mode")),
        tuning_mode_why=_text(raw.get("tuning_mode_why")),
        declared_since=_text(raw.get("declared_since")),
        schema_default=_text(raw.get("schema_default")),
        bootstrap=raw.get("bootstrap"),
        surface_overrides=(raw.get("surface_overrides")
                           if isinstance(raw.get("surface_overrides"), dict) else {}),
        failure_modes=(raw.get("failure_modes") if isinstance(raw.get("failure_modes"), dict) else {}),
        read_events=(tuple(str(e) for e in raw.get("read_events"))
                     if isinstance(raw.get("read_events"), list) else ()),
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
    ALWAYS_META = ("example", "bootstrap", "surface_overrides", "failure_modes")
    for key, child in raw.items():
        if key in RESERVED and (key in ALWAYS_META or not isinstance(child, dict)):
            continue
        node.children[key] = _build(key, path + (key,), child)
    if node.children and not node.value and not node.issued_only:
        node.kind = "group"
    return node


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    return str(value)


def leaves(root: Node):
    for node in root.walk():
        if node.kind == "spec" and node is not root:
            yield node
