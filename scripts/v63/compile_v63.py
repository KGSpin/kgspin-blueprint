"""Compile a v6.3 domain instance into the form core's executor consumes.

WHAT THE EXECUTOR ACTUALLY NEEDS, read off its own constructors rather than
guessed at:

  Calibrator(evidence_weights)      {type: {family: scalar | {table: uri}}}
                                    "The engine holds none of it — the mapping
                                     is passed in."
  OntologyEligibility(children_by_parent)
                                    {spacy_parent: (domain types,)}; `parent_of`
                                    is DERIVED there, so this compile must not
                                    author it — one authority.

Everything else in the compiled artifact serves steps that are not bound yet,
and is emitted anyway: a compile that only produced what today's two
handlers read would have to be rewritten the morning a third lands.

DETERMINISM. No timestamps, no clock. The provenance stamp is a DIGEST of the
inputs, so the same instance and pack always compile to the same bytes and two
artifacts can be diffed. A `compiled_at` is accepted as a parameter for the
issued artifact, and is absent unless supplied.

REFS ARE RESOLVED HERE and the authored yaml keeps its refs. The authored
form is logic; the compiled form is convenience — a compiled artifact that had
been written back over the source would have destroyed the one authority the ref
exists to create.

NO FINGERPRINTS (2026-09-04).
The centroid fingerprint mechanism was dropped on measurement, and this compile
lost its whole fingerprint path with it: the `fingerprints` block, the referenced
payload and its per-file sha256 pins, the loader-buildability gate, the threshold
and threshold_status carry, and the experimental VARIANT machinery — a variant
WAS a different fingerprint payload, so with no payload there is nothing that
varies (`scripts/v63/variant_bundle.py` and `scripts/land_fingerprints.py` are
gone, and the design that used them has no mechanism left).

Removed rather than switched off, per the ruling. Consequences a reader should
know: the compiled artifact no longer carries a `fingerprints` key at all, so a
consumer that reads one must handle its absence rather than an empty block; and
`compile_instance` no longer takes an `entity_thresholds` map, because the only
thing a threshold thresholded is gone.

A DEPRECATED OR RENAMED KEY IS A COMPILE ERROR (v6.3.4 / v6.3.5, decided
2026-09-09).
The mirror of the version gates below: `declares_v632` / `declares_v633` refuse a
key the declared version does not YET define, and `_refuse_deprecated_keys`
refuses one it no longer defines. Both are the same rule — an artifact's keys are
what its declared version says they are — and it is enforced HERE and not only in
`scripts/v63/conformance.py` because this function is reachable without going
through `scripts/land_instance.py`, and a refusal only one of the two paths makes
is a refusal that depends on which command somebody ran. The list of dead keys is
not in this module: `scripts/v63/deprecations.py` reads it from the ARCHIVED
dictionary the instance's own `bundle_schema_version` names, which is the same
source the conformance gate answers from.

NEW IN v6.3.5: the refusal covers `renamed_from:` as well as `deprecated:`.
Through v6.3.4 it read only the deprecations, so a RENAMED key passed compile and
was then dropped in silence by the fixed key list in `_relationship_block` — which
is exactly how `subject_type` and `object_type` survived four versions declared
REQUIRED, present in every landed instance, and carried into no artifact. The
rename half is floored at v6.3.5 rather than applied to the whole line on
purpose: `window_tokens` has been illegal since v6.3.3 and this compiler has
never said so, and closing that retroactively would change what an ARCHIVED
version does to instances already landed against it. The residual hole is real
and is recorded — a v6.3.3/v6.3.4 instance carrying
`window_tokens` still compiles, and validate is what catches it.

NO PACK IS INCLUDED. From schema 6.3.47 kgspin-core's list layer resolves the lists a bundle includes, and this
compiler refuses a bundle below 6.3.48, so it reads no language pack and the compiled bundle carries none. No field
in the artifact names a filesystem path.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from . import aggregation as aggregation_mod
from . import bed_manifest as bed_manifest_mod
from . import deprecations
from . import schema_floor
from . import bind as bind_mod
from . import co_member as co_member_mod
from . import seeding_floor as seeding_floor_mod
from . import ner_models as ner_models_mod
from . import cue_fold as cue_fold_mod
from . import cue_reach as cue_reach_mod
from . import embedded_master as embedded_master_mod
from . import adornments as adornments_mod
from . import list_vote as list_vote_mod
from . import rel_mass as rel_mass_mod
from . import zero_determiner as zero_determiner_mod
from . import self_reference_case as self_reference_case_mod
from . import anchor_birth as anchor_birth_mod
from . import master_ref as master_ref_mod
from . import null_prior as null_prior_mod
from . import direction as direction_mod
from . import subtype_prior as subtype_prior_mod
from . import per_type_maps as per_type_maps_mod
from . import conformance
from . import cues as cues_mod
from . import later_slots as later_slots_mod
from . import receive_evidence_families as evidence_families
from . import rel_floors as rel_floors_mod
from . import pack_list as pack_list_mod
from . import hierarchy as hierarchy_mod
from . import refs
from . import roles as roles_mod
from . import model_labels as model_labels_mod
from . import surface_policy as surface_policy_mod
from . import uri as uri_mod

#: Imported, never re-declared. See refs.ONTOLOGY_SUGARS for why.
SUGAR_FIELDS = refs.ONTOLOGY_SUGARS

#: The v6.3.2 SCALAR levers on a domain type (the entity-side levers).
#: Carried into `ontology.effective_lists[<TYPE>]`, which is the block core's
#: `NativeBundle._type_block` reads.
TYPE_LEVERS = ("span_completion", "confidence_floor")

#: The DOMAIN PROSE on a type — the semantic definitions, and the worked
#: examples beside them. Carried into `ontology.effective_lists[<TYPE>]`, the
#: same block the levers ride in and the block core's `NativeBundle._type_block`
#: reads.
#:
#: WHY THIS IS A SEPARATE TUPLE FROM `TYPE_LEVERS` and not two more entries in
#: it. A lever is TUNABLE — the tuning workflow may move it and a measurement is what
#: justifies the move. A definition is BOOTSTRAP_ONLY domain prose (schema
#: v6.3.7, `<DOMAIN_TYPE>.definition.surface`), authored and moved by
#: nobody else. Folding them into one tuple would make one `surface:` class out
#: of two, and every reader of the compiler would then have to already know
#: which of the four keys was which.
#:
#: THE DEFECT THIS CLOSES, found in kgspin-core:
#: every instance has declared `ontology.<T>.definition` for several schema hops
#: and the compiler emitted it ONLY for relationships, so no compiled artifact
#: in the archive carried a type definition and no read site in kgspin-core
#: could reach one. Core's `execution/_gliner_labels.label_plan` now takes
#: GLiNER's zero-shot labels from exactly this key and degrades to the bare type
#: names without it — "a bare `COMMERCIAL_OFFERING` is a token the model has
#: never seen, and 'a named product, service, platform or model offered by an
#: organization' is a sentence it has seen many of". The reader shipped inert;
#: this is the half that arms it.
#:
#: VERBATIM, and with the same ABSENT-STAYS-ABSENT rule the levers carry: a type
#: that declares no definition gets no key, because `definition: ""` would make
#: "the domain wrote no prose" and "the domain wrote empty prose" the same thing
#: to `label_plan`, which tests the string's truth to decide whether the type
#: contributed a label at all.
#:
#: NOT A FORMAT BUMP. `ARTIFACT_FORMAT` stayed 2 for this change: a new member of an
#: existing map, which every existing reader of that map already tolerates (core
#: reads it through `.get("definition")`), and not a new shape.
TYPE_PROSE = ("definition",)

#: The v6.3.2 BLOCKS on a relationship (the edge-side levers). Carried
#: verbatim into `relationships[<REL>]`.
REL_V632_BLOCKS = ("precision", "self_loop", "formation")

#: The v6.3.7 BLOCK on a relationship: the weighted CUE SET. Carried verbatim
#: into `relationships[<REL>]` exactly as the three above are, and kept in its
#: OWN tuple rather than appended to theirs because the two are gated on
#: different schema versions — folding `cues` into `REL_V632_BLOCKS` would emit
#: it from a 6.3.2 instance, which is the undeclared-key-travels defect the
#: version floors exist to stop.
#:
#: THE THREE NEW `formation` FLAGS NEED NO ENTRY HERE. They ride inside
#: `formation`, which is already carried verbatim, and `_assert_carried` already
#: compares that block whole.
REL_V637_BLOCKS = ("cues",)

#: The v6.3.8 BLOCK on a relationship: the per-PREDICATE admission floor. Its own
#: tuple for the reason `REL_V637_BLOCKS` is its own tuple rather than three more
#: entries in `REL_V632_BLOCKS` — the version floors differ, and folding this in
#: would emit it from a 6.3.7 instance, which is the undeclared-key-travels
#: defect every floor in this module exists to stop.
#:
#: IT SHARES A NAME WITH A TYPE LEVER AND IS NOT ONE. `TYPE_LEVERS` carries
#: `confidence_floor` into `ontology.effective_lists[<TYPE>]`; this carries a
#: DIFFERENT quantity into `relationships[<REL>]`. The type floor refuses a
#: CANDIDATE of a type, this refuses an EDGE of a predicate, and an edge between
#: two admitted candidates can still be a bad edge. Nothing here has to tell them
#: apart, because the two carries read from two different places in the instance
#: and write to two different places in the artifact — which is exactly why they
#: may share a name (see the dictionary's note, and `legacy_key_index:` for the
#: `window_tokens` collision that did not have that property).
#: `status` rides in the same tuple and is NOT a lever: it is the predicate's
#: recall DISCLOSURE (`active` | `deferred`), read by the tuning workflow, by
#: a downstream consumer's prompt mirror and by no site in kgspin-core. Carried for exactly
#: that reason — a disclosure that does not reach the artifact is a disclosure
#: only the instance's author ever sees, and the audience is downstream.
REL_V638_BLOCKS = ("confidence_floor", "status")

#:
#: WHY THEY GET THEIR OWN CHECKS when `precision` is already carried verbatim by
#: `REL_V632_BLOCKS`. Because "carried verbatim" is a property of ONE line of
#: code, and the failure this repo keeps paying for is the quiet one: a list that
#: arrives EMPTY reads downstream exactly like a lever the domain chose not to
#: fill, and an empty lexicon is the ACTS-ADMITS defect these fields exist to
#: close. A truncated list is therefore a compile problem in its own right, named
#: per lever, and not something a reader has to notice by counting tokens in a
#: 40 000-line artifact.
#:
#: They are also the reason `precision` may no longer be copied blind: a list
#: entry may be a `{ref: ...}`, and an unexpanded ref reaching the engine is a
#: sieve with nothing in it — the same class of loss `ontology.suppress` was
#: given `refs.py` expansion for in 6.3.2.
PRECISION_CONTENT_LISTS = (
    ("generic_endpoint_sieve", "generic_noun_lexicon"),
    ("licensing_cue", "inversion_cues"),
    ("citation_shape_sieve", "reject_pattern"),
)

#: The schema version at which the three lists above become legal.
V633 = (6, 3, 3)

LIST_ROOT = Path(__file__).resolve().parents[2] / "references" / "common"


#: `--require-engine <commit>`: compile only when the INSTALLED kgspin-core was installed from that full commit.
REQUIRE_ENGINE: str | None = None
#: the key of `compile_provenance` that records the installed engine on the default path
ENGINE_KEY = "engine"
#: the environment variable naming a core pin file; set, it opts this repository's compiles into the pinned path
CORE_PINS_ENV = "KGSPIN_BLUEPRINT_CORE_PINS"
#: an explicit pin file (tests set it); None reads `CORE_PINS_ENV`
PINS_FILE: Path | None = None


def _pins_file() -> Path | None:
    """The core pin file this compile reads: `PINS_FILE` when set, else the path in `CORE_PINS_ENV`, else None."""
    if PINS_FILE is not None:
        return PINS_FILE
    raw = os.environ.get(CORE_PINS_ENV, "").strip()
    return Path(raw).expanduser() if raw else None


def _repository_root() -> Path | None:
    """This repository's root when the compiler runs from a checkout of it; None in an installed package."""
    root = Path(__file__).resolve().parents[2]
    return root if (root / "pyproject.toml").is_file() and (root / "src" / "kgspin_blueprint").is_dir() else None


def _checkout_src(sha: str, checkout: str | None = None) -> Path:
    """The `src` of kgspin-core checked out at `sha`: the pin's `checkout` directory when it names one, else (in a
    repository checkout only) `kgspin-core-wt-<first 7 hex of sha>` beside this repository; refused unless that
    checkout is at `sha`. An installed package has no repository beside it, so there the pin must name `checkout`."""
    import subprocess
    if checkout:
        wt = Path(checkout).expanduser()
    else:
        repo = _repository_root()
        if repo is None:
            raise CompileError(f"the pin for kgspin-core {str(sha)[:12]} names no `checkout`, and an installed "
                               "kgspin-blueprint has no repository to look beside: name the checkout in the pin")
        wt = repo.parent / f"kgspin-core-wt-{str(sha)[:7]}"
    head = subprocess.run(["git", "-C", str(wt), "rev-parse", "HEAD"], capture_output=True, text=True)
    if head.returncode or head.stdout.strip() != sha:
        raise CompileError(f"the pinned core {str(sha)[:12]} is not checked out at {wt} "
                           f"(check out kgspin-core at that commit there, or name the checkout in the pin)")
    return wt / "src"


def _pinned_core_src(pins_file: Path) -> Path:
    """The pinned core's `src` (the pin file `pins_file`), refused unless that checkout is at the pin."""
    if not pins_file.is_file():
        raise CompileError(f"{CORE_PINS_ENV} names {pins_file}, which is not a file")
    pins = yaml.safe_load(pins_file.read_text(encoding="utf-8")) or []
    # the build pin: an entry marked `for` pins kgspin-core for something else (a test), not for this compile
    pin = next((x for x in pins if x.get("repo") == "kgspin-core" and "for" not in x), None)
    if pin is None:
        raise CompileError(f"schema >= 6.3.47 needs core's list layer: no kgspin-core pin in {pins_file}")
    return _checkout_src(pin["sha"], pin.get("checkout"))


def _installed_commit() -> str | None:
    """The commit the installed kgspin-core was installed from, as its `direct_url.json` records it (an install from a
    git URL writes it), or None when the install recorded none or kgspin-core is not installed."""
    from importlib import metadata
    try:
        raw = metadata.distribution("kgspin-core").read_text("direct_url.json")
    except metadata.PackageNotFoundError:
        return None
    commit = (json.loads(raw or "{}").get("vcs_info") or {}).get("commit_id")
    return str(commit) if commit else None


def _require_installed(sha: str) -> None:
    """`--require-engine <commit>`: refused unless the installed kgspin-core records exactly that full commit."""
    want = str(sha).strip().lower()
    have = _installed_commit()
    if have is None:
        raise CompileError(f"--require-engine {want[:12]}: the installed kgspin-core records no commit; install it "
                           f"from its git repository at that commit (pip install "
                           f"\"kgspin-core @ git+https://github.com/kgspin/kgspin-core.git@{want}\")")
    if have.lower() != want:
        raise CompileError(f"--require-engine {want[:12]}: the installed kgspin-core is at {have[:12]}, "
                           f"not {want[:12]}")


def _engine_src() -> Path | None:
    """Where core's list layer is imported from. The engine pin does not block a compile by default.

    A REQUIRED COMMIT, `--require-engine <commit>`: the INSTALLED kgspin-core, refused unless its install recorded
    exactly that commit; it is then used and stamped as on the default path.
    PINNED: a pin file named by the environment variable `KGSPIN_BLUEPRINT_CORE_PINS` (setting it is the opt-in): a
    YAML list whose kgspin-core entry without a `for` key gives `sha` and, optionally, `checkout`; that checkout's
    `src`, refused when the file, the entry or the checkout at that commit is absent.
    DEFAULT, with neither: None, the installed kgspin-core, recorded by `_engine_stamp` as provenance."""
    if REQUIRE_ENGINE is not None:
        _require_installed(REQUIRE_ENGINE)
        return None
    pins_file = _pins_file()
    if pins_file is not None:
        return _pinned_core_src(pins_file)
    return None


def _engine_stamp() -> dict:
    """The installed kgspin-core as provenance: its version, and its commit when the install recorded one (an install
    from a git URL writes it to the distribution's `direct_url.json`). Never a refusal."""
    import kgspin_core
    from importlib import metadata
    stamp: dict = {"package": "kgspin-core", "version": getattr(kgspin_core, "__version__", None)}
    try:
        dist = metadata.distribution("kgspin-core")
        stamp["version"] = stamp["version"] or dist.version
        commit = ((json.loads(dist.read_text("direct_url.json") or "{}").get("vcs_info") or {}).get("commit_id"))
        if commit:
            stamp["commit"] = commit
    except metadata.PackageNotFoundError:
        pass
    return stamp


def _import_engine() -> Path | None:
    """Put the required engine checkout first on the import path, or leave the installed one; return the source."""
    import sys as _sys
    src = _engine_src()
    if src is not None and str(src) not in _sys.path:
        _sys.path.insert(0, str(src))
    return src


def _list_field_types(version: str, inc):
    """The schema's field table for core's resolver, read from the ARCHIVED dictionary the instance declares: every
    `vocabulary.<field>` and `ner_models.dependency_roles`, each with its `entry_type`, `map_keys`, `map_entry_type`
    and `provenance_keys`. Schema data, not compile logic."""
    d = yaml.safe_load((Path(__file__).resolve().parents[2] / "references" / "schemas" / f"v{version}.yaml")
                       .read_text(encoding="utf-8"))
    nodes = {f"vocabulary.{k}": n for k, n in (d.get("vocabulary") or {}).items()
             if isinstance(n, dict) and "entry_type" in n}
    dep = (d.get("ner_models") or {}).get("dependency_roles")
    if isinstance(dep, dict) and "entry_type" in dep:
        nodes["ner_models.dependency_roles"] = dep
    out = {}
    for name, n in nodes.items():
        kind = n["entry_type"]
        if kind == "map":
            out[name] = inc.FieldType.map_of(tuple(n["map_keys"]), inc.EntryKind(n["map_entry_type"]))
        elif kind == "legal_form":
            out[name] = inc.FieldType.legal_form(n.get("provenance_keys") or ())
        else:
            out[name] = inc.FieldType(inc.EntryKind(kind))
    return out


def _cue_refs_as_compiled(node, source: dict):
    """At schema >= 6.3.47 a cue entry's `{ref: <file>@<X.Y.Z>#<list>}` is written by core's list layer as the
    compiled reference (`kgspin_core.compile.list_layer.compiled_ref`); the carry check compares that form. Below
    6.3.47, the node unchanged."""
    _import_engine()
    from kgspin_core.compile.list_layer import compiled_ref

    def walk(n):
        if isinstance(n, dict):
            return {k: (compiled_ref(v.split("#", 1)[1]) if k == "ref" and isinstance(v, str) and "#" in v
                        else walk(v)) for k, v in n.items()}
        if isinstance(n, list):
            return [walk(v) for v in n]
        return n
    return walk(node)


def _without_list_carriers(node, source: dict):
    """At schema >= 6.3.47 core's list layer writes `<list>__origins` / `<list>__removed` beside every list it builds
    (kgspin-core 125785c5): they are the list layer's record, not a declared block's content, so the carry
    check sets them aside on the ARTIFACT side (a carrier key whose own `<list>` key is a list beside it). Below 6.3.47,
    the node unchanged."""

    def walk(n):
        if isinstance(n, dict):
            return {k: walk(v) for k, v in n.items()
                    if not (isinstance(k, str) and k.endswith(("__origins", "__removed"))
                            and isinstance(n.get(k.rsplit("__", 1)[0]), list))}
        if isinstance(n, list):
            return [walk(v) for v in n]
        return n
    return walk(node)


def _core_list_layer(doc: dict, artifact: dict) -> dict:
    """THE ONE CALL: core adds the list layer to the non-list artifact and returns the compiled bundle.
    On the default path (no engine required) the installed engine is stamped into `compile_provenance.engine`; the
    strict path writes nothing new, so a pinned compile is byte for byte what it was."""
    src = _import_engine()
    from kgspin_core.compile import includes as inc
    from kgspin_core.compile import list_layer
    try:
        compiled = list_layer.build_list_layer(doc, artifact, root=LIST_ROOT,
                                               field_types=_list_field_types(_declared_version(doc), inc),
                                               cross_checks=inc.CrossChecks())
    except (list_layer.ListLayerRefused, inc.IncludeRefused) as exc:
        raise CompileError(f"core's list layer refused this bundle: {exc}") from exc
    if src is None:
        compiled["compile_provenance"][ENGINE_KEY] = _engine_stamp()
    return compiled


#: The schema version at which `relationships.<REL>.cues`, the multi-role
#: `anchors[].use` LIST and the three STRUCTURAL `formation` flags become legal.
#: The same forwards rule as every floor above it: below this, each is an
#: undeclared key or an undeclared shape, and neither must travel into an
#: artifact whose version cannot explain it. Nothing here names a TOKEN, a WEIGHT
#: or a ROLE — see `scripts/v63/cues.py`, `scripts/v63/roles.py` and the
#: dictionary's own `role_contract:` header.
V637 = (6, 3, 7)

#: The schema version at which `relationships.<REL>.confidence_floor` and the
#: `{ref, weight}` cue record become legal, at which `anchors[].trigger` and
#: `anchors[].assert.definitive` become ILLEGAL, and at which an instance that
#: omits ANY evidence family in core's receipt is REFUSED. Nothing here names a
#: family, a role or a slot: the roster is
#: `references/contracts/core-evidence-families.json`, the retractions are the
#: dictionary's `role_contract.retracted:` and `legacy_key_index.deprecated:`,
#: and the `ref` spelling is asked of the dictionary rather than of this floor
#: (`cues.ref_declared_for`).
V638 = (6, 3, 8)

#: The schema version at which `relationships.<REL>.confidence_floor` may be a
#: MAP keyed by the rel-evidence SOURCE that formed the edge, as well as the
#: scalar it has been since v6.3.8. The same forwards rule as every
#: floor above it, in both directions: below this a MAP is an undeclared SHAPE
#: and must not travel into an artifact whose version cannot explain it, and at
#: or above it a map's cell names are checked against core's roster. Nothing here
#: names a SOURCE: the roster is
#: `references/contracts/core-evidence-families.json` -> `relationship_sources`,
#: and the shape rule is `scripts/v63/rel_floors.check_floor`.
V639 = (6, 3, 9)
#: "core reads the COMPILED artifact only"). VERSION-GATED like every carry on this line, so
#: no artifact compiled from an instance below 6.3.18 moves by a byte. A new MEMBER of the
#: existing `linguistic_pack` map, gated by `bundle_schema_version`, so `ARTIFACT_FORMAT` does
#: not move — the v6.3.2 reasoning below, applied again.
V6319 = (6, 3, 19)
#: The v6.3.19 predicate block, carried verbatim when declared (see `V6319`).
REL_V6319_BLOCKS = ("seats",)
#: SCHEMA v6.3.22 — the BOOTSTRAP_ONLY PROMPT-CONTENT slots (2026-09-27: "no prompts should be
#: hard coded for domain or genres period").
#: A consumer's prompt (the demo application's Q&A and auditors, the morphology reviewer) takes its
#: domain content from the COMPILED artifact of record, so the compiler carries each slot VERBATIM,
#: only when declared and only for an instance at 6.3.22 or above (below it `_refuse_later_slots`
#: has already refused the key), so every landed instance compiles to the bytes it compiled to
#: before. `identity.analyst_persona` needs no line here: `identity` is carried whole. The type
#: examples ride in `ontology.effective_lists.<TYPE>` beside the type definition, the predicate
#: examples in `relationships.<REL>` beside the predicate definition, the question set as the
#: top-level `scenarios` block. kgspin-core reads none of them and its loader ignores what it does
#: not read, so this is not a `compiled_shape` row; new members of existing maps and an optional
#: top-level key (the `gliner_label_aliases` precedent): `ARTIFACT_FORMAT` does not move.
TYPE_V6322_EXAMPLES = ("positive_examples", "negative_examples")
REL_V6322_EXAMPLES = ("positive_examples", "negative_examples")
SCENARIOS_SLOT = "scenarios"
#: `surface_policy` is a per-type scalar and rides in
#: `ontology.effective_lists.<TYPE>` beside `span_completion`; `compound_formation` is the
#: top-level block, carried verbatim (compiled_shape v4 row, `core_status: pending`). Both only
#: when declared and only at >= 6.3.24 (below it `_refuse_later_slots` has already refused the
#: key), so every landed instance compiles to the bytes it compiled to before. A new member of an
#: existing map and an optional top-level key (the `gliner_label_aliases` precedent):
#: `ARTIFACT_FORMAT` does not move.
TYPE_V6324_POLICY = (surface_policy_mod.SLOT,)
COMPOUND_FORMATION_SLOT = surface_policy_mod.FORMATION_SLOT
#: SCHEMA v6.3.25 — the model labels (the fields core's feature wire-up reads).
#: The type's `model_label` rides in
#: `ontology.effective_lists.<TYPE>` beside `definition`; the predicate's in `relationships.<REL>`
#: beside its definition; `gliner_label_mode` is a top-level scalar. All three only when declared
#: and only at >= 6.3.25 (below it `_refuse_later_slots` has already refused the key), so every
#: landed instance compiles to the bytes it compiled to before. `ARTIFACT_FORMAT` does not move.
TYPE_V6325_LABEL = (model_labels_mod.SLOT,)
REL_V6325_LABEL = (model_labels_mod.SLOT,)
GLINER_LABEL_MODE_SLOT = model_labels_mod.MODE_SLOT
#: SCHEMA v6.3.28 — the per-seat seat-prior seeding floor and the reading-order first seat
#: (2026-10-13). Both ride in
#: `relationships.<REL>`, verbatim, only when declared and only at >= 6.3.28 (below it
#: `_refuse_later_slots` has already refused the key). `formation.subject_typing_by_role` needs no entry:
#: it rides inside `formation`, already carried verbatim and compared whole by `_assert_carried`.
#: `ARTIFACT_FORMAT` does not move.
REL_V6328_BLOCKS = (seeding_floor_mod.FLOOR, seeding_floor_mod.FIRST_SEAT)
#: SCHEMA v6.3.29 — declared, pinned NER models (2026-10-21).
#: `ner_models` is REQUIRED at >= 6.3.29 and carried RESOLVED as a top-level key (compiled_shape v6 row,
#: `core_status: pending`): each model record gains the registry's label set, licence and notice, the block
#: gains `by_genre` and a `digest` (`scripts/v63/ner_models.py::effective`). The two OTHER mechanisms ride in
#: `ontology.effective_lists.<TYPE>` beside `definition`. Below 6.3.29 `_refuse_later_slots` has already
#: refused the key, so every landed instance compiles to the bytes it compiled to before. A new top-level key,
#: version-gated (the `gliner_label_mode` precedent): `ARTIFACT_FORMAT` does not move.
NER_MODELS_SLOT = ner_models_mod.SLOT
TYPE_V6329_TYPING = (ner_models_mod.AGENTIC_ONLY, ner_models_mod.STRUCTURED_FIELDS)
#: SCHEMA v6.3.30 — the per-predicate cue fold (2026-10-27).
#: Rides in `relationships.<REL>`, verbatim, only when declared and only at >= 6.3.30 (below it
#: `_refuse_later_slots` has already refused the key). Absent means exact only, so nothing is written for
#: a predicate that declares none. `ARTIFACT_FORMAT` does not move.
REL_V6330_BLOCKS = (cue_fold_mod.SLOT,)
REL_V6331_BLOCKS = (embedded_master_mod.SLOT, embedded_master_mod.GENRE_SLOT)
TYPE_V6331_MASTER = (embedded_master_mod.MASTER_SLOT,)
EMBEDDED_MASTER_FACTORS_SLOT = embedded_master_mod.FACTORS_SLOT
#: SCHEMA v6.3.42 — the list expected-type vote's bundle-level levers.
#: A top-level key (compiled_shape v9 row `list_vote`, `core_status: pending`),
#: carried verbatim when declared and FILLED at the dictionary's `bootstrap:` when omitted, only at >= 6.3.42 —
#: below it `_refuse_later_slots` refuses the key and nothing is filled, so every landed instance compiles to the
#: bytes it compiled to before.
LIST_VOTE_SLOT = list_vote_mod.SLOT
#: `compile_provenance.master_snapshots`, one entry per declaring type, written only at >= 6.3.32 and only
#: when a type declares master data, so every landed artifact keeps its bytes. `@current` is resolved here,
#: and a landed artifact reproduces under the hash it recorded (`scripts/v63/master_ref.py`).
#: `identity_resolution.null_prior` and `.null_prior_by_genre`). Both ride inside the verbatim
#: `identity_resolution` carry (6.3.19), ONLY at >= 6.3.33 (below it `_refuse_later_slots` refuses them by name)
#: and ONLY WHEN SOMETHING IS ARMED: absent and `arm: off` are one state and compile to one set of bytes
#: (`scripts/v63/null_prior.py::carried`). compiled_shape v8 row `identity_resolution.null_prior`, pending.
REL_V6335_BLOCKS = (rel_mass_mod.SLOT,)
REL_V6345_BLOCKS = ("seat_choice", "contradictors")
RELATIONSHIP_DEFAULTS_SLOT = "relationship_defaults"
#: SCHEMA v6.3.48 (amended in place, additive and optional) — the relation model's declaration (backend, model,
#: revision set once; entity_threshold, relation_threshold, labels_per_pair tunable), carried VERBATIM, every leaf as
#: written (a plain value or a `{value, lineage}` cell), only when declared and only at >= 6.3.48: every landed bundle
#: keeps its bytes. kgspin-core's NativeBundle reads it from the compiled bundle when present.
RELATION_MODEL_SLOT = "relation_model"
#: THE TOP-LEVEL SECTIONS A 6.3.48+ INSTANCE MAY DECLARE THAT DO NOT REACH THE BUNDLE, each with its reason (the
#: fixed-key-list lesson: a block the emit list does not name is dropped silently, so every section either reaches the
#: artifact or is named here; `_section_carry_problems` refuses anything else at compile).
NOT_CARRIED_SECTIONS: dict[str, str] = {
    "vocabulary": "bundle includes: resolved by core's list layer into the artifact's `list_fields` (the record at "
                  "`compile_provenance.list_fields`); the source block is not emitted",
    "include": "bundle includes: resolved at compile into `list_fields`, recorded at `compile_provenance.list_fields`; a "
               "run never opens an included file",
    "agentic": "not carried, a known gap (recorded in the dictionary's `agentic` node): core's fallback applies",
}

#: The v6.3.2 TYPE-LESS veto list, at `ontology.suppress` in the
#: instance and at `ontology.suppress` in the artifact. It is a sugar, so its
#: refs are resolved here like every other entry list — a suppress entry that
#: reached the engine as an unexpanded `{ref: ...}` would suppress nothing and
#: say nothing.
ONTOLOGY_LEVEL_SUGARS = refs.ONTOLOGY_LEVEL_SUGARS

#:
#: THE RULE: any future change to the artifact's KEYS, OR THE SHAPE OF A VALUE,
#: increments this.
#:
#: THE RULE'S TEXT WAS AMENDED 2026-09-12.
#: It read "any future change to the artifact's
#: KEYS increments this", and that letter had been applied twice before —
#: correctly, for members added to an existing map (pack block, v6.3.8's
#: `seat_prior`) — but schema v6.3.9 found the case the letter does not cover:
#: `relationships[<REL>].confidence_floor` adds and removes NO key, and changes
#: its value from a NUMBER to a MAP keyed by rel-evidence source. The rule's
#: REASON is consumer breakage, and a consumer comparing that value to a float
#: breaks on a dict exactly as hard as on a missing key. So the reason governs and
#: the text now says so.
#:
#: 3 — schema v6.3.9's per-source relationship floor. The FIRST increment on this
#:     line, and the first change of a VALUE'S SHAPE rather than of the key set.
#:     Every artifact compiled from a v6.3.9-or-later instance carries 3; every
#:     artifact frozen before it keeps 2 and is judged against the format IT pins,
#: never against this constant (the shape, already applied to pack
#:     releases — a requirement written later must not be applied to a record that
#:     could not have known about it). `tests/test_artifact_format_per_pin.py` is
#:     the gate that holds both halves.
ARTIFACT_FORMAT = 3

#: The format an artifact BELOW the v6.3.9 bump pins. History, not a default:
#: every artifact on the shelf was compiled as 2 and stays 2.
ARTIFACT_FORMAT_FROZEN = 2


def artifact_format_for(doc: dict) -> int:
    """The format THIS instance's artifact carries — keyed on its schema version.

    THE CONSTANT IS NOT STAMPED UNCONDITIONALLY, and the reason is a hazard the
    gate caught rather than one anybody predicted. `ARTIFACT_FORMAT` moved 2 -> 3
    for schema v6.3.9's map-valued `confidence_floor`; a
    compiler that stamped the constant on everything would then re-format all
    SIXTEEN frozen artifacts the next time anybody recompiled one — telling a
    consumer that a v6.3.1 artifact's floor might be a map when v6.3.1 could not
    express one. The format describes THE BYTES, so it follows the instance that
    produced them.

    This is the retroactive-requirement rule in its usual direction: a requirement written later
    must not be applied to a record that could not have known about it. The same
    rule governs the frozen schema archives.

    `tests/test_artifact_format_per_pin.py` holds both arms — that a v6.3.9
    instance compiles to 3, and that a pre-v6.3.9 one still compiles to 2.
    """
    if pack_list_mod.uses_pack_list(_declared_version(doc)):
        return pack_list_mod.ARTIFACT_FORMAT_V4
    return (ARTIFACT_FORMAT
            if _version_tuple(_declared_version(doc)) >= V639
            else ARTIFACT_FORMAT_FROZEN)


#: WHY ADDING A BLOCK DID NOT INCREMENT `ARTIFACT_FORMAT`, recorded
#: because the note this replaces said in as many words that it would: "adding a
#: block here changes what core sees, so it changes ARTIFACT_FORMAT."
#:
#: That sentence conflates the two discriminators the v6.3.2 note below is at
#: pains to separate. The FORMAT answers "can this engine PARSE the envelope",
#: and the envelope is unchanged: same top-level keys, same `linguistic_pack`
#: keys, same pack-include contract, same digest formulae. What changed is a
#: MEMBER of an existing map — and the artifact already discriminates that,
#: twice and by construction: `linguistic_pack.included` names the blocks
#: carried and `vocabulary_digest` is minted over them. Core reads a block
#: through `pack_vocabulary(name)`, which returns `[]` for one the artifact does
#: not carry and makes the sieve report `no_op` NAMING it. So a consumer can
#: already tell a format-2 artifact with `function_words` from one without,
#: without being told the envelope moved.

#: WHY SCHEMA v6.3.2 DID NOT INCREMENT `ARTIFACT_FORMAT`, recorded because the
#: constant's own rule above says any change to the artifact's keys does.
#:
#: The v6.3.2 keys are gated by `identity.bundle_schema_version`, not by the
#: format: core's `NativeBundle.schema_version` says so in as many words — "that
#: is what says whether the v6.3.2 blocks can be present at all" — and its load
#: gate is `artifact_format >= 2`. The format version answers "can this engine
#: PARSE the envelope", and the envelope did not change: same top-level keys,
#: same pack-include contract, same digest formulae. The schema version answers
#: "which fields may appear inside it", and that is the one that moved.
#: an increment here would have told every consumer the envelope changed when it
#: had not, and `MIN_ARTIFACT_FORMAT` would have accepted it anyway.



#: The schema version at which the v6.3.2 blocks become legal in an instance and
#: therefore emittable in an artifact.
V632 = (6, 3, 2)


def _version_tuple(raw: object) -> tuple[int, ...]:
    return schema_floor.version_tuple(raw)


def declares_v632(doc: dict) -> bool:
    """Does this instance declare schema v6.3.2 or later?

    THE GATE ON THE NEW KEYS, and it is the version-floor rule applied forwards. An
    undeclared key must not travel: emitting `ontology.suppress` into an
    artifact compiled from a v6.3.1 instance would put a key in the artifact
    that the version it declares does not define, which is exactly what this
    compile refuses to do with `entity_constraints`. It would also break the
    byte-reproduction of the artifact of record, which is the property that
    makes a compiled diff mean anything.

    So the ENVELOPE is keyed on the schema version, the same discriminator core
    uses (`NativeBundle.schema_version`: "that is what says whether the v6.3.2
    blocks can be present at all").
    """
    identity = doc.get("identity") or {}
    declared = identity.get("bundle_schema_version") or doc.get("bundle_schema_version")
    return _version_tuple(declared) >= V632


def declares_v633(doc: dict) -> bool:
    """Does this instance declare schema v6.3.3 or later?

    The same forwards version-floor rule as `declares_v632`, one version on: the three
    lever CONTENT lists are legal from 6.3.3, so a 6.3.2 instance that carries
    one is refused rather than compiled into an artifact whose declared version
    does not define the key.
    """
    identity = doc.get("identity") or {}
    declared = identity.get("bundle_schema_version") or doc.get("bundle_schema_version")
    return _version_tuple(declared) >= V633


class CompileError(ValueError):
    """A compile that cannot proceed. Named, with the rule that stopped it."""


#: `compile_instance(amendment_predecessor=...)` default: diff against the instance's own
#: content at git HEAD, as `python -m scripts.v63.surface` does (2026-08-31: landed = committed).
LANDED_PREDECESSOR = object()


def _refuse_wrong_mechanism(doc: dict, instance_path, predecessor, *,
                            scratch_arm: bool = False) -> dict:
    """THE TUNING-MODE COP AT COMPILE (schema v6.3.23).

    The same verdict `scripts/land_instance.py` reaches at validate, from the same reader
    (`scripts/v63/surface.py`), with the same refusal text — a mode one gate honours and the
    other does not would make "was this moved by the right mechanism" depend on which command
    ran. Keyed on the instance's OWN archived dictionary: a version that declares no
    `tuning_mode_contract:` (everything before 6.3.23) is never judged here, so every landed
    artifact compiles exactly as it did. The predecessor is, in order: the one the caller
    names (`--against`); the instance's own content at HEAD (a landed record recompiled);
    its LINEAGE predecessor (`surface.lineage_predecessor`). Only a NEW
    domain with no landed instance is a first landing, and the verdict says so.

    A SCRATCH ARM IS A MEASUREMENT, NOT A LANDING (an amendment to the tuning-mode
    design). With `scratch_arm` (a compile with
    `--arm-of`) the cop still RUNS, but the three refusals that guard a calibrated or policy
    VALUE becoming the record — `needs_calibration`, `needs_sensitivity`, `unmeasured` — are
    returned as findings instead of raised; the caller stamps them on the artifact as
    `compile_provenance.tuning_mode_findings`, beside `arm_of`, which `land_compiled.py`
    refuses. Every other refusal (a non-TUNABLE move, a local list under a mechanism stamp) is
    raised for an arm exactly as for a landing. Returns `{}` when there is nothing to record —
    always, without `scratch_arm` — so an artifact the cop did not fire on keeps its bytes.

    A LEAF BORN OR REMOVED IS A MEASUREMENT TOO. The
    cop's narrowing (i) — a calibrated/policy leaf appearing at or returning to its declared
    default, or born/removed on a slot with no default (`bootstrap_born`) — is what an `ABSENT`
    or `PLUS-ONE` list arm makes, and it is no more a landing than a moved value. For an arm it
    is recorded as `born_or_removed` instead of raised; a fresh `bootstrap_edit`, which covers
    it on a landing, covers it here too and leaves nothing to record.
    """
    archive = deprecations.archive_for(_declared_version(doc))
    if not archive.is_file():
        return {}
    from . import dictionary as dictionary_mod
    from . import surface as surface_mod
    root = dictionary_mod.load(archive)
    if not surface_mod.declares_tuning_modes(root):
        return {}
    if predecessor is LANDED_PREDECESSOR:
        before, where = surface_mod.landed_predecessor(instance_path)
        if before is None:
            try:
                before, where = surface_mod.lineage_predecessor(doc)
            except surface_mod.LineageError as exc:
                raise CompileError(str(exc)) from exc
    else:
        before, where = predecessor
    verdict = surface_mod.check_amendment(before, doc, root, predecessor=where)
    if verdict.ok:
        return {}
    if not scratch_arm:
        raise CompileError(verdict.refusal())
    residual = dataclasses.replace(verdict, needs_calibration=[], needs_sensitivity=[],
                                   unmeasured=[], bootstrap_born=[])
    if not residual.ok:
        raise CompileError(residual.refusal())
    return _scratch_arm_findings(verdict, before, doc)


def _scratch_arm_findings(verdict, before: dict, after: dict) -> dict:
    """The leaves a scratch arm moved that a LANDING would have needed a stamp for, as data.

    Keyed by the refusal each would have drawn; each list sorted by leaf, so the stamp is a
    function of what the arm moved and of nothing else (no predecessor path, no wording).
    A born/removed leaf says which it was: `appeared` (absent from the predecessor),
    `vanished` (absent from the arm), or `to_default` (on both sides, moved to its default).
    """
    from . import migration
    findings: dict = {}
    for key, entries in (("needs_calibration", verdict.needs_calibration),
                         ("needs_sensitivity", verdict.needs_sensitivity)):
        if entries:
            findings[key] = sorted(({"leaf": f.leaf, "slot": f.slot, "tuning_mode": f.mode}
                                    for f in entries), key=lambda e: e["leaf"])
    if verdict.unmeasured:
        findings["unmeasured"] = sorted(({"leaf": leaf, "lineage": lineage}
                                         for leaf, lineage in verdict.unmeasured),
                                        key=lambda e: e["leaf"])
    if verdict.bootstrap_born and not verdict.fresh_stamp:
        was = set(migration.changed_leaves({}, before))
        now = set(migration.changed_leaves({}, after))
        findings["born_or_removed"] = sorted(
            ({"leaf": f.leaf, "slot": f.slot, "tuning_mode": f.mode,
              "change": ("vanished" if f.leaf not in now else
                         "appeared" if f.leaf not in was else "to_default")}
             for f in verdict.bootstrap_born), key=lambda e: e["leaf"])
    return findings


def _refuse_older_schema(doc: dict) -> None:
    """compile.schema_version.older / .invalid: a bundle below 6.3.48, or with no valid version, is refused first."""
    refused = schema_floor.problem(doc)
    if refused:
        raise CompileError(f"compile.{refused[0]}: {refused[1]}")


def _declared_version(doc: dict) -> str:
    return schema_floor.declared_version(doc)


def _deprecated_sites(doc: dict, entries: list) -> list[tuple[str, object]]:
    """Every place this instance carries a key its own version has retired.

    `entries` are `Deprecation` and/or `Rename` records — the two carry the same
    three things the walk needs (`key`, `applies_at`, `loud_failure`), so one
    walker refuses both and the two answers cannot drift apart.
    """
    hits: list[tuple[str, object]] = []

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                where = path + (str(key),)
                entry = next((e for e in entries if str(key) == e.key
                              and e.applies_at("/" + "/".join(where))), None)
                if entry is not None:
                    hits.append((".".join(where), entry))
                    continue
                walk(value, where)
        elif isinstance(node, list):
            for i, value in enumerate(node):
                walk(value, path + (str(i),))

    walk(doc, ())
    return hits


def _refuse_deprecated_keys(doc: dict, *, archive_dir=None) -> None:
    """A key its own schema version has RETIRED is a compile error.

    The mirror of `declares_v632` / `declares_v633`. Those refuse a key the
    declared version does not YET define; this refuses one it no longer defines.
    Both are the same rule — the artifact's keys are what its declared version
    says they are — and both are enforced at compile and not only at the gate,
    because `compile_instance` is reachable without going through
    `land_instance.py` and a refusal only one of the two paths makes is a refusal
    that depends on which command somebody ran.

    THE LIST IS NOT HERE. `scripts/v63/deprecations.py` reads it from the ARCHIVED
    dictionary the instance's own `bundle_schema_version` names, which is the same
    source `Conformance` answers from. A copy in this module would be a second
    opinion about which keys are dead, and the first time the two disagreed the
    artifact would be the one that won.
    """
    version = _declared_version(doc)
    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    entries = list(deprecations.for_version(version, **kwargs))
    entries += deprecations.renames_for_version(version, **kwargs)
    if not entries:
        return
    hits = _deprecated_sites(doc, entries)
    if not hits:
        return
    detail = "\n  ".join(f"{where}: {entry.loud_failure}" for where, entry in hits)
    raise CompileError(
        f"this instance declares bundle_schema_version {version!r} and carries "
        f"{len(hits)} RETIRED key(s). A deprecated or renamed key is a gate error, "
        f"like an issued-only key that was hand-written:\n  {detail}")


def _refuse_bad_bind(doc: dict, *, archive_dir=None) -> None:
    """A `bind` block the instance's own schema version cannot honour.

    THREE REFUSALS, one walk:

      * a `bind` on an instance BELOW v6.3.6 — an undeclared key travelling into
        an artifact whose declared version does not define it (the version-floor rule forwards,
        the mirror of `declares_v632` / `declares_v633`);
      * a `bind` on a TYPE anchor — a type anchor forms no edge, so it has no
        seats and the block would do nothing;
      * an UNKNOWN KIND on either seat, refused BY NAME with the legal set for
        that seat.

    THE VOCABULARY IS NOT HERE. `scripts/v63/bind.py` reads it from the ARCHIVED
    dictionary the instance's own `bundle_schema_version` names — the same source
    `Conformance` answers from, for the same reason the deprecation list is read
    rather than restated: a copy in this module would be a second opinion about
    which kinds exist, and the first time the two disagreed the artifact would be
    the one that won.

    WHY AT COMPILE AND NOT ONLY AT THE GATE. `compile_instance` is reachable
    without going through `land_instance.py`, and a refusal only one of the two
    paths makes is a refusal that depends on which command somebody ran. Exactly
    the argument `_refuse_deprecated_keys` records.

    `role_types: true` with no object binding is a WARNING and is therefore NOT
    refused here — it is surfaced by the caller onto `CompileResult.warnings`, so
    it reaches a reader without stopping a legitimate ordering of two edits.
    """
    version = _declared_version(doc)
    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    contract = bind_mod.contract_for(version, **kwargs)
    declared = contract.declares()
    hits: list[tuple[str, str]] = []
    for where, entry in _anchor_entries(doc):
        for problem in bind_mod.check_entry_at(where, entry, contract,
                                               declared=declared):
            if problem.level == bind_mod.ERROR:
                hits.append((where, problem.message))
    # The cross-ENTRY rule, which no per-entry walk can see: one token declared
    # twice with different binds. Refused at load by kgspin-core; refused here so
    # the bytes are never produced.
    if declared:
        for problem in bind_mod.duplicate_token_conflicts(doc):
            hits.append(("relationships", problem.message))
    if not hits:
        return
    detail = "\n  ".join(f"{where}: {message}" for where, message in hits)
    raise CompileError(
        f"this instance declares bundle_schema_version {version!r} and carries "
        f"{len(hits)} unusable `bind` declaration(s). A binding constraint the "
        f"engine cannot act on matches nothing, and a constraint that matches "
        f"nothing reads downstream exactly like a constraint nobody wrote:\n  "
        f"{detail}")


def _refuse_later_slots(doc: dict, *, archive_dir=None) -> None:
    """A slot or evidence family a LATER schema version declares (schema v6.3.13).

    Two defects this closes, both silent until now: `compile_v63` builds the
    artifact from a fixed key list, so a top-level block the instance's version
    does not declare (`gliner_label_aliases` below 6.3.13) was DROPPED without a
    word; and an evidence family its version does not declare (`sibling` below
    6.3.13) was CARRIED, delivering a weight the version cannot explain.

    The refusal leads with the structured key, `validator.<slot>.undeclared` /
    `validator.evidence_weights.<family>.undeclared`, and `declared_since` is read
    from the archives by `scripts/v63/later_slots.py` — the same reader
    `Conformance` answers from, so the two gates owe the author one answer.
    """
    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    hits = later_slots_mod.undeclared(doc, **kwargs)
    if not hits:
        return
    detail = "\n  ".join(f"{where}: {message}" for where, message in hits)
    raise CompileError(
        f"this instance declares bundle_schema_version {_declared_version(doc)!r} and "
        f"writes {len(hits)} slot(s) or evidence famil(ies) only a later schema "
        f"version declares:\n  {detail}")


def _refuse_bad_aliases(doc: dict) -> None:
    """`gliner_label_aliases` (schema v6.3.13) that kgspin-core would refuse at load.

    Core raises at plan construction on a key that is not a declared type, an
    empty list or label, one label claimed by two types, or a label spelling
    another type's id (`execution/gliner_label_aliases.py`, f148f29). Refused
    HERE so no artifact exists that core cannot load. The rules are
    `later_slots.alias_problems`, which `Conformance` also reads.
    """
    problems = later_slots_mod.alias_problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} unusable `gliner_label_aliases` "
            "declaration(s); kgspin-core refuses each of these at load:\n  "
            + "\n  ".join(problems))


def _refuse_bad_kv_templates(doc: dict) -> None:
    """`sections.<name>.key_value_templates` (schema v6.3.14) that kgspin-core's
    parser (`execution/metadata_kv_blocks.build_kv_template_index`) would SKIP.
    Core logs and skips; an artifact carrying one reads as a declared template
    that never fires. The rules are `later_slots.kv_template_problems`, which
    `Conformance` also reads."""
    problems = later_slots_mod.kv_template_problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} unusable `key_value_templates` "
            "record(s); kgspin-core's parser skips each of these:\n  "
            + "\n  ".join(problems))


def _refuse_bad_surface_policy(doc: dict, *, archive_dir=None) -> None:
    """Schema v6.3.24's `surface_policy` and `compound_formation` that the schema refuses.

    An unknown policy value, a malformed formation block, a formation naming a predicate the
    instance does not declare, and `enabled: true` with no predicate. The rules are
    `surface_policy.problems` — the value shapes read from the instance's OWN archived
    dictionary, the document-level half shared with `Conformance` — so both gates refuse
    with one text.
    """
    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    problems = surface_policy_mod.problems(doc, **kwargs)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused `surface_policy` / "
            "`compound_formation` declaration(s) (schema v6.3.24):\n  " + "\n  ".join(problems))


def _refuse_bad_model_labels(doc: dict) -> None:
    """Schema v6.3.25's model labels that the schema refuses.

    `plain_set` with a type lacking a label, a partial set of predicate labels, a label that is
    not plain language, a shared label, a type label spelling another type's id, and
    `gliner_label_aliases` beside `plain_set`. The rules are `model_labels.problems` — shared
    with `Conformance` — so both gates refuse with one text.
    """
    problems = model_labels_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused `model_label` / `gliner_label_mode` "
            "declaration(s) (schema v6.3.25):\n  " + "\n  ".join(problems))


def _refuse_bad_co_member(doc: dict) -> None:
    """Schema v6.3.26's `co_member_pairs` cells, and the retired co-member invariant, that compile refuses.

    A cell map that is not a map, keyed by a name that is not a declared domain type, or valued
    outside `cross | refuse` — each refused by kgspin-core at load. Below 6.3.26, a
    `co_member_invariant` other than `refuse` (refused, citing core's co-member decision; `refuse` itself compiles
    to no key, `_compiled_formation`). The rules are `scripts/v63/co_member.py`, which
    `Conformance` also reads, so both gates refuse with one text.
    """
    problems = co_member_mod.problems(doc) + co_member_mod.invariant_problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused co-member declaration(s) (schema "
            "v6.3.26 `co_member_pairs`, or the retired `co_member_invariant` below it; "
            "core decides co-member pairs at the collapse):\n  " + "\n  ".join(problems))


def _refuse_bad_seeding_floor(doc: dict) -> None:
    """Schema v6.3.28's three relationship levers that compile refuses.

    A seeding floor that is not a `{subject, object}` map, is empty, names another key, or carries a
    value that is not a finite number >= 0 (no upper bound); a `formation.subject_typing_by_role`
    outside `enabled | disabled`; a `reading_order_first_seat` outside `subject | object`. The rules are
    `scripts/v63/seeding_floor.py`, which `Conformance` also reads, so both gates refuse with one text.
    """
    problems = seeding_floor_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.28 declaration(s) "
            f"({seeding_floor_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_cue_fold(doc: dict) -> None:
    """Schema v6.3.30's per-predicate cue fold that compile refuses.

    A value that is not a list, a member outside `lower | norm | lemma`, `exact` as a member (it is
    implied), a duplicate. The rules are `scripts/v63/cue_fold.py`, which `Conformance` also reads, so
    both gates refuse with one text.
    """
    problems = cue_fold_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.30 declaration(s) "
            f"({cue_fold_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_embedded_master(doc: dict) -> None:
    """Schema v6.3.31's embedded-master claim that compile refuses.

    A flag or genre override outside `subj | obj | off`; a flag on a seat that does not resolve to exactly one
    mastered type; a flag on an undirected predicate; a bad, out-of-range or missing factor; a genre
    key that is not of record. The rules are `scripts/v63/embedded_master.py`, which `Conformance` also reads,
    so both gates refuse with one text.
    """
    problems = embedded_master_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.31 declaration(s) "
            f"({embedded_master_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_list_vote(doc: dict) -> None:
    """Schema v6.3.42's `list_vote` that compile refuses: a `min_margin` cell that is not `{value, lineage}`, a value
    outside [0, 1), a lineage outside `bootstrap | measured`, or an unknown child. The rules are
    `scripts/v63/list_vote.py`, which `Conformance` also reads, so both gates refuse with one text."""
    problems = list_vote_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.42 declaration(s) "
            f"({list_vote_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_rel_mass(doc: dict) -> None:
    """Schema v6.3.35's relationship collapse that compile refuses.

    A weight map that omits or invents a producer, a bad cell, weights without the `{mass}` floor (or the floor
    without weights), a `{mass}` floor with another cell beside it. The rules are `scripts/v63/rel_mass.py`, which
    `Conformance` also reads, so both gates refuse with one text.
    """
    problems = rel_mass_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.35 declaration(s) "
            f"({rel_mass_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_self_reference_case(doc: dict) -> None:
    """From schema 6.3.48 a self_reference entry's `case` is `sensitive | insensitive` (`scripts/v63/self_reference_case.py`,
    which `Conformance` also reads): kgspin-core main 7bad1ff7 refuses `positional` at load."""
    problems = self_reference_case_mod.problems(doc)
    if problems:
        raise CompileError(f"this instance carries {len(problems)} refused self_reference case value(s) "
                           f"({self_reference_case_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_zero_determiner(doc: dict) -> None:
    """Schema v6.3.36's zero-determiner sieve that compile refuses (`scripts/v63/zero_determiner.py`, which
    `Conformance` also reads): the adornment below 6.3.36, without `case: positional`, not a boolean, or on any list
    but a domain type's stoplist."""
    problems = zero_determiner_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.36 declaration(s) "
            f"({zero_determiner_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_master_ref(doc: dict, **content_root) -> None:
    """Schema v6.3.32's master reference by snapshot hash, refused at compile exactly as at validate (one
    reader, `scripts/v63/master_ref.py`): a URI not `master/<domain>/<set>@<tag>`, a tag neither `current`
    nor `sha256-<64 hex>`, a domain with no `references/masterdata/<domain>/`."""
    problems = master_ref_mod.problems(doc, **content_root)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.32 master reference(s) "
            f"({master_ref_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_null_prior(doc: dict) -> None:
    """Schema v6.3.33's null-hypothesis prior, refused at compile exactly as at validate (one reader,
    `scripts/v63/null_prior.py`): a `declared` source with no weight, a weight under any other source, a genre
    key not of record, a weight outside [0, 1], and any other shape defect."""
    problems = null_prior_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused schema-v6.3.33 null-prior declaration(s) "
            f"({null_prior_mod.RULING}):\n  " + "\n  ".join(problems))


def _refuse_bad_ner_models(doc: dict) -> dict | None:
    """Schema v6.3.29's declared NER models and reserved parent, refused at compile exactly as at
    validate — one reader, `scripts/v63/ner_models.py`, which `Conformance` also reads. Returns the
    RESOLVED block the artifact carries (None below 6.3.29). kgspin-core refuses an artifact without
    the block and refuses at load a pin the installed model does not match, so an artifact that names
    an unregistered model, a wrong hash or a dangling parent must never be produced."""
    block, problems = ner_models_mod.effective(doc)
    if problems:
        raise CompileError(
            "`ner_models` / the reserved parent: the declaration is refused (schema v6.3.29, "
            f"{ner_models_mod.RULING}):\n  " + "\n  ".join(problems))
    return block


def _refuse_bad_direction(doc: dict) -> None:
    """Schema v6.3.27's predicate direction that compile refuses.

    A `direction` outside `directed | undirected`; a predicate with neither `direction` nor the
    deprecated `symmetric`; the two disagreeing; `symmetric` not a boolean, or written at or after
    the version its scheduled deprecation names; `protagonist_role` on an undirected predicate. The
    rules are `scripts/v63/direction.py`, which `Conformance` also reads, so both gates refuse with
    one text. Empty below 6.3.27 (`later_slots` refuses `direction` there).
    """
    problems = direction_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused predicate-direction declaration(s) "
            "(schema v6.3.27 `direction`, its deprecated `symmetric` alias, or `protagonist_role` on "
            "an undirected predicate):\n  " + "\n  ".join(problems))


def _refuse_bad_subtype_priors(doc: dict) -> None:
    """Schema v6.3.27's spaCy subtype priors that compile refuses.

    A prior that is not `{value, lineage}`, a value outside [0, 1], a lineage outside the declared
    vocabulary, a prior in a family whose `evidence_family_defaults:` row declares none, a prior
    below 6.3.27, and a parent row summing above 1. The rules are `scripts/v63/subtype_prior.py`,
    which `Conformance` also reads.
    """
    problems = subtype_prior_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} refused spaCy subtype prior(s) (schema v6.3.27 "
            "`evidence_weights.<FAMILY>.subtype_prior`; children of one parent share at most 1):\n  " + "\n  ".join(problems))


#: SCHEMA v6.3.27 — the declared-name floor core's protagonist resolver reads (a field core asked the schema
#: for). Carried inside `protagonist` when
#: written; refused below 6.3.27 by `later_slots`.
DECLARED_NAME_FLOOR = "declared_name_min_chars"


def _refuse_bad_declared_name_floor(doc: dict) -> None:
    """A `protagonist.declared_name_min_chars` that is not an integer >= 1 (a boolean is not one).

    The validator judges the leaf against the slot's `value:` line (`shapes.check`); the compile
    asks the same line of the instance's OWN archived dictionary, so both gates say one thing and
    no number is written here. A version whose dictionary declares no such slot is `later_slots`'.
    """
    block = doc.get("protagonist")
    if not isinstance(block, dict) or DECLARED_NAME_FLOOR not in block:
        return
    archive = deprecations.archive_for(_declared_version(doc))
    if not archive.is_file():
        return
    from . import dictionary as dictionary_mod, shapes as shapes_mod
    node = dictionary_mod.load(archive).children.get("protagonist")
    slot = node.children.get(DECLARED_NAME_FLOOR) if node is not None else None
    if slot is None or not slot.value:
        return
    verdict = shapes_mod.check(slot.value, block[DECLARED_NAME_FLOOR])
    if verdict.status != shapes_mod.OK.status:
        raise CompileError(
            f"protagonist.{DECLARED_NAME_FLOOR} is {block[DECLARED_NAME_FLOOR]!r}; the schema declares "
            f"`{slot.value}` ({verdict.detail}). A shorter declared name is never searched for, so a "
            "floor below 1 searches for nothing and a non-integer floor is a floor core cannot read")


def _refuse_per_type_maps_outside_seats(doc: dict) -> None:
    """A per-type map cell on a relation keyed by a type outside its seat set.

    `seats.<role>.confidence_floor` is keyed by `<role>_types` (kgspin-core refuses it at load, lazily);
    `formation.co_member_pairs` by `subject_types ∩ object_types` (core retracts the pair `outside_seat_types`,
    so the cell is inert). The rules are `scripts/v63/per_type_maps.py`, which `Conformance` also reads. The
    rule: "to set floors for types you must declare them; throwing at compile time and at extract is
    reasonable." Runs on every compile, so every `--arm-of` arm is judged by the same rule as its base.
    """
    problems = per_type_maps_mod.problems(doc)
    if problems:
        raise CompileError(
            f"this instance carries {len(problems)} per-type map cell(s) keyed by a type outside the relation's "
            "declared seat types (a per-type map may only be keyed by the seat's "
            "declared types):\n  " + "\n  ".join(problems))


def _bind_warnings(doc: dict, *, archive_dir=None) -> list[str]:
    """The `bind` findings that are warnings rather than refusals.

    Today that is exactly one: `role_types: true` with no `bind.object`. It is
    NOT silent — the whole lesson of this slot is that a no-op reads like a
    setting nobody wrote — but it is not a refusal either, because declaring the
    role intent before measuring the object kinds is a legitimate order for two
    edits and nobody has ruled that it should not be.
    """
    version = _declared_version(doc)
    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    contract = bind_mod.contract_for(version, **kwargs)
    if not contract.declares():
        return []
    out = []
    for where, entry in _anchor_entries(doc):
        for problem in bind_mod.check_entry_at(where, entry, contract):
            if problem.level == bind_mod.WARN:
                out.append(f"{where}: {problem.message}")
    return out


def _refuse_bad_roles(doc: dict, *, archive_dir=None) -> None:
    """A multi-role `use:` the instance's own schema version cannot honour.

    THE SAME THREE REFUSALS `_refuse_bad_bind` makes, one slot on: below v6.3.7
    the LIST spelling is an undeclared shape; outside a DOMAIN-TYPE anchor it has
    no `assert` role to pair a second role with; and an unsupported combination,
    an unknown role, a sub-block for an undeclared role or a missing required
    field is refused BY NAME with the supported set listed.

    PLUS ONE THAT IS ONLY VISIBLE FROM THE DOCUMENT: a `trigger.predicate` naming
    a relationship this instance does not declare. That is the refusal that makes
    the role worth declaring at all — a trigger pointing at nothing contributes
    to nothing and reads downstream exactly like a trigger that works, which is
    the no-op-wearing-a-costume failure this whole line of gates is about.

    THE VOCABULARY IS NOT HERE. `scripts/v63/roles.py` reads it from the ARCHIVED
    dictionary the instance's own `bundle_schema_version` names, exactly as the
    bind kinds are read, and for the same reason: a copy in this module would be
    a second opinion, and the first time the two disagreed the artifact would win.
    """
    version = _declared_version(doc)
    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    contract = roles_mod.contract_for(version, **kwargs)
    declared = contract.declares()
    hits: list[tuple[str, str]] = []
    for where, entry in _anchor_entries(doc):
        for problem in roles_mod.check_entry_at(where, entry, contract,
                                                declared=declared):
            if problem.level == roles_mod.ERROR:
                hits.append((where, problem.message))
    if declared:
        for problem in roles_mod.unresolved_predicates(doc):
            hits.append(("ontology", problem.message))
    if not hits:
        return
    detail = "\n  ".join(f"{where}: {message}" for where, message in hits)
    raise CompileError(
        f"this instance declares bundle_schema_version {version!r} and carries "
        f"{len(hits)} unusable role declaration(s). A role the engine cannot act "
        f"on claims nothing, and a claim that lands nowhere reads downstream "
        f"exactly like a claim nobody wrote:\n  {detail}")


def _compiled_formation(doc: dict, rel: str) -> dict | None:
    """The artifact's `formation` block for `rel` where it differs from the instance's.

    None when the block is carried verbatim. Otherwise a COPY of the instance's
    block, key order kept, with `subject_coreference` resolved to its domain types
    (`cues.compiled_subject_coreference`) and, below schema 6.3.26, the
    `co_member_invariant: refuse` removed (`co_member.strip_invariant`: kgspin-core
    refuses the key at load from 43dc7208c, and `refuse` is what an absent
    `co_member_pairs` means). Shared by the emission and by
    `_assert_carried`, so the check compares the artifact to the value the compile
    was supposed to write and cannot drift into a second opinion about it.
    """
    declared = ((doc.get("relationships") or {}).get(rel) or {}).get("formation")
    if not isinstance(declared, dict):
        return None
    formation = co_member_mod.strip_invariant(doc, declared)
    if cues_mod.SUBJECT_COREFERENCE not in formation:
        return None if formation is declared else formation
    try:
        value = cues_mod.compiled_subject_coreference(doc, rel)
    except ValueError as exc:
        raise CompileError(str(exc)) from exc
    if value == formation[cues_mod.SUBJECT_COREFERENCE]:
        return None if formation is declared else formation
    return {**formation, cues_mod.SUBJECT_COREFERENCE: value}


def _refuse_bad_cues(doc: dict) -> None:
    """A `cues:` block, or a type-signature flag, that cannot do what it says.

    FOUR REFUSALS, and the last one is the one a reader sees most:

      * a `cues` block on an instance BELOW v6.3.7 — the version-floor rule forwards again;
      * a malformed block: no threshold, a threshold that is not a number, a
        record that is not a record, a weight outside its declared range, a token
        declared twice;
      * an UNSATISFIABLE cue set — total available mass below its own threshold,
        so no sentence can ever claim a span. An enabled sieve with nothing in it
        is the ACTS-ADMITS defect the v6.3.3 lever content closed in the other
        direction, and it is refused here for the same reason;
      * an AMBIGUOUS TYPE SIGNATURE — two predicates both flagged
        `formation.type_signature: true` admitting one (subject type, object
        type) pair. The refusal carries `reason_code=ambiguous_type_signature`
        and names BOTH predicates and the pair. The engine never guesses which
        predicate a pair means; neither does this.

    WARNINGS ARE NOT HERE. A capitalised cue token, a zero weight and a
    possessive marker with nothing resolving the self-reference are surfaced onto
    `CompileResult.warnings` by the caller, so they reach a reader without
    stopping an ordering of edits nobody has ruled against.
    """
    version = _declared_version(doc)
    declared = True   # cues are declared from 6.3.7, and every compiled bundle is at 6.3.48 or newer
    ref_declared = cues_mod.ref_declared_for(version)
    hits: list[tuple[str, str]] = []
    for rel, block in cues_mod.blocks(doc):
        for problem in cues_mod.check_block(block, declared=declared,
                                            ref_declared_=ref_declared):
            if problem.level == cues_mod.ERROR:
                hits.append((f"relationships.{rel}.cues", problem.message))
    if declared:
        for problem in cues_mod.unsatisfiable(doc):
            hits.append(("relationships", problem.message))
        for problem in cues_mod.ambiguous_type_signatures(doc):
            hits.append(("relationships", problem.message))
    # From schema 6.3.27: a cue block on a relationship that arms no scoring seat, which the engine refuses to load
    # (`cue_block_unread_by_any_flow`, `scripts/v63/cue_reach.py`).
    for message in cue_reach_mod.messages(doc):
        hits.append(("relationships", message))
    # The rule (schema v6.3.10) and its amendment (schema v6.3.11). The check
    # follows the instance's OWN version: below 6.3.11 it is the v6.3.10 refusal
    # of `any_company` on an empty subject seat, unchanged; from 6.3.11 a value
    # naming types must resolve, the resolved set must be a subset of the
    # predicate's `subject_types`, and `any_company` is refused by name.
    for problem in cues_mod.subject_coreference_problems(doc):
        hits.append(("relationships", problem.message))
    # Schema v6.3.21 — the formation-landing flags' value shapes, as core checks them at load.
    for problem in cues_mod.formation_landing_problems(doc):
        hits.append(("relationships", problem.message))
    if not hits:
        return
    detail = "\n  ".join(f"{where}: {message}" for where, message in hits)
    raise CompileError(
        f"this instance declares bundle_schema_version {version!r} and carries "
        f"{len(hits)} unusable cue/formation declaration(s):\n  {detail}")


def _refuse_missing_families(doc: dict, *, receipt: dict | None = None) -> None:
    """An instance that omits an evidence family kgspin-core can produce.

    THE SPRINT'S FAIL-CLOSED, MOVED. Until v6.3.8 the only thing standing between
    a family and silence was core's calibrator, which raised at the READ SITE on
    a marker whose weight the artifact did not declare — at extraction time, once
    per marker, in a ledger. `span_claim` is what that costs: no artifact ever
    declared `evidence_weights.<T>.span_claim`, so 261 claimed sentences across
    GOOGL/MSFT/AMZN/GS typed NOTHING and the run read like a mechanism that had
    not fired rather than like a contract nobody had written down.

        Decided 2026-09-12: an engine-producible family the artifact omits is a
        COMPILE error, not a runtime refusal.

    THE ROSTER IS NOT HERE AND IS NOT THE SCHEMA'S EITHER. It is core's, frozen
    into this repo by `python3 -m scripts.v63.receive_evidence_families`, and the
    schema supplies only the WEIGHTS — because core holds no number, so an
    omitted cell is not a default, it is a family that produces nothing. Nothing
    in this function names a family; a name here would mean the roster had moved
    into the compiler, and the first time the two disagreed the compiler would
    win and nobody could tell.

    PER TYPE, NAMING THE FAMILY AND THE TYPE. "This instance is missing families"
    is a sentence that sends a reader to go and decompose it across four types
    and nine families; the whole argument for naming a gap is that the name saves
    the lookup.

    A VERSION FLOOR, like every other gate in this module: an instance below
    v6.3.8 predates the roster contract and is compiled exactly as it was
    yesterday. This is the version-floor rule in its other direction — a REQUIREMENT
    written later must not be applied to a frozen record that could not have
    known about it (the retroactive-requirement defect).

    REQUIRED IS THE BOOTSTRAP SET, NOT THE ROSTER (core
    48cf21c; 2026-09-14). Core marks `agentic` `surface: AGENTIC` and
    publishes `bootstrap_families` without it: not a sensitivity surface, so the
    bootstrap emits no weight for it and an instance that omits the cell is
    complete. An instance that DECLARES one still compiles — every landed
    v6.3.8+ instance does — and its cell is still checked for `normalization`,
    because a declared cell is read by the engine whether or not it is required.
    """
    frozen = receipt if receipt is not None else evidence_families.load()
    required = tuple(f for f in evidence_families.bootstrap_family_names(frozen)
                     if _version_tuple(_declared_version(doc))
                     >= _version_tuple(_family_required_since(frozen, f) or "0"))
    roster = evidence_families.family_names(frozen)
    family_defaults = bind_mod.defaults_for(_declared_version(doc))
    if not required:
        raise CompileError(
            "this instance declares bundle_schema_version "
            f"{_declared_version(doc)!r}, at which every evidence family core can "
            "produce must be declared — and this repo holds no receipt of that "
            "roster. Take it: `python3 -m scripts.v63.receive_evidence_families`. "
            "An empty roster must never be treated as 'nothing is required': "
            "every completeness check reading it would pass measuring nothing.")

    hits: list[str] = []
    for parent, body in sorted((doc.get("ontology") or {}).items()):
        if not isinstance(body, dict):
            continue
        for type_name, spec in sorted(body.items()):
            if not (str(type_name).isupper() and isinstance(spec, dict)):
                continue
            weights = spec.get("evidence_weights")
            declared = set(weights) if isinstance(weights, dict) else set()
            missing = [f for f in required if f not in declared]
            if missing:
                hits.append(
                    f"ontology.{parent}.{type_name}.evidence_weights omits "
                    f"{', '.join(missing)}")
            # THE DETECTOR NORMALIZATION, BOTH DIRECTIONS (2026-09-12). The
            # same completeness argument one level down: a cell that should carry
            # the constant and does not is an UNSCORED detector whose markers
            # arrive with no score at all, which is `span_claim`'s failure shape
            # inside a cell rather than beside one. And a cell that carries one it
            # should not is a constant standing beside a real score — a number
            # overriding a measurement. Neither is a default, so neither is
            # silent. WHICH families take one is the schema's
            # `evidence_family_defaults:`, derived there from core's receipt; this
            # function still names no family.
            for family in sorted(roster):
                cell = weights.get(family) if isinstance(weights, dict) else None
                if not isinstance(cell, dict):
                    continue
                wanted = (family_defaults.get(family) or {}).get("normalization")
                where = (f"ontology.{parent}.{type_name}.evidence_weights."
                         f"{family}")
                if wanted is not None and "normalization" not in cell:
                    hits.append(
                        f"{where} omits `normalization`, which the schema declares "
                        f"at {wanted!r} — this family is an UNSCORED DETECTOR and "
                        "its markers carry that constant in place of the score "
                        "its producer does not give")
                elif wanted is None and "normalization" in cell:
                    hits.append(
                        f"{where} declares `normalization`, and the schema "
                        "declares none for this family — a constant beside a real "
                        "score is a number overriding a measurement")
    if not hits:
        return
    detail = "\n  ".join(hits)
    # THE ENVELOPE MUST DESCRIBE WHAT WAS ACTUALLY FOUND. It said "omits N
    # type(s)' worth of evidence families" unconditionally, which is true of a
    # missing FAMILY and false of a missing or surplus `normalization` — and a
    # header that contradicts its own detail lines is the defect this whole
    # version is about, arriving in the message that reports it.
    raise CompileError(
        f"this instance declares bundle_schema_version {_declared_version(doc)!r} "
        f"and carries {len(hits)} evidence-weight defect(s). Core holds NO "
        f"weight, so an omitted cell is not a default — it is a family that "
        f"produces markers nothing can score, which reads in a ledger exactly "
        f"like a family that did not fire; and a constant declared where the "
        f"schema declares none is a number standing beside a real score. The "
        f"required set is `references/contracts/core-evidence-families.json` -> "
        f"`bootstrap_families` ({len(required)} families: {', '.join(required)}); "
        f"the bootstrap defaults are the schema's `evidence_family_defaults:`:"
        f"\n  {detail}")


def _family_required_since(receipt: dict, family: str) -> str | None:
    """The version from which `family` is REQUIRED: core's receipt's `required_since` when the receipt carries
    one, else the newest archived schema's `evidence_family_defaults.<family>.required_since` (the schema states
    the floor before core's receipt is retaken). None = no floor (the v6.3.8 rule)."""
    for record in receipt.get("families") or ():
        if isinstance(record, dict) and record.get("name") == family and record.get("required_since"):
            return str(record["required_since"])
    archived = sorted((p.stem.lstrip("v") for p in deprecations.ARCHIVE.glob("v6.3.*.yaml")
                       if all(x.isdigit() for x in p.stem.lstrip("v").split("."))),
                      key=lambda v: tuple(int(x) for x in v.split(".")))
    if not archived:
        return None
    since = (bind_mod.defaults_for(archived[-1]).get(family) or {}).get("required_since")
    return str(since) if since else None


def _refuse_bad_relationship_floors(doc: dict, *, receipt: dict | None = None) -> None:
    """A `confidence_floor` this version cannot explain, or a map core cannot read.

    THE DEFECT THE KEY IS A REMEDY FOR, measured on the artifact of record (a
    finance read of 2026-09-12, AAPL + JPM): a GLiREL probability and a cue-sum
    ratio shared one floor. The H-module's real officer edges land at 0.30-0.35
    and its junk at 0.32-0.45 — overlapping populations — while a cue-claim edge
    carries 1.0. No single number admits the first and refuses the second, so
    from v6.3.9 the floor may be keyed by the SOURCE that formed the edge.

    TWO REFUSALS, and they are the two directions of one contract core states in
    its own export: "a map that omits an id is refused at load naming the missing
    cell, and a map carrying an id not in this list is refused naming it". This
    gate moves both to COMPILE TIME in this repo, so the artifact never ships to
    find out at load — the same move v6.3.8 made for the evidence-family roster,
    and the decision behind that one generalises without change: a contract
    violation the engine could catch is a compile error, not a runtime refusal.

    The scalar is legal and is checked for range; a map is checked against core's roster, in both directions.

    NOTHING HERE NAMES A SOURCE. The roster is the receipt's and the shape rule
    is `rel_floors.check_floor`; a name in this function would mean the roster had
    moved into the compiler, and the first time the two disagreed the compiler
    would win and nobody could tell. That is the `_refuse_missing_families`
    argument verbatim, because it is the same argument.
    """
    frozen = receipt if receipt is not None else evidence_families.load()
    sources = evidence_families.relationship_source_names(frozen)
    bound_rules = rel_floors_mod.defaults_for(_declared_version(doc))

    hits: list[str] = []
    for name, spec in sorted((doc.get("relationships") or {}).items()):
        if not isinstance(spec, dict) or "confidence_floor" not in spec:
            continue
        value = spec["confidence_floor"]
        if rel_mass_mod.is_mass_floor(value):
            # SCHEMA v6.3.35: the collapse floor `{mass}` is not keyed by source, so core's source roster
            # does not apply to it; `rel_mass` refuses its shape (`_refuse_bad_rel_mass`).
            continue
        for problem in rel_floors_mod.check_floor(value, sources):
            # `name: message` and not `name.message`. The problem's own text opens
            # with the backticked slot, so a dot join renders
            # "relationships.acquired.`confidence_floor` declares …" — a dotted
            # path with a backtick in the middle of it, which is exactly the sort
            # of thing a reader stops trusting as a path.
            hits.append(f"relationships.{name}: {problem.message}")
        # Schema v6.3.15: a BOUND predicate's cell for a source it cannot produce. The rules
        # are the instance's OWN version's (`relationship_floor_defaults.bound_unreachable`),
        # so a version that declares none checks nothing and no source is named here.
        hits += rel_floors_mod.unreachable_on_bound(bound_rules, name, spec)

    if not hits:
        return
    detail = "\n  ".join(hits)
    raise CompileError(
        f"this instance declares bundle_schema_version {_declared_version(doc)!r} "
        f"and carries {len(hits)} relationship-floor defect(s). A floor is EITHER "
        f"a scalar (legal, applying to every source) OR a map keyed by the "
        f"rel-evidence SOURCE that formed the edge — and a map declares every "
        f"source, because an unread floor and an absent one are "
        f"indistinguishable downstream. The roster is core's, frozen at "
        f"`references/contracts/core-evidence-families.json` -> "
        f"`relationship_sources` "
        f"({len(sources)}: {', '.join(sorted(sources)) or 'NOT RECEIVED'}); the "
        f"bootstrap floors are the schema's `relationship_floor_defaults:`:\n  "
        f"{detail}")


def _refuse_fields_without_bed_manifest_entry(
        doc: dict, *, manifest: dict | None = None,
        beds: Path | None = None, base_doc: dict | None = None) -> list[str]:
    """A CONFORMANCE-BED bundle with a field its scenario manifest does not list.

    A condition of the conformance-bed design (2026-09-14): a bed bundle CONSUMES a scenario
    manifest — `references/beds/<identity.name>/manifest.json`, field -> passage
    ids — and the compile checks that every field has an entry. An entry may be
    `PENDING`: that satisfies the compile, and the runner refuses to grade it. So
    an incomplete catalogue is visible and legal, and a field NOBODY LISTED is a
    refusal, because a field with no entry is a lever the bed would silently never
    exercise — the exact "flat or never triggered?" ambiguity the bed exists to end.

    WHICH BUNDLES, by the instance's OWN schema version — the same rule and the same
    constant as the landing gate (`conformance.KIND_SLOT_SINCE`: compile_v63's bed-manifest
    refusal is unified on identity.kind):
      FROM 6.3.11  a bed is an instance declaring `identity.kind: conformance_bed`,
                   and nothing else is. A declared bed with no manifest is refused.
                   A `references/beds/<name>/` directory decides nothing; an
                   undeclared instance that has one gets a warning, not a check.
      BELOW 6.3.11 the slot did not exist, so the v4 detection stands: a bundle whose
                   name has a directory under `references/beds/` is a bed, and a bed
                   directory WITHOUT a manifest is refused rather than skipped.
    No production domain's compile moves under either rule.

    "FIELD" IS `bed_manifest.fields`, the one definition the build and the coverage
    table share. Nothing here enumerates a slot.

    AN ARM (`base_doc`) is judged only on the
    fields its BASE has; the fields it adds are exempt and stamped as
    `compile_provenance.arm_added_fields` by the caller.

    Returns WARNINGS (entries naming a field the bundle no longer has), which the
    caller appends once a result exists. `manifest` lets a test plant one.
    """
    name = str((doc.get("identity") or {}).get("name") or "")
    if manifest is None:
        if not name:
            return []
        path = bed_manifest_mod.manifest_path(doc, beds or bed_manifest_mod.BEDS)
        from . import conformance as conformance_mod  # local: the gate imports its own neighbours
        if cues_mod._schema_version(doc) >= conformance_mod.KIND_SLOT_SINCE:
            if conformance_mod.declared_kind(doc) != conformance_mod.BED_KIND:
                if path.parent.is_dir():
                    return [f"`{name}` has a bed directory (references/beds/{name}/) but "
                            "declares no `identity.kind: conformance_bed`; from schema "
                            "6.3.11 the declaration alone makes a bed, so its scenario "
                            "manifest was NOT checked"]
                return []
            if not path.is_file():
                raise CompileError(
                    f"`{name}` declares identity.kind: {conformance_mod.BED_KIND} and has "
                    f"no references/beds/{name}/{bed_manifest_mod.MANIFEST_NAME}. Build it: "
                    "`python3 -m scripts.v63.bed_manifest build --instance <this instance>`.")
        elif not path.parent.is_dir():
            return []
        if not path.is_file():
            raise CompileError(
                f"`{name}` is a conformance bed (references/beds/{name}/ exists) and "
                f"has no {bed_manifest_mod.MANIFEST_NAME}. Build it: `python3 -m "
                "scripts.v63.bed_manifest build --instance <this instance>`.")
        manifest = bed_manifest_mod.load(path)
    missing = bed_manifest_mod.missing_entries(doc, manifest, base_doc=base_doc)
    malformed = bed_manifest_mod.malformed_entries(manifest)
    if missing or malformed:
        detail = "\n  ".join(
            [f"no entry: {fid}" for fid in missing] + [f"malformed: {m}" for m in malformed])
        raise CompileError(
            f"`{name}` is a conformance bed and {len(missing)} of its "
            f"{len(bed_manifest_mod.field_ids(doc))} fields have no scenario-manifest "
            f"entry ({len(malformed)} malformed). Every field needs one; `PENDING` is an "
            "entry. Re-run `python3 -m scripts.v63.bed_manifest build` after the "
            "instance moves"
            + ("" if base_doc is not None else
               " (a scratch ARM of a landed base compiles with `--arm-of <base "
               "bundle.json sha256>`)")
            + f":\n  {detail}")
    withdrawn = bed_manifest_mod.withdrawn_entries(manifest)
    return ([f"bed manifest entry {fid!r} names a field this instance does not have"
             for fid in bed_manifest_mod.extra_entries(doc, manifest)]
            + ([f"bed manifest: {len(withdrawn)} field(s) WITHDRAWN (not graded; a ruling, "
                "not a missing passage):\n    "
                + "\n    ".join(f"{fid} — {reason}" for fid, reason in withdrawn)]
               if withdrawn else []))


def _cue_warnings(doc: dict) -> list[str]:
    """The v6.3.7 findings that are warnings rather than refusals.

    A capitalised cue token (the capitals carry no information and the next
    reader has to work that out), a zero weight (a token in a vocabulary that
    does not participate in it) and `possessive_is_rel_marker: true` with no
    `subject_coreference: protagonist` (the marker has no resolved
    self-reference to mark). None of the three is a no-op nobody can see, which
    is the only bar a warning has to clear here.
    """
    out = [p.message for _, block in cues_mod.blocks(doc)
           for p in cues_mod.check_block(block)
           if p.level == cues_mod.WARN]
    out += [p.message for p in cues_mod.formation_warnings(doc)]
    return out


def _anchor_entries(doc: dict) -> list[tuple[str, object]]:
    """`(slash-joined path, entry)` for every `anchors:` entry at either tier.

    BOTH TIERS, deliberately. The point of the walk is to find a `bind` where it
    does not belong as well as where it does, and a walk that only visited
    relationship anchors would have nothing to say about the one on a type anchor
    — which would then pass compile and be carried into the artifact as an
    adornment core never reads.

    The path is spelled the way `Conformance` spells one (`relationships/<rel>/
    anchors[0]`), because `bind.is_relationship_anchor` reads it and one spelling
    is the whole reason it can.
    """
    out: list[tuple[str, object]] = []

    def collect(node, path: tuple[str, ...]):
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            where = path + (str(key),)
            if key == "anchors" and isinstance(value, list):
                for i, entry in enumerate(value):
                    out.append(("/".join(where) + f"[{i}]", entry))
                continue
            collect(value, where)

    collect(doc, ())
    return out


@dataclass
class CompileResult:
    artifact: dict
    warnings: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)
    #: Which pack FILE this compile actually read, and why. A compile that
    #: resolved a release other than the path it was handed must say so — the
    #: alternative is a reader checking a digest against the wrong file.
    pack_resolution: str = ""

    def to_json(self) -> str:
        return json.dumps(self.artifact, indent=2, sort_keys=False) + "\n"




def _digest(*parts: str) -> str:
    joined = "\0".join(parts).encode("utf-8")
    return hashlib.sha256(joined).hexdigest()[:16]


def canonical_vocabulary_bytes(vocabulary: dict[str, list[str]]) -> bytes:
    """The exact bytes `vocabulary_digest` is taken over. See the formula above.

    A separate function rather than an inline expression so the gate, core, and
    this compile cannot drift into three spellings of "canonical".
    """
    return json.dumps(
        vocabulary, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def vocabulary_digest(vocabulary: dict[str, list[str]]) -> str:
    """sha256 hex (64 chars) over the INCLUDED tokens — minted after inclusion."""
    return hashlib.sha256(canonical_vocabulary_bytes(vocabulary)).hexdigest()


def _entry_effects(version: str) -> dict:
    """The `entry_effects:` header of the instance's own schema version (archived dictionary), carried verbatim."""
    path = Path(__file__).resolve().parents[2] / "references" / "schemas" / f"v{version}.yaml"
    head = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("entry_effects") if path.is_file() else None
    if not isinstance(head, dict) or not head.get("kinds"):
        raise CompileError(f"schema v{version} declares no `entry_effects:` header; a 6.3.44 bundle carries it")
    return {"version": head.get("version"), "kinds": head["kinds"]}


def _refuse_bad_hierarchy(doc: dict) -> None:
    """`relationships.<REL>.hierarchy` (schema v6.3.44, rule 7): shape, and never on an undirected predicate."""
    problems = hierarchy_mod.problems(doc)
    if problems:
        raise CompileError(f"this instance carries {len(problems)} refused `hierarchy` declaration(s):\n  "
                           + "\n  ".join(problems))


def compile_instance(
    instance_path: str | Path,
    *,
    compiled_at: str | None = None,
    flow_doc: dict | None = None,
    family_receipt: dict | None = None,
    bed_manifest: dict | None = None,
    arm_of: str | None = None,
    arm_base: dict | None = None,
    emitter: dict | None = None,
    rd_pack_blocks: tuple[str, ...] = (),
    amendment_predecessor: object = LANDED_PREDECESSOR,
    master_snapshot: dict[str, str] | None = None,
    masterdata_root: str | Path | None = None,
    master_compiled_root: str | Path | None = None,
) -> CompileResult:
    """Compile one instance. `family_receipt` overrides the checked-in EVIDENCE-FAMILY roster, so a test can PLANT a
    roster instead of editing the file every consumer reads; production callers pass nothing and get
    `references/contracts/core-evidence-families.json`.

    `arm_of` compiles an ARM of the landed
    base whose bundle.json has that sha256; `arm_base` lets a test plant the base
    instance instead of resolving it.

    `emitter` stamps the
    REGISTERED emitter that wrote the instance and its receipt into `compile_provenance`
    (`emitter`, `emitter_receipt`, `emitter_receipt_sha256`) — see `scripts/v63/emitters.py`.
    Emitted only when passed, so every artifact compiled without it keeps its bytes.

    `rd_pack_blocks` (`--rd-pack-block`) names pack blocks an R&D emission asked for. The names are recorded,
    sorted, in `compile_provenance.rd_pack_blocks` and nothing else happens: a bundle at 6.3.48 or newer includes
    no pack, so no block is inlined or looked up, and the domain_version is not checked. Emitted only when passed:
    every artifact compiled without it keeps its bytes.

    `amendment_predecessor` (schema v6.3.23) is `(document | None, label)` — the record this
    emission replaces, for the tuning-mode cop (`_refuse_wrong_mechanism`). Default: the
    instance's own content at git HEAD.

    MASTER SNAPSHOTS (schema v6.3.32, `scripts/v63/master_ref.py`). Each declared `master_data` URI is
    resolved — `@sha256-<id>` against its snapshot pointer, `@current` through the domain's CURRENT, or, when
    a landed artifact of this instance records one, through THAT record — and stamped into
    `compile_provenance.master_snapshots`. `master_snapshot` ({domain: sha}, `--master-snapshot`) is an
    ASSERTION, never an override: it must equal what `@current` resolves to, or the compile is refused.
    `masterdata_root` / `master_compiled_root` let a test plant a fixture content home and compiled tree.

    NO PACK. Every bundle this package compiles is at schema 6.3.48 or newer, where core's list layer resolves the
    lists a bundle includes, so the compile reads no language pack and the compiled bundle carries none."""
    instance_text = Path(instance_path).read_text(encoding="utf-8")
    doc = yaml.safe_load(instance_text) or {}
    _refuse_older_schema(doc if isinstance(doc, dict) else {})

    # Every bundle this package compiles is at schema >= 6.3.47 (the floor above refuses anything older), so the
    # compile reads no linguistic pack and no pack-block receipt: core's list layer resolves the lists
    # (`_core_list_layer` below).
    # BEFORE anything is resolved or digested. A deprecated key must not reach the
    # point where the compile has produced bytes somebody could land.
    _refuse_deprecated_keys(doc)
    # Same position, same argument, for the v6.3.6 `bind` slot: an unknown kind
    # must not reach the point where the compile has produced bytes.
    _refuse_bad_bind(doc)
    # Same position, same argument, for a slot or family only a LATER schema
    # version declares (v6.3.13): dropped or carried silently before, refused now.
    _refuse_later_slots(doc)
    # Same position, same argument, for the v6.3.24 compound-mention slots — and BEFORE the
    # tuning-mode cop, so a value the schema does not define is named as that, not as a move.
    _refuse_bad_surface_policy(doc)
    # Same position, same argument, for the v6.3.25 model labels.
    _refuse_bad_model_labels(doc)
    # Same position, same argument, for the v6.3.26 co-member cells and the invariant they retire.
    _refuse_bad_co_member(doc)
    # Same position, same argument, for the three v6.3.27 declarations: predicate direction (and the
    # `symmetric` alias it retires), the spaCy subtype priors, and the declared-name floor.
    _refuse_bad_direction(doc)
    # SCHEMA v6.3.44 (rule 7): the predicate's hierarchy flag, same position.
    _refuse_bad_hierarchy(doc)
    _refuse_bad_subtype_priors(doc)
    _refuse_bad_declared_name_floor(doc)
    # Same position, same argument, for the three v6.3.28 relationship levers.
    _refuse_bad_seeding_floor(doc)
    # Same position, same argument, for the v6.3.29 NER models and the reserved OTHER parent.
    ner_models = _refuse_bad_ner_models(doc)
    # Same position, same argument, for the v6.3.30 per-predicate cue fold.
    _refuse_bad_cue_fold(doc)
    # Same position, same argument, for the v6.3.31 embedded-master claim.
    _refuse_bad_embedded_master(doc)
    # Same position, same argument, for the v6.3.42 list-vote margin.
    _refuse_bad_list_vote(doc)
    # Same position, same argument, for the v6.3.32 master reference by snapshot hash — and its RESOLUTION:
    # an unresolvable `@current`, a dangling hash or a mismatched receipt must not reach compiled bytes.
    _master_kwargs = {k: v for k, v in (("content_root", masterdata_root),
                                         ("compiled_root", master_compiled_root)) if v is not None}
    _refuse_bad_master_ref(doc, **({"content_root": masterdata_root} if masterdata_root is not None else {}))
    try:
        master_snapshots = master_ref_mod.resolve(doc, _digest(instance_text), explicit=master_snapshot,
                                                  **_master_kwargs)
    except master_ref_mod.MasterRefError as exc:
        raise CompileError(str(exc)) from exc
    # Same position, same argument, for the v6.3.33 null-hypothesis prior.
    _refuse_bad_null_prior(doc)
    # Same position, same argument, for every per-type map on a relation: a cell keyed by a type
    # outside its seat set must not reach compiled bytes — base instance or `--arm-of` arm alike.
    _refuse_per_type_maps_outside_seats(doc)
    # Same position, same argument, for the v6.3.23 tuning mode: a TUNABLE slot moved by the
    # wrong mechanism must not reach the point where the compile has produced bytes.
    tuning_mode_findings = _refuse_wrong_mechanism(doc, instance_path, amendment_predecessor,
                                                   scratch_arm=arm_of is not None)
    _refuse_bad_aliases(doc)
    _refuse_bad_kv_templates(doc)
    # Same position, same argument, for the two v6.3.7 slots: a role that claims
    # nothing and a cue set that can never fire must not reach the point where
    # the compile has produced bytes somebody could land.
    _refuse_bad_roles(doc)
    _refuse_bad_cues(doc)
    # Same position, same argument, for the v6.3.8 family roster: an instance
    # that omits a family core can produce must not reach the point where the
    # compile has produced bytes somebody could land.
    _refuse_missing_families(doc, receipt=family_receipt)
    # Same position, same argument, for the v6.3.9 per-source floor: a map core
    # cannot read — an unknown cell name, or a missing one — must not reach the
    # point where the compile has produced bytes somebody could land.
    _refuse_bad_relationship_floors(doc, receipt=family_receipt)
    # SCHEMA v6.3.35: the relationship collapse's weights and its one mass floor, same position.
    _refuse_bad_rel_mass(doc)
    # SCHEMA v6.3.36: the zero-determiner sieve's stoplist adornment, same position.
    _refuse_bad_zero_determiner(doc)
    _refuse_bad_self_reference_case(doc)
    # The reader-refused adornment VALUES, same position: an entry core refuses at load must not
    # reach compiled bytes (until then only validate checked them).
    problems = adornments_mod.compile_refusals(doc)
    if problems:
        raise CompileError(f"this instance carries {len(problems)} adornment value(s) the reader refuses at load:\n  " + "\n  ".join(problems))
    # SCHEMA v6.3.37: anchor birth's two adornments, same position.
    problems = anchor_birth_mod.problems(doc)
    if problems:
        raise CompileError(f"this instance carries {len(problems)} refused schema-v6.3.37 declaration(s) "
                           f"({anchor_birth_mod.RULING}):\n  " + "\n  ".join(problems))
    # An ARM is judged against its BASE: the fields it adds are exempt and stamped.
    arm_added: list[str] = []
    if arm_of is not None:
        if arm_base is None:
            try:
                arm_base, _, _ = bed_manifest_mod.resolve_arm_base(arm_of)
            except bed_manifest_mod.ManifestError as exc:
                raise CompileError(str(exc)) from exc
        arm_name = (doc.get("identity") or {}).get("name")
        base_name = (arm_base.get("identity") or {}).get("name")
        if arm_name != base_name:
            raise CompileError(f"--arm-of names a base of bundle `{base_name}`, and this "
                               f"instance is `{arm_name}`: an arm is the same bundle plus "
                               "an overlay, judged against that bundle's manifest.")
        arm_added = bed_manifest_mod.arm_added_fields(doc, arm_base)
    bed_warnings = _refuse_fields_without_bed_manifest_entry(
        doc, manifest=bed_manifest, base_doc=arm_base if arm_of is not None else None)
    pack_index = None   # no pack: `{ref}` entries pass through for core's list layer to resolve
    resolution = refs.Resolution()
    if not resolution.ok:
        raise CompileError(
            "refs did not resolve; resolution happens at compile precisely so "
            "this fails here rather than at runtime:\n  "
            + "\n  ".join(resolution.errors)
        )

    result = CompileResult(artifact={})
    result.warnings.extend(bed_warnings)

    result.pack_resolution = "no pack: core's list layer (schema >= 6.3.47)"

    # The `bind` findings that are warnings rather than refusals (v6.3.6). The
    # refusals already fired above, before any bytes existed.
    for message in _bind_warnings(doc):
        result.warnings.append(message)

    # The v6.3.7 findings that are warnings rather than refusals.
    for message in _cue_warnings(doc):
        result.warnings.append(message)

    ontology = doc.get("ontology") or {}

    children_by_parent: dict[str, list[str]] = {}
    evidence_weights: dict[str, dict] = {}
    effective_lists: dict[str, dict[str, list]] = {}

    for parent, body in sorted(ontology.items()):
        if not isinstance(body, dict):
            continue
        parent_lists = {
            sugar: _resolve_list(body.get(sugar), pack_index)
            for sugar in SUGAR_FIELDS
        }
        children: list[str] = []
        for name, spec in sorted(body.items()):
            if not (name.isupper() and isinstance(spec, dict)):
                continue
            children.append(name)

            weights = spec.get("evidence_weights")
            if weights is None:
                result.warnings.append(
                    f"{parent}/{name}: no evidence_weights. The Calibrator raises "
                    "on an uncalibrated marker rather than pooling it against a "
                    "calibrated one, so this type cannot be observed."
                )
            else:
                evidence_weights[name] = weights

            # Parent lists flow DOWN and the child appends its own: "union
            # across parent -> child", computed once here so no read site has
            # to remember to do it.
            effective_lists[name] = {
                sugar: parent_lists[sugar]
                + _resolve_list(spec.get(sugar), pack_index)
                for sugar in SUGAR_FIELDS
            }
            # SCHEMA v6.3.2 — the per-type SCALAR levers ride in the same block,
            # because that is the block core's `NativeBundle._type_block` reads
            # (`ontology.effective_lists[<TYPE>]`). Carried only when the
            # instance declares them: an absent lever must stay ABSENT and not
            # become `disabled`/`0.0`, or "the domain turned it off" becomes
            # indistinguishable from "the domain said nothing", which is the
            # distinction the whole placement rule rests on.
            for lever in TYPE_LEVERS:
                if lever in spec:
                    effective_lists[name][lever] = spec[lever]
            # The DOMAIN PROSE, into the same block and under the same
            # absent-stays-absent rule. See `TYPE_PROSE` for the defect and
            # for why it is not folded into the tuple above.
            for prose in TYPE_PROSE:
                if prose in spec:
                    effective_lists[name][prose] = spec[prose]
            # SCHEMA v6.3.22 — the type's prompt-content examples, beside its definition.
            for slot in TYPE_V6322_EXAMPLES:
                if slot in spec:
                    effective_lists[name][slot] = list(spec[slot])
            # SCHEMA v6.3.24 — the type's compound-mention policy, beside span_completion.
            for slot in TYPE_V6324_POLICY:
                if slot in spec:
                    effective_lists[name][slot] = spec[slot]
            # SCHEMA v6.3.25 — the type's GLiNER label, beside its definition.
            for slot in TYPE_V6325_LABEL:
                if slot in spec:
                    effective_lists[name][slot] = spec[slot]
            # SCHEMA v6.3.29 — an OTHER sub-type's non-NER typing mechanisms, beside its definition.
            for slot in TYPE_V6329_TYPING:
                if slot in spec:
                    effective_lists[name][slot] = spec[slot]
            # SCHEMA v6.3.31 — the type's master declaration, so core can check a flagged seat at load.
            for slot in TYPE_V6331_MASTER:
                if slot in spec:
                    effective_lists[name][slot] = spec[slot]
        children_by_parent[parent] = children

    # ---- the `role` evidence family (schema v6.3.6) ------------------------
    #
    # THE DEFAULT LIVES IN THE SCHEMA, and the compiler fills it. Not in
    # kgspin-core: a weight is a CALIBRATION CLAIM, and a claim that lives in the
    # engine is one no bundle can be read against. Core is handed a filled cell
    # in `bundle.json` or it is handed nothing, and a reader of the artifact can
    # always see what weight a vote actually carried.
    #
    # FILLED ONLY WHERE THE FAMILY CAN VOTE — for a type that is an
    # `object_types` member of a relationship carrying `bind.role_types: true`
    # alongside a non-empty `bind.object`. That is the v6.3.2 placement rule
    # ("an absent lever must stay ABSENT and not become `disabled`/`0.0`, or 'the
    # domain turned it off' becomes indistinguishable from 'the domain said
    # nothing'") applied to an evidence cell: a `role` row on a type nothing
    # votes for in that family is a calibration row nobody authored. It is also
    # what keeps a version hop content-free — financial-v6.3.6 declares no
    # binding, so it gains no cell, so its compiled artifact moves only in its
    # version and provenance leaves.
    #
    # AN AUTHORED CELL WINS. The default is what the compiler writes when the
    # instance is silent, never something it writes over the top of a measured
    # calibration.
    #
    # The dict is COPIED before the fill. `evidence_weights[name]` is the very
    # object the loaded instance holds, and mutating it would edit the source
    # document under the digest that is taken over the source's own bytes.
    role_filled: dict[str, dict] = {}
    family_defaults = bind_mod.defaults_for(_declared_version(doc))
    # SCHEMA v6.3.8 — `scope:`. A family declared `every_type` is the
    # BOOTSTRAP GENERATOR'S to emit and this compile fills NONE of it: an
    # instance that omits it is refused by `_refuse_missing_families` below,
    # by name, rather than quietly acquiring a cell no author wrote. A cell
    # the author can see beats a cell the compiler supplied — the whole
    # reason `lineage:` exists is that a reader must be able to tell a number
    # somebody chose from a number a tool filled in.
    #
    # AN ABSENT `scope:` MEANS `role_typed`, which is what v6.3.6 and v6.3.7
    # mean: those dictionaries declare no scope and their one family is the
    # role-typed one. That default is what keeps financial-v6.3.10's artifact
    # reproducible from its own version after this change.
    family_defaults = {
        family: default for family, default in family_defaults.items()
        if str(default.get("scope") or "role_typed") == "role_typed"
    }
    role_typed = bind_mod.role_typed_predicates(doc)
    wants_role = {t for types in role_typed.values() for t in types}
    for family, default in sorted(family_defaults.items()):
        cell = {k: v for k, v in default.items()
                if k in ("value", "lineage")}
        for type_name in sorted(wants_role):
            row = evidence_weights.get(type_name)
            if row is None or family in row:
                continue
            row = dict(row)
            row[family] = dict(cell)
            evidence_weights[type_name] = row
            role_filled.setdefault(family, {})[type_name] = dict(cell)
    for family, filled in sorted(role_filled.items()):
        result.warnings.append(
            f"evidence family {family!r} was FILLED from the schema default "
            f"{family_defaults[family].get('value')!r} (lineage "
            f"{family_defaults[family].get('lineage')!r}) for "
            f"{len(filled)} type(s): {', '.join(sorted(filled))}. The "
            f"instance calibrates none of them, so a result depending on "
            f"these cells is measuring the bootstrap."
        )

    # SCHEMA v6.3.27 — the two notices that are not refusals: a predicate whose `direction` was
    # DERIVED from the deprecated `symmetric` alias, and a spaCy prior row that some children carry
    # and others do not (legal — a silent child gets no share — and what a dropped cell looks like).
    result.warnings.extend(direction_mod.alias_notes(doc))
    result.warnings.extend(subtype_prior_mod.partial_rows(doc))
    # SCHEMA v6.3.28 — a `reading_order_first_seat` the engine ignores (undirected, or seat types that
    # differ) is legal and moves nothing; the author is told so.
    result.warnings.extend(seeding_floor_mod.notes(doc))
    # SCHEMA v6.3.30 — a `cue_fold` is read only under flow `surface: v2`; the author is told so.
    result.warnings.extend(cue_fold_mod.notes(doc))
    result.warnings.extend(rel_mass_mod.superseded(doc))

    relationships = {}
    for name, spec in sorted((doc.get("relationships") or {}).items()):
        compiled_direction, compiled_symmetric = direction_mod.compiled(doc, spec)
        relationships[name] = {
            "definition": spec.get("definition"),
            "subject_types": spec.get("subject_types") or [],
            "object_types": spec.get("object_types") or [],
            "symmetric": compiled_symmetric,
            "protagonist_role": spec.get("protagonist_role"),
            "relation_kind": spec.get("relation_kind"),
            "signal_strength": spec.get("signal_strength"),
            "excludes": spec.get("excludes") or [],
            "extraction_hints": spec.get("extraction_hints") or {},
            "anchors": _resolve_list(spec.get("anchors"), pack_index),
            "negation": _resolve_list(spec.get("negation"), pack_index),
        }
        if compiled_direction is not None:
            block, keys = relationships[name], list(relationships[name])
            at = keys.index("symmetric") + 1
            relationships[name] = {**{k: block[k] for k in keys[:at]},
                                   "direction": compiled_direction,
                                   **{k: block[k] for k in keys[at:]}}
        # SCHEMA v6.3.44 (rule 7) — the hierarchy flag, verbatim, only when declared at 6.3.44 or above.
        compiled_hierarchy = hierarchy_mod.compiled(doc, spec)
        if compiled_hierarchy is not None:
            relationships[name]["hierarchy"] = compiled_hierarchy
        # SCHEMA v6.3.2 — the edge-side levers. Present only when declared,
        # for the reason above. THE FIXED KEY LIST IS THE HAZARD HERE: this dict
        # literal has silently dropped a declared block before (`sections`,
        # `protagonist.self_reference`), and the drop looked exactly like a key
        # nobody wrote. `_assert_carried` now checks each of these on the
        # artifact AS WRITTEN, and `test_v632_blocks_are_carried.py` has one
        # test per block.
        for block in REL_V632_BLOCKS:
            if block in spec:
                relationships[name][block] = spec[block]
        # SCHEMA v6.3.11 (Amendment 1): a `subject_coreference` naming
        # TYPES reaches the artifact as the RESOLVED, SORTED list of domain types —
        # core never sees a parent and never sees the author's spelling. A word, and
        # every value below 6.3.11, is carried verbatim as before. The block is
        # copied, never edited in place: `spec` is the instance.
        if isinstance(spec.get("formation"), dict):
            compiled_coreference = _compiled_formation(doc, name)
            if compiled_coreference is not None:
                relationships[name]["formation"] = compiled_coreference
        # SCHEMA v6.3.7 — the weighted CUE SET, carried verbatim and only when
        # the instance's own version declares it. Same fixed-key-list hazard as
        # the three above, so `_assert_carried` checks it on the artifact AS
        # WRITTEN: a cue set that did not reach `bundle.json` is a predicate that
        # claims no span, and the extraction would miss exactly the edges the
        # block exists to catch — the symptom the slot was added to end,
        # reappearing with the slot in place.
        for block in REL_V637_BLOCKS:
            if block in spec:
                relationships[name][block] = spec[block]
        for block in REL_V638_BLOCKS:
            if block in spec:
                relationships[name][block] = spec[block]
        for block in REL_V6319_BLOCKS:
            if block in spec:
                relationships[name][block] = spec[block]
        # SCHEMA v6.3.22 — the predicate's prompt-content examples, beside its definition.
        for slot in REL_V6322_EXAMPLES:
            if slot in spec:
                relationships[name][slot] = [dict(e) for e in spec[slot]]
        # SCHEMA v6.3.25 — the predicate's GLiREL label, beside its definition.
        for slot in REL_V6325_LABEL:
            if slot in spec:
                relationships[name][slot] = spec[slot]
        # SCHEMA v6.3.28 — the seeding floor and the reading-order first seat, verbatim.
        for slot in REL_V6328_BLOCKS:
            if slot in spec:
                relationships[name][slot] = spec[slot]
        # SCHEMA v6.3.30 — the per-predicate cue fold, verbatim.
        for slot in REL_V6330_BLOCKS:
            if slot in spec:
                relationships[name][slot] = spec[slot]
        # SCHEMA v6.3.31 — the embedded-master flag and its per-genre override, verbatim.
        for slot in REL_V6331_BLOCKS:
            if slot in spec:
                relationships[name][slot] = spec[slot]
        # SCHEMA v6.3.35 — the relationship collapse's per-producer weights, verbatim.
        for slot in REL_V6335_BLOCKS:
            if slot in spec:
                relationships[name][slot] = spec[slot]
        # SCHEMA v6.3.45 — the predicate's seat-choice override and contradictors, verbatim (see `V6345`).
        for slot in REL_V6345_BLOCKS:
            if slot in spec:
                relationships[name][slot] = spec[slot]

    # ---- EMPTY CONTENT (the v0 case) --------------------------------------
    #
    # A BUNDLE WITH NOTHING IN IT COMPILES, AND IT MUST SAY SO. A v0 instance is
    # a legitimate artifact — the semantic skeleton the tuning workflow is handed before it
    # has measured anything — so empty lists are not a refusal. But a compile
    # that reports a v0 exactly as it reports a tuned bundle is a compile that
    # has told a reader nothing about the one fact that matters most: no evidence
    # of any kind can be raised for these types and no edge of these relations
    # can ever form.
    #
    #
    # PER TYPE AND PER RELATION rather than one summary count: "3 of 3 types have
    # no evidence" is a number a reader has to go and decompose, and the whole
    # argument for naming a gap is that the name saves the lookup.
    _PROPOSE = ("anchors", "keywords")
    for type_name in sorted(effective_lists):
        if any(effective_lists[type_name].get(s) for s in _PROPOSE):
            continue
        result.warnings.append(
            f"{type_name}: EMPTY CONTENT — no anchors and no keywords, at the "
            "type or its parent. Nothing in this bundle can propose the type; "
            "only the models can, and the quorum needs two families. Expected of "
            "a starting bundle; a loss anywhere else."
        )
    # A PREDICATE WITH NO ANCHORS AND NO CUE SET, and the distinction is new in
    # 6.3.7 and load-bearing. From 6.3.7 a predicate may be evidenced by a
    # WEIGHTED CUE SET instead of by phrase anchors — which is exactly what
    # financial-v6.3.9 does for `offers`, retiring five phrase entries in favour
    # of a vector. A warning keyed on `anchors` alone would have reported that
    # deliberate, receipted, measured change as "no edge of it can form", which
    # is false and is the most expensive kind of false: a reader who checks the
    # warning finds it wrong and learns to skip the next one.
    #
    # `cues_mod.available_mass` is asked rather than "is there a cues block",
    # because a cue set whose mass cannot reach its threshold IS a predicate
    # nothing can evidence — and that case is already a compile REFUSAL, so
    # reaching this line with one is impossible and the check reads as the
    # belt-and-braces it is.
    for name in sorted(relationships):
        if relationships[name].get("anchors"):
            continue
        if cues_mod.available_mass(doc, name) > 0:
            continue
        result.warnings.append(
            f"{name}: EMPTY CONTENT — the relation declares no anchors and no "
            "cue mass, so only a relation-model proposal can form its edges "
            "(where the flow runs a relation model). Expected of a starting "
            "bundle; a loss anywhere else."
        )

    # The graded bootstrap: "never-calibrated families start as one universal
    # row copied across types". When every type carries the SAME row that is
    # what this is, and the compiled artifact says so — otherwise a reader sees
    # six decimals per type and reasonably concludes somebody measured them.
    # PREFER THE DECLARED LINEAGE over an inference. The schema amendment of
    # 2026-08-31 lets a cell carry {value, lineage}, so the artifact can say what
    # a cell IS rather than what this compile guessed from the rows looking
    # alike. Uniformity is still checked, as the fallback for bare floats.
    lineages = {
        cell.get("lineage", "bootstrap")
        for row in evidence_weights.values()
        for cell in row.values()
        if isinstance(cell, dict) and "value" in cell
    }
    distinct_rows = {json.dumps(w, sort_keys=True) for w in evidence_weights.values()}

    if lineages:
        weights_basis = (
            f"declared_lineage:{sorted(lineages)[0]}" if len(lineages) == 1
            else "declared_lineage:mixed"
        )
        if lineages == {"bootstrap"}:
            result.warnings.append(
                f"every evidence_weight cell across {len(evidence_weights)} types "
                "declares lineage `bootstrap` — scalar one-bin, not measured. A "
                "result depending on these cells is measuring the bootstrap."
            )
    elif len(distinct_rows) == 1 and evidence_weights:
        weights_basis = "graded_bootstrap_uniform_row"
        result.warnings.append(
            "evidence_weights are IDENTICAL across all "
            f"{len(evidence_weights)} types and carry no declared lineage — a "
            "graded bootstrap by inference, not per-type calibration."
        )
    else:
        weights_basis = "per_type"

    # The protagonist block. Carried explicitly because it was silently DROPPED
    # by an earlier version of this compile: `self_reference` was resolved by the
    # ref pass and then not emitted, so the instance had a protagonist and the
    # artifact did not. Everything a step reads has to be carried on purpose —
    # a compile that only emits what it happens to loop over will keep losing
    # whichever block nobody wrote a loop for.
    protagonist_raw = doc.get("protagonist") or {}
    protagonist: dict[str, Any] = {}
    if protagonist_raw:
        protagonist = {
            "declaration_type": protagonist_raw.get("declaration_type"),
            **{
                sugar: _resolve_list(protagonist_raw.get(sugar), pack_index)
                for sugar in refs.PROTAGONIST_SUGARS
            },
        }
        if DECLARED_NAME_FLOOR in protagonist_raw:
            protagonist[DECLARED_NAME_FLOOR] = protagonist_raw[DECLARED_NAME_FLOOR]
        if not protagonist.get("self_reference"):
            result.warnings.append(
                "protagonist declares no self_reference entries: the resolve>"
                "suppress precedence has nothing to resolve, so a doc-scoped "
                "self-mention falls through to suppression."
            )
    else:
        result.warnings.append(
            "no protagonist block: `resolve` has no referent, and every "
            "self-reference in the corpus is an ordinary mention."
        )

    # The aggregation guard fires HERE because it is the only place a flow and
    # a bundle are both in hand: `interval_lb` gates on a calibrated posterior,
    # and whether one exists is a property of the BUNDLE, not of the flow.
    if flow_doc is not None:
        chosen = aggregation_mod.check(
            flow_doc, evidence_weights,
            flow_name=str((flow_doc.get("identity") or {}).get("name") or "flow"),
        )
        if chosen:
            result.warnings.append(f"observation aggregation: {chosen}")

    # The ontology-LEVEL sugars (v6.3.2 `suppress`). Emitted whenever the schema
    # declares them, so the key's presence tracks the artifact FORMAT and its
    # contents track the instance.
    ontology_level = ({
        sugar: _resolve_list(ontology.get(sugar), pack_index)
        for sugar in ONTOLOGY_LEVEL_SUGARS
    })

    identity = {k: v for k, v in (doc.get("identity") or {}).items()
                if k not in ("provenance", "kind")}
    # SCHEMA v6.3.19 — carried verbatim, only when declared and only at >= 6.3.19 (below it
    # `_refuse_later_slots` has already refused the key). See `V6319`.
    identity_resolution = (dict(doc["identity_resolution"])
                           if isinstance(doc.get("identity_resolution"), dict) else {})
    # SCHEMA v6.3.33 — the null prior rides inside it only when something is armed (see `V6333`).
    identity_resolution = null_prior_mod.carried(doc, identity_resolution)
    list_vote = list_vote_mod.compiled(doc)
    entry_effects = _entry_effects(_declared_version(doc))
    result.artifact = {
        "artifact": "compiled_domain_bundle",
        "artifact_format": artifact_format_for(doc),
        "bundle_schema_version": identity.get("bundle_schema_version"),
        "identity": identity,
        "ontology": {
            # `parent_of` is deliberately NOT emitted: OntologyEligibility
            # derives it, and a compiled copy that disagreed with its own
            # parent map would be a defect this shape need not be able to hold.
            "children_by_parent": children_by_parent,
            "effective_lists": effective_lists,
            # SCHEMA v6.3.2 — the type-less veto list, resolved. Always
            # present as a key (empty when the instance declares none), because
            # the read site iterates it and a missing key would make "no veto
            # list" and "an old artifact that predates the field" the same
            # thing to a reader. Its ABSENCE from the instance is what is
            # recorded by the list being empty.
            **ontology_level,
        },
        "evidence_weights": evidence_weights,
        "evidence_weights_basis": weights_basis,
        "relationships": relationships,
        "protagonist": protagonist,
        # Schema v6.3.1 `sections` — per-genre-section feature toggles, carried
        # VERBATIM (2026-09-03: the block was dropped here, so
        # sections.<name>.features never reached the engine). Absent = {}.
        "sections": dict(doc.get("sections") or {}),
        # Schema v6.3.13 `gliner_label_aliases` — TYPE_ID -> zero-shot label texts,
        # carried VERBATIM and ONLY WHEN DECLARED, so an instance that declares
        # none compiles to the bytes the v6.3.12 compiler made of it (core serves
        # an absent key as an empty map). Legal only at >= 6.3.13: below it
        # `_refuse_later_slots` has already refused the key.
        **({later_slots_mod.ALIAS_SLOT: {
            str(t): list(labels)
            for t, labels in doc[later_slots_mod.ALIAS_SLOT].items()}}
           if later_slots_mod.ALIAS_SLOT in doc else {}),
        **({"identity_resolution": identity_resolution} if identity_resolution else {}),
        # SCHEMA v6.3.22 — the domain's demo question set, verbatim, only when declared.
        **({SCENARIOS_SLOT: dict(doc[SCENARIOS_SLOT])}
           if isinstance(doc.get(SCENARIOS_SLOT), dict) else {}),
        # SCHEMA v6.3.24 — the compound-formation switch, verbatim, only when declared.
        **({COMPOUND_FORMATION_SLOT: dict(doc[COMPOUND_FORMATION_SLOT])}
           if isinstance(doc.get(COMPOUND_FORMATION_SLOT), dict) else {}),
        # SCHEMA v6.3.25 — how GLiNER is asked for the types, verbatim, only when declared.
        **({GLINER_LABEL_MODE_SLOT: doc[GLINER_LABEL_MODE_SLOT]}
           if GLINER_LABEL_MODE_SLOT in doc else {}),
        # SCHEMA v6.3.29 — the declared NER models, RESOLVED (registry labels, licence, notice; the
        # per-genre sets; the digest). Present for every instance at 6.3.29 or above (required there).
        **({NER_MODELS_SLOT: ner_models} if ner_models is not None else {}),
        # SCHEMA v6.3.31 — the embedded-master factors, verbatim, only when declared.
        **({EMBEDDED_MASTER_FACTORS_SLOT: doc[EMBEDDED_MASTER_FACTORS_SLOT]}
           if EMBEDDED_MASTER_FACTORS_SLOT in doc else {}),
        # SCHEMA v6.3.42 — the list-vote levers: declared cells verbatim, omitted ones FILLED at the dictionary's
        # bootstrap; absent below 6.3.42.
        **({LIST_VOTE_SLOT: list_vote} if list_vote is not None else {}),
        # SCHEMA v6.3.45 — the relationship defaults (the seat-choice defaults every predicate inherits), verbatim.
        **({RELATIONSHIP_DEFAULTS_SLOT: doc[RELATIONSHIP_DEFAULTS_SLOT]}
           if RELATIONSHIP_DEFAULTS_SLOT in doc else {}),
        # SCHEMA v6.3.48 — the relation model's declaration, verbatim, only when declared (see RELATION_MODEL_SLOT).
        **({RELATION_MODEL_SLOT: doc[RELATION_MODEL_SLOT]}
           if RELATION_MODEL_SLOT in doc else {}),
        **({"entry_effects": entry_effects} if entry_effects is not None else {}),
        "compile_provenance": {
            # THE INSTANCE bytes, and only those: `land_instance.py` exists so
            # that this digest chains to a real git object a reader can verify
            # with `sha256` over the landed yaml. Folding the pack in here would
            # break that chain silently. What the pack contributes to the
            # artifact's identity is `linguistic_pack.vocabulary_digest` (over
            # the tokens actually included, minted after inclusion) and
            # `pack_digest` below (over the pack file text).
            "source_digest": _digest(instance_text),
            **({"compiled_at": compiled_at} if compiled_at else {}),
            **({"arm_of": arm_of, "arm_added_fields": arm_added}
               if arm_of is not None else {}),
            **({"tuning_mode_findings": tuning_mode_findings} if tuning_mode_findings else {}),
            # THE EMITTER, for an artifact whose instance a registered non-seed emitter wrote
            # (a migration candidate): named, with the receipt it wrote and that file's sha256.
            **({"emitter": emitter["name"], "emitter_receipt": emitter["receipt"],
                "emitter_receipt_sha256": emitter["receipt_sha256"]} if emitter else {}),
            # R&D PACK BLOCKS, for an R&D artifact only: the blocks it carries BY REQUEST.
            **({"rd_pack_blocks": sorted(set(rd_pack_blocks))} if rd_pack_blocks else {}),
            # THE MASTER SNAPSHOTS (schema 6.3.32): declared URI, resolved snapshot id, how it was resolved.
            # Absent below 6.3.32 and when no type declares master data, so no landed artifact moves.
            **({master_ref_mod.PROVENANCE_KEY: master_snapshots} if master_snapshots else {}),
        },
    }
    result.artifact = _core_list_layer(doc, result.artifact)
    return result


def _prompt_content_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.22's prompt-content slots, each carried verbatim or not at all (both ways)."""
    problems: list[str] = []

    def check(where: str, declared: dict, carried: dict, slots: tuple[str, ...]) -> None:
        for slot in slots:
            if slot in declared and carried.get(slot) != declared[slot]:
                problems.append(f"{where}.{slot} declared in the instance, not carried verbatim "
                                "(v6.3.22)")
            elif slot not in declared and slot in carried:
                problems.append(f"{where}.{slot} is in the artifact and the instance declares none")

    check("identity", source.get("identity") or {}, artifact.get("identity") or {},
          ("analyst_persona",))
    check("<root>", source, artifact, (SCENARIOS_SLOT,))
    lists = (artifact.get("ontology") or {}).get("effective_lists") or {}
    for parent, body in (source.get("ontology") or {}).items():
        if not isinstance(body, dict):
            continue
        for name, spec in body.items():
            if name.isupper() and isinstance(spec, dict):
                check(f"ontology.{parent}.{name}", spec, lists.get(name) or {}, TYPE_V6322_EXAMPLES)
    for name, spec in (source.get("relationships") or {}).items():
        if isinstance(spec, dict):
            check(f"relationships.{name}", spec,
                  (artifact.get("relationships") or {}).get(name) or {}, REL_V6322_EXAMPLES)
    return problems


def _surface_policy_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.24's two slots, each carried verbatim or not at all (both ways)."""
    problems: list[str] = []
    lists = (artifact.get("ontology") or {}).get("effective_lists") or {}
    for parent, body in (source.get("ontology") or {}).items():
        if not isinstance(body, dict):
            continue
        for name, spec in body.items():
            if not (name.isupper() and isinstance(spec, dict)):
                continue
            carried = lists.get(name) or {}
            for slot in TYPE_V6324_POLICY:
                if slot in spec and carried.get(slot) != spec[slot]:
                    problems.append(f"ontology.{parent}.{name}.{slot} declared in the instance, "
                                    "not carried verbatim (v6.3.24)")
                elif slot not in spec and slot in carried:
                    problems.append(f"ontology.{parent}.{name}.{slot} is in the artifact and the "
                                    "instance declares none")
    if COMPOUND_FORMATION_SLOT in source and artifact.get(COMPOUND_FORMATION_SLOT) != source[COMPOUND_FORMATION_SLOT]:
        problems.append(f"{COMPOUND_FORMATION_SLOT} declared in the instance, not carried verbatim (v6.3.24)")
    elif COMPOUND_FORMATION_SLOT not in source and COMPOUND_FORMATION_SLOT in artifact:
        problems.append(f"{COMPOUND_FORMATION_SLOT} is in the artifact and the instance declares none")
    return problems


def _model_label_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.25's three slots, each carried verbatim or not at all (both ways)."""
    problems: list[str] = []

    def check(where: str, declared: dict, carried: dict) -> None:
        for slot in TYPE_V6325_LABEL:
            if slot in declared and carried.get(slot) != declared[slot]:
                problems.append(f"{where}.{slot} declared in the instance, not carried verbatim (v6.3.25)")
            elif slot not in declared and slot in carried:
                problems.append(f"{where}.{slot} is in the artifact and the instance declares none")

    lists = (artifact.get("ontology") or {}).get("effective_lists") or {}
    for parent, body in (source.get("ontology") or {}).items():
        if not isinstance(body, dict):
            continue
        for name, spec in body.items():
            if name.isupper() and isinstance(spec, dict):
                check(f"ontology.{parent}.{name}", spec, lists.get(name) or {})
    for name, spec in (source.get("relationships") or {}).items():
        if isinstance(spec, dict):
            check(f"relationships.{name}", spec, (artifact.get("relationships") or {}).get(name) or {})
    if GLINER_LABEL_MODE_SLOT in source and artifact.get(GLINER_LABEL_MODE_SLOT) != source[GLINER_LABEL_MODE_SLOT]:
        problems.append(f"{GLINER_LABEL_MODE_SLOT} declared in the instance, not carried verbatim (v6.3.25)")
    elif GLINER_LABEL_MODE_SLOT not in source and GLINER_LABEL_MODE_SLOT in artifact:
        problems.append(f"{GLINER_LABEL_MODE_SLOT} is in the artifact and the instance declares none")
    return problems


def _without_list_layer(block, source: dict):
    """At schema >= 6.3.47 core's list layer writes `ner_models.dependency_roles` (and its `__origins` /
    `__removed`) into the resolved block; the carry check compares the rest with what this compiler
    resolves. Below 6.3.47 the block is compared whole."""
    if not isinstance(block, dict):
        return block
    return {k: v for k, v in block.items() if not k.startswith("dependency_roles")}


def _ner_models_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.29: the artifact carries EXACTLY the resolved block the instance declares (recomputed
    here, so a carry that dropped a record, a label or the licence is named), and nothing below 6.3.29;
    the two OTHER mechanisms are carried verbatim or not at all."""
    problems: list[str] = []
    expected, refusals = ner_models_mod.effective(source)
    if refusals:
        return [f"ner_models: {p}" for p in refusals]
    if expected is None and NER_MODELS_SLOT in artifact:
        problems.append(f"{NER_MODELS_SLOT} is in the artifact and the instance is below 6.3.29")
    elif expected is not None and _without_list_layer(artifact.get(NER_MODELS_SLOT), source) != expected:
        problems.append(f"{NER_MODELS_SLOT} is not the resolved block the instance declares (v6.3.29)")
    lists = (artifact.get("ontology") or {}).get("effective_lists") or {}
    for parent, body in (source.get("ontology") or {}).items():
        if not isinstance(body, dict):
            continue
        for name, spec in body.items():
            if not (str(name).isupper() and isinstance(spec, dict)):
                continue
            carried = lists.get(name) or {}
            for slot in TYPE_V6329_TYPING:
                if slot in spec and carried.get(slot) != spec[slot]:
                    problems.append(f"ontology.{parent}.{name}.{slot} declared, not carried verbatim (v6.3.29)")
                elif slot not in spec and slot in carried:
                    problems.append(f"ontology.{parent}.{name}.{slot} is in the artifact and the instance "
                                    "declares none")
    return problems


def _embedded_master_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.31's slots, each carried verbatim or not at all (both ways)."""
    problems: list[str] = []

    def check(where: str, slots: tuple, declared: dict, carried: dict) -> None:
        for slot in slots:
            if slot in declared and carried.get(slot) != declared[slot]:
                problems.append(f"{where}{slot} declared in the instance, not carried verbatim (v6.3.31)")
            elif slot not in declared and slot in carried:
                problems.append(f"{where}{slot} is in the artifact and the instance declares none at 6.3.31+")

    lists = (artifact.get("ontology") or {}).get("effective_lists") or {}
    for parent, body in (source.get("ontology") or {}).items():
        if not isinstance(body, dict):
            continue
        for name, spec in body.items():
            if str(name).isupper() and isinstance(spec, dict):
                check(f"ontology.{parent}.{name}.", TYPE_V6331_MASTER, spec, lists.get(name) or {})
    for name, spec in (source.get("relationships") or {}).items():
        if isinstance(spec, dict):
            check(f"relationships.{name}.", REL_V6331_BLOCKS, spec,
                  (artifact.get("relationships") or {}).get(name) or {})
    check("", (EMBEDDED_MASTER_FACTORS_SLOT,), source, artifact)
    return problems


def _relation_model_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.48's `relation_model`: carried verbatim when the instance declares it at >= 6.3.48, absent otherwise."""
    want = (source.get(RELATION_MODEL_SLOT)
            if RELATION_MODEL_SLOT in source else None)
    got = artifact.get(RELATION_MODEL_SLOT)
    if want is None and got is not None:
        return [f"{RELATION_MODEL_SLOT} is in the artifact and the instance does not declare it at >= 6.3.48"]
    if want is not None and got != want:
        return [f"{RELATION_MODEL_SLOT} is {got!r} in the artifact; the instance declares {want!r}"]
    return []


def _section_carry_problems(artifact: dict, source: dict) -> list[str]:
    """At >= 6.3.48: every top-level section the instance declares reaches the artifact under its own name, or is in
    NOT_CARRIED_SECTIONS with its reason. (`migration.key_preservation_problems` compares an old bundle with a new one,
    so a section that never reached any bundle, as `relation_model` did not, is invisible to it; this compares the
    SOURCE with the artifact.)"""
    return [f"top-level section `{k}` is declared by the instance and absent from the artifact (carry it, or name it "
            f"in NOT_CARRIED_SECTIONS with its reason)"
            for k in source if k not in artifact and k not in NOT_CARRIED_SECTIONS]


def _list_vote_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.42's `list_vote`: exactly `list_vote_mod.compiled(source)` at >= 6.3.42, absent below."""
    want = list_vote_mod.compiled(source)
    got = artifact.get(LIST_VOTE_SLOT)
    if want is None and got is not None:
        return [f"{LIST_VOTE_SLOT} is in the artifact and the instance is below 6.3.42"]
    if want is not None and got != want:
        return [f"{LIST_VOTE_SLOT} is {got!r} in the artifact; the instance and the dictionary's bootstrap make {want!r}"]
    return []


def _rel_mass_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.35's `relationships.<REL>.evidence_weights`, carried verbatim or not at all (both ways)."""
    problems: list[str] = []
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        carried = (artifact.get("relationships") or {}).get(name) or {}
        for slot in REL_V6335_BLOCKS:
            if slot in spec and carried.get(slot) != spec[slot]:
                problems.append(f"relationships.{name}.{slot} declared in the instance, not carried verbatim (v6.3.35)")
            elif slot not in spec and slot in carried:
                problems.append(f"relationships.{name}.{slot} is in the artifact and the instance declares none at "
                                "6.3.35+")
    return problems


def _seat_choice_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.45's seat choice: `relationships.<REL>.seat_choice` / `.contradictors` and the top-level
    `relationship_defaults`, carried verbatim or not at all (both ways). On the artifact side core's list carriers are
    set aside and a `{ref}` is read in its compiled form, as the cue check does."""
    problems: list[str] = []

    def same(got, want) -> bool:
        return _without_list_carriers(got, source) == _cue_refs_as_compiled(want, source)
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        carried = (artifact.get("relationships") or {}).get(name) or {}
        for slot in REL_V6345_BLOCKS:
            if slot in spec and not same(carried.get(slot), spec[slot]):
                problems.append(f"relationships.{name}.{slot} declared in the instance, not carried verbatim (v6.3.45)")
            elif slot not in spec and slot in carried:
                problems.append(f"relationships.{name}.{slot} is in the artifact and the instance declares none at "
                                "6.3.45+")
    want = source.get(RELATIONSHIP_DEFAULTS_SLOT)
    got = artifact.get(RELATIONSHIP_DEFAULTS_SLOT)
    if want is not None and not same(got, want):
        problems.append(f"{RELATIONSHIP_DEFAULTS_SLOT} declared in the instance, not carried verbatim (v6.3.45)")
    elif want is None and got is not None:
        problems.append(f"{RELATIONSHIP_DEFAULTS_SLOT} is in the artifact and the instance declares none at 6.3.45+")
    return problems


def _precision_list(precision: object, lever: str, list_field: str) -> list | None:
    """One lever's content list, through BOTH legal spellings of its switch.

    v6.3.2 wrote the two sieves as bare enums (`generic_endpoint_sieve:
    enabled`); v6.3.3 makes them blocks and keeps the enum legal, because a
    version that claims to be additive may not make a conforming 6.3.2 file
    non-conforming. So a caller asking "what is in this lexicon" must not have
    to know which spelling the author used: the bare enum carries no list, which
    is `None` — "the domain said nothing" — and never `[]`, which would be "the
    domain declared an empty lexicon". Those are different facts and the whole
    finding is that an empty one admits everything.
    """
    if not isinstance(precision, dict):
        return None
    block = precision.get(lever)
    if not isinstance(block, dict):
        return None            # bare-enum spelling, or the lever is absent
    value = block.get(list_field)
    return value if isinstance(value, list) else None


def _resolve_list(raw, pack_index: uri_mod.PackIndex) -> list[dict]:
    """Materialise one sugar list's entries, refs expanded, adornments kept."""
    out: list[dict] = []
    for entry in raw or ():
        adornments: dict[str, Any] = {}
        tokens_spec: Any = entry
        if isinstance(entry, dict):
            adornments = {k: v for k, v in entry.items() if k != "tokens"}
            tokens_spec = entry.get("tokens")

        if isinstance(tokens_spec, str):
            tokens, source = [tokens_spec], "literal"
        elif isinstance(tokens_spec, list):
            tokens, source = [t for t in tokens_spec if isinstance(t, str)], "literal"
        elif isinstance(tokens_spec, dict) and "ref" in tokens_spec and pack_index is None:
            out.append({"tokens": dict(tokens_spec), **adornments})
            continue
        elif isinstance(tokens_spec, dict) and "ref" in tokens_spec:
            values, problem = uri_mod.resolve(tokens_spec["ref"], pack_index)
            if problem is not None or values is None:
                raise CompileError(f"unresolved ref {tokens_spec['ref']!r}")
            tokens, source = list(values), tokens_spec["ref"]
        else:
            continue
        out.append({"tokens": tokens, "source": source, **adornments})
    return out


def _v6327_carry_problems(artifact: dict, source: dict) -> list[str]:
    """Schema v6.3.27's three declarations, asserted on the artifact AS WRITTEN, both ways.

    `direction` on EVERY predicate from 6.3.27 (and on none below), equal to what the instance
    states or its alias means; `symmetric` still carried beside it; every written subtype prior in
    its cell verbatim; the declared-name floor in `protagonist` exactly when the instance writes it.
    The fixed-key-list hazard again: a dropped key reads exactly like one nobody wrote.
    """
    problems: list[str] = []
    rels = artifact.get("relationships") or {}
    at_6327 = direction_mod.applies(source)
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        compiled_rel = rels.get(name) or {}
        if not at_6327:
            if "direction" in compiled_rel:
                problems.append(f"relationships.{name}.direction is in the artifact below 6.3.27")
            continue
        wanted = direction_mod.effective(spec)
        if compiled_rel.get("direction") != wanted:
            problems.append(f"relationships.{name}.direction carried as "
                            f"{compiled_rel.get('direction')!r}, the instance means {wanted!r}")
        if compiled_rel.get("symmetric") != (wanted == direction_mod.UNDIRECTED):
            problems.append(f"relationships.{name}.symmetric carried as "
                            f"{compiled_rel.get('symmetric')!r}, inconsistent with {wanted!r}")
    weights = artifact.get("evidence_weights") or {}
    for _, type_name, family, prior in subtype_prior_mod.priors(source):
        carried = ((weights.get(type_name) or {}).get(family) or {}).get(subtype_prior_mod.MEMBER)
        if carried != prior:
            problems.append(f"evidence_weights.{type_name}.{family}.{subtype_prior_mod.MEMBER} "
                            f"declared {prior!r}, carried {carried!r}")
    authored = (source.get("protagonist") or {})
    compiled_protagonist = artifact.get("protagonist") or {}
    if DECLARED_NAME_FLOOR in authored and compiled_protagonist.get(DECLARED_NAME_FLOOR) != \
            authored[DECLARED_NAME_FLOOR]:
        problems.append(f"protagonist.{DECLARED_NAME_FLOOR} declared, not carried verbatim")
    if DECLARED_NAME_FLOOR not in authored and DECLARED_NAME_FLOOR in compiled_protagonist:
        problems.append(f"protagonist.{DECLARED_NAME_FLOOR} is in the artifact and the instance "
                        "declares none")
    return problems


def _assert_carried(artifact: dict, source: dict) -> list[str]:
    """Post-write checks on the ARTIFACT, not on an in-memory object.

    The protagonist block was once resolved and then not emitted: the instance
    had it, the compiled JSON did not, and both ends validated. Anything the
    instance declares and a step reads is asserted HERE, where the loss would
    happen, and the list grows as blocks are added rather than after the next
    one goes missing.
    """
    problems: list[str] = []

    if source.get("protagonist"):
        block = artifact.get("protagonist") or {}
        if not block:
            problems.append("protagonist declared in the instance, absent from the artifact")
        else:
            if block.get("declaration_type") != source["protagonist"].get("declaration_type"):
                problems.append("protagonist.declaration_type drifted")
            compiled = [t for e in block.get("self_reference") or () for t in e["tokens"]]
            authored = [
                t for e in source["protagonist"].get("self_reference") or ()
                for t in (e["tokens"] if isinstance(e.get("tokens"), list) else [e["tokens"]])
            ]
            if compiled != authored:
                problems.append(
                    f"self_reference drifted: {len(compiled)} compiled vs "
                    f"{len(authored)} authored"
                )

    declared_types = {
        name
        for body in (source.get("ontology") or {}).values()
        if isinstance(body, dict)
        for name, spec in body.items()
        if name.isupper() and isinstance(spec, dict)
    }
    missing = declared_types - set(artifact.get("evidence_weights") or {})
    if missing:
        problems.append(f"types with no evidence_weights in the artifact: {sorted(missing)}")

    if set(source.get("relationships") or {}) != set(artifact.get("relationships") or {}):
        problems.append("relationship set differs between instance and artifact")

    # `gliner_label_aliases` (schema v6.3.13) — asserted on the artifact AS
    # WRITTEN, because this compile's key list is fixed and a dropped block reads
    # exactly like one nobody wrote (the defect v6.3.13 exists to end).
    alias = later_slots_mod.ALIAS_SLOT
    if alias in source and artifact.get(alias) != source[alias]:
        problems.append(f"{alias} declared in the instance, not carried verbatim")
    if alias not in source and alias in artifact:
        problems.append(f"{alias} is in the artifact and the instance declares none")
    # Schema v6.3.19 — `identity_resolution` and `relationships.<REL>.seats`, asserted on the
    # artifact AS WRITTEN both ways, for the same fixed-key-list reason.
    declares_6319 = _version_tuple(
        (source.get("identity") or {}).get("bundle_schema_version")) >= V6319
    if "identity_resolution" in source:
        if not declares_6319:
            problems.append("identity_resolution is declared but the instance's "
                            "bundle_schema_version is pre-6.3.19, which does not define it")
        elif artifact.get("identity_resolution") != (
                (null_prior_mod.carried(source, dict(source["identity_resolution"])) or None)
                if null_prior_mod.declares(source) else source["identity_resolution"]):
            # Verbatim, except the v6.3.33 null prior, elided when nothing is armed (an instance whose block holds
            # only an unarmed null prior carries no block at all, exactly as one that declares none).
            problems.append("identity_resolution declared in the instance, not carried verbatim")
    elif "identity_resolution" in artifact:
        problems.append("identity_resolution is in the artifact and the instance declares none")
    # SCHEMA v6.3.28 — the two relationship slots carried by `REL_V6328_BLOCKS`, checked on the
    # artifact as written (the fixed-key-list hazard: a floor that did not reach `bundle.json` is a
    # seat whose prior is cast exactly as before, and nothing downstream could tell).
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        compiled_rel = (artifact.get("relationships") or {}).get(name) or {}
        for block in REL_V6328_BLOCKS:
            if block in spec and compiled_rel.get(block) != spec[block]:
                problems.append(f"relationships.{name}.{block} declared in the instance, not "
                                "carried verbatim (v6.3.28)")
            elif block not in spec and block in compiled_rel:
                problems.append(f"relationships.{name}.{block} is in the artifact and not in the "
                                "instance (v6.3.28: absent is today's behaviour, never a number)")
        # SCHEMA v6.3.30 — the cue fold, the same check: a fold that did not reach `bundle.json` is a
        # predicate matched exact-only, and nothing downstream could tell.
        for block in REL_V6330_BLOCKS:
            if block in spec and compiled_rel.get(block) != spec[block]:
                problems.append(f"relationships.{name}.{block} declared in the instance, not "
                                "carried verbatim (v6.3.30)")
            elif block not in spec and block in compiled_rel:
                problems.append(f"relationships.{name}.{block} is in the artifact and not in the "
                                "instance (v6.3.30: absent is exact only)")
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        compiled_rel = (artifact.get("relationships") or {}).get(name) or {}
        for block in REL_V6319_BLOCKS:
            if block in spec and not declares_6319:
                problems.append(f"relationships.{name}.{block} is declared but the instance's "
                                "bundle_schema_version is pre-6.3.19, which does not define it")
            elif block in spec and compiled_rel.get(block) != spec[block]:
                problems.append(f"relationships.{name}.{block} declared in the instance, not "
                                "carried verbatim (v6.3.19)")
            elif block not in spec and block in compiled_rel:
                problems.append(f"relationships.{name}.{block} is in the artifact and not in "
                                "the instance — an undeclared seat override reads downstream as "
                                "a number the domain chose, and the hierarchy rule says absent "
                                "INHERITS")
    # Schema v6.3.22 — the prompt-content slots, asserted on the artifact AS WRITTEN both ways,
    # for the same fixed-key-list reason: a consumer reading the artifact of record and finding no
    # examples must be reading an instance that declared none.
    problems.extend(_prompt_content_carry_problems(artifact, source))
    problems.extend(_surface_policy_carry_problems(artifact, source))
    problems.extend(_model_label_carry_problems(artifact, source))
    problems.extend(_v6327_carry_problems(artifact, source))
    problems.extend(_ner_models_carry_problems(artifact, source))
    problems.extend(_embedded_master_carry_problems(artifact, source))
    problems.extend(_list_vote_carry_problems(artifact, source))
    problems.extend(_relation_model_carry_problems(artifact, source))
    problems.extend(_section_carry_problems(artifact, source))
    problems.extend(_seat_choice_carry_problems(artifact, source))
    problems.extend(_rel_mass_carry_problems(artifact, source))
    # THE `bind` BLOCK (schema v6.3.6), asserted on the artifact AS WRITTEN.
    #
    # It rides through `_resolve_list` as an ordinary adornment, which is exactly
    # why it is asserted here: "carried verbatim" is a property of ONE line of
    # code, and this compile has silently lost three declared blocks
    # (`protagonist.self_reference`, `sections`, and nearly `entity_constraints`)
    # because a dropped key looked exactly like a key nobody wrote. A `bind` that
    # did not reach `bundle.json` would be a binding constraint the engine never
    # sees, and the extraction would spray exactly as it does today — the
    # symptom this whole slot exists to end, reappearing with the slot in place.
    for where, entry in bind_mod.entries_with_bind(source):
        rel, _, index = where.rpartition(".anchors.")
        rel_name = rel.split(".", 1)[1] if "." in rel else rel
        compiled_rel = (artifact.get("relationships") or {}).get(rel_name) or {}
        compiled_anchors = compiled_rel.get("anchors") or []
        i = int(index)
        if i >= len(compiled_anchors):
            problems.append(
                f"{where} declares `bind` and the artifact has no anchor entry "
                f"at that index ({len(compiled_anchors)} carried)")
            continue
        carried = compiled_anchors[i].get("bind")
        if carried != entry["bind"]:
            problems.append(
                f"{where}.bind drifted between instance and artifact: authored "
                f"{entry['bind']!r}, carried {carried!r}")

    # `entity_constraints` IS DROPPED, ON PURPOSE — and the drop is REPORTED.
    #
    # RULING 2026-09-06 (option 3):
    # the phrase-scan gate is dropped on the v6.3 path — core phrase-scans any
    # whitespace-bearing anchor unconditionally, and
    # `entity_constraints.precision_pass.anchor_phrase_scan_enabled` stays a
    # v0.2.x-only flag. There is therefore no v6.3 artifact key for it, no schema
    # amendment, and NO INSTANCE FLAG.
    #
    #
    # The drop is REPORTED rather than silent, which is the whole lesson of an earlier
    # finding: this compile has silently lost three declared blocks
    # (`protagonist.self_reference`, `sections`, and nearly this one) because a
    # dropped key looked exactly like a key nobody wrote. An author who declares
    # `entity_constraints` on a v6.3 instance has misread the schema, and the
    # compile says so instead of quietly emitting an artifact that does not
    # contain what they wrote.
    #
    # Reported as a PROBLEM (not a warning): `main()` exits 1 on a problem, so
    # this cannot be scrolled past in CI. Conformance and `land_instance.py`
    # refuse the same instance at ERROR; this is the third gate, at the place
    # where the loss would actually happen.
    if "entity_constraints" in (source or {}):
        problems.append(
            "entity_constraints declared in the instance and DROPPED from the "
            "artifact: it is not a v6.3.1 schema key. The phrase-scan toggle is "
            "v0.2.x-only — core "
            "phrase-scans multi-word anchors unconditionally on the v6.3 path, "
            "so nothing needs to be declared. Remove the block from the instance."
        )
    if "entity_constraints" in artifact:
        problems.append(
            "entity_constraints present in the artifact — this compile must not "
            "emit a key the ratified v6.3.1 schema does not declare")

    # ---- SCHEMA v6.3.2 — ONE ASSERTION PER BLOCK, on the artifact AS WRITTEN.
    #
    # This compile has now silently lost FOUR declared blocks in its history
    # (`protagonist.self_reference`, `sections`, and twice nearly this shape),
    # every time because a fixed key list in a dict literal is invisible when it
    # is one key short. The v6.3.2 blocks go through the same literal, so each
    # gets an assertion here rather than after the next one goes missing.
    #
    # ABSENCE IS NOT A PROBLEM — it is the instance's business whether it
    # declares a lever. What IS a problem is a lever the instance declared and
    # the artifact does not carry, or carries with a different value.
    source_ont = source.get("ontology") or {}
    compiled_lists = ((artifact.get("ontology") or {}).get("effective_lists") or {})
    for parent, body in source_ont.items():
        if not isinstance(body, dict):
            continue
        for type_name, spec in body.items():
            if not (type_name.isupper() and isinstance(spec, dict)):
                continue
            block = compiled_lists.get(type_name)
            if not isinstance(block, dict):
                problems.append(
                    f"ontology/{parent}/{type_name}: declared in the instance, "
                    "absent from the artifact's effective_lists")
                continue
            for lever in TYPE_LEVERS:
                if lever in spec and block.get(lever) != spec[lever]:
                    problems.append(
                        f"ontology.{type_name}.{lever} = {spec[lever]!r} in the "
                        f"instance, {block.get(lever)!r} in the artifact "
                        "(v6.3.2)")
                if lever not in spec and lever in block:
                    problems.append(
                        f"ontology.{type_name}.{lever} is in the artifact and NOT "
                        "in the instance — an undeclared lever reads as a value "
                        "the domain chose")
            # THE DOMAIN PROSE. Asserted here for the reason the whole
            # function exists: `definition` reaches the artifact through the same
            # per-key copy the levers do, and its ENTIRE failure history is that
            # the copy was never written — the instance declared it, the artifact
            # did not carry it, and BOTH ENDS VALIDATED for four schema hops
            # while core's reader answered `{}` and the detector silently fell
            # back to bare type names. A drop here is not a crash anywhere; it is
            # a GLiNER prompt quietly getting worse, which is precisely the class
            # of loss no downstream test can name.
            for prose in TYPE_PROSE:
                if prose in spec and block.get(prose) != spec[prose]:
                    problems.append(
                        f"ontology.{type_name}.{prose} declared in the instance, "
                        f"{block.get(prose)!r} in the artifact — the author's domain "
                        "prose did not survive the compile")
                if prose not in spec and prose in block:
                    problems.append(
                        f"ontology.{type_name}.{prose} is in the artifact and NOT "
                        "in the instance — undeclared prose reads as words the "
                        "domain wrote")

    if declares_v632(source):
        declared_suppress = len(source_ont.get("suppress") or ())
        carried = (artifact.get("ontology") or {}).get("suppress")
        if carried is None:
            problems.append(
                "ontology.suppress is absent from the artifact (v6.3.2). The "
                "key is emitted even when empty: a missing key makes 'no veto "
                "list' and 'an artifact predating the field' the same thing.")
        elif len(carried) != declared_suppress:
            problems.append(
                f"ontology.suppress: {declared_suppress} entries declared, "
                f"{len(carried)} carried")
        else:
            for i, entry in enumerate(carried):
                if not entry.get("tokens"):
                    problems.append(
                        f"ontology.suppress[{i}] carries no tokens — a veto "
                        "entry whose ref did not expand suppresses nothing")
                if str(entry.get("use", "suppress")).lower() != "suppress":
                    problems.append(
                        f"ontology.suppress[{i}] has use={entry.get('use')!r}; "
                        "every entry in the type-less block is a veto")

    elif "suppress" in (artifact.get("ontology") or {}):
        problems.append(
            "ontology.suppress is in the artifact but the instance declares "
            f"bundle_schema_version {(source.get('identity') or {}).get('bundle_schema_version')!r}, "
            "which does not define it. An undeclared key must not travel.")


    # SCHEMA v6.3.7 — the CUE SET and the two ROLE SUB-BLOCKS, on the artifact
    # AS WRITTEN. Same argument as the `bind` assertion above, and the same
    # history behind it: this compile has silently lost declared blocks four
    # times, every time because a fixed key list in a dict literal is invisible
    # when it is one key short. A cue set that did not reach `bundle.json` is a
    # predicate that claims no span; a `trigger:` that did not reach it is the
    # ®/™ mark's relationship claim, silently gone, with the entity claim still
    # there to make the artifact look right.
    declares_637 = _version_tuple(
        (source.get("identity") or {}).get("bundle_schema_version")) >= V637
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        compiled_rel = (artifact.get("relationships") or {}).get(name) or {}
        for block in REL_V637_BLOCKS:
            if block in spec and not declares_637:
                problems.append(
                    f"relationships.{name}.{block} is declared but the instance "
                    f"declares bundle_schema_version "
                    f"{(source.get('identity') or {}).get('bundle_schema_version')!r}, "
                    "which is pre-6.3.7 and does not define it")
                continue
            if block in spec and _without_list_carriers(compiled_rel.get(block), source) != _cue_refs_as_compiled(
                    spec[block], source):
                problems.append(
                    f"relationships.{name}.{block} declared in the instance and "
                    f"{'DROPPED from' if block not in compiled_rel else 'CHANGED in'}"
                    " the artifact (v6.3.7)")
            if block not in spec and block in compiled_rel:
                problems.append(
                    f"relationships.{name}.{block} is in the artifact and not in "
                    "the instance — a cue vocabulary nobody authored reads "
                    "downstream as a domain decision, and the domain made none")

    # SCHEMA v6.3.8 — the per-PREDICATE FLOOR and the recall DISCLOSURE, on the
    # artifact AS WRITTEN. ADDED 2026-09-12,
    # and it is a GAP being closed rather than a new rule: `REL_V638_BLOCKS` has
    # ridden the same fixed key literal as the two arms above since v6.3.8
    # without an assertion behind it, and this function's own opening comment is
    # that the literal "has silently dropped a declared block before, and the
    # drop looked exactly like a key nobody wrote".
    #
    # WHAT EACH LOSS WOULD LOOK LIKE, because that is the argument for asserting
    # rather than trusting the copy:
    #
    #   `confidence_floor`  a predicate with NO floor. Every edge the engine
    #                       proposes is admitted, the artifact looks identical to
    #                       one whose domain chose not to floor that predicate,
    #                       whole failure the v6.3.9 map exists to make
    #                       expressible, arriving through the carry instead of
    #                       through the value.
    # `status` a `deferred` predicate that reaches the tuning workflow looking
    #                       `active`, so a recall number gets reported for a
    #                       predicate declared INCONCLUSIVE up front — the exact
    #                       thing the 2026-07-19 bridge contract forbids.
    #
    # NOTHING HERE KNOWS THE FLOOR'S SHAPE. A scalar and a per-source map are
    # both compared with `!=`, which is right: this assertion is about the CARRY
    # and `_refuse_bad_relationship_floors` is about the shape. An equality check
    # that understood the map would be a second reader of it.
    declares_638 = _version_tuple(
        (source.get("identity") or {}).get("bundle_schema_version")) >= V638
    for name, spec in (source.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        compiled_rel = (artifact.get("relationships") or {}).get(name) or {}
        for block in REL_V638_BLOCKS:
            if block in spec and not declares_638:
                problems.append(
                    f"relationships.{name}.{block} is declared but the instance "
                    f"declares bundle_schema_version "
                    f"{(source.get('identity') or {}).get('bundle_schema_version')!r}, "
                    "which is pre-6.3.8 and does not define it")
                continue
            if block in spec and compiled_rel.get(block) != spec[block]:
                problems.append(
                    f"relationships.{name}.{block} = {spec[block]!r} in the "
                    f"instance and "
                    f"{'DROPPED from' if block not in compiled_rel else repr(compiled_rel.get(block)) + ' in'}"
                    " the artifact (v6.3.8)")
            if block not in spec and block in compiled_rel:
                problems.append(
                    f"relationships.{name}.{block} is in the artifact and not in "
                    "the instance — an undeclared floor or disclosure reads "
                    "downstream as a number the domain chose, and the domain "
                    "chose none")

    for where, entry in roles_mod.entries_with_roles(source):
        _, _, tail = where.partition("ontology.")
        parent, type_name, _, index = tail.split(".")
        block = ((artifact.get("ontology") or {}).get("effective_lists") or {})
        anchors = (block.get(type_name) or {}).get("anchors") or []
        # The PARENT tier's entries are prepended to the child's by the effective
        # -list union, so the authored index is not the carried index. Found by
        # the entry's own tokens rather than by arithmetic: an index computed
        # here would be a second implementation of the union, and the two would
        # disagree the first time the union changed.
        carried = [e for e in anchors
                   if roles_mod.declared_uses(e) == roles_mod.declared_uses(entry)
                   and e.get("trigger") == entry.get("trigger")
                   and e.get("assert") == entry.get("assert")]
        if not carried:
            problems.append(
                f"ontology.{parent}.{type_name}.anchors[{index}] declares "
                f"use={roles_mod.declared_uses(entry)} and no anchor entry in the "
                f"artifact's effective_lists[{type_name}] carries it. A role that "
                "did not reach the artifact is a claim the engine never sees.")

    for name, spec in (source.get("relationships") or {}).items():
        compiled_rel = (artifact.get("relationships") or {}).get(name) or {}
        for rel_block in REL_V632_BLOCKS:
            expected_block = spec.get(rel_block)
            if rel_block == "formation":
                compiled_block = _compiled_formation(source, name)
                # `is None`, not `or`: below 6.3.26 a block holding only the retired invariant
                # compiles to `{}`, which is falsy and still the value the compile wrote.
                expected_block = expected_block if compiled_block is None else compiled_block
            if rel_block in spec and compiled_rel.get(rel_block) != expected_block:
                problems.append(
                    f"relationships.{name}.{rel_block} declared in the instance "
                    f"and {'DROPPED from' if rel_block not in compiled_rel else 'CHANGED in'}"
                    " the artifact (v6.3.2)")
            if rel_block not in spec and rel_block in compiled_rel:
                problems.append(
                    f"relationships.{name}.{rel_block} is in the artifact and "
                    "not in the instance")

        # SCHEMA v6.3.3 — the three lever CONTENT lists, checked one lever at a
        # time. The block above already compares `precision` whole, so a DROP is
        # caught twice; that is deliberate. The message is what differs: "the
        # precision block changed" sends a reader to diff two nested maps, and
        # "acquired.generic_endpoint_sieve.generic_noun_lexicon lost 12 of 12
        # tokens" names the sieve that has stopped sieving.
        declared_precision = spec.get("precision")
        compiled_precision = compiled_rel.get("precision")
        for lever, list_field in PRECISION_CONTENT_LISTS:
            declared_list = _precision_list(declared_precision, lever, list_field)
            compiled_list = _precision_list(compiled_precision, lever, list_field)
            where = f"relationships.{name}.precision.{lever}.{list_field}"
            if declared_list is None:
                if compiled_list is not None:
                    problems.append(
                        f"{where} is in the artifact and NOT in the instance — a "
                        "lexicon nobody authored reads downstream as a domain "
                        "decision, and the domain made none")
                continue
            if compiled_list is None:
                problems.append(
                    f"{where} declared in the instance and DROPPED from the "
                    "artifact (v6.3.3 lever content) — an enabled sieve with "
                    "no content admits everything, which is the exact ACTS-ADMITS "
                    "defect this field was added to close")
                continue
            if compiled_list != declared_list:
                problems.append(
                    f"{where} CHANGED in the artifact: {len(declared_list)} "
                    f"entries declared, {len(compiled_list)} carried")
            for i, token in enumerate(compiled_list):
                if not isinstance(token, str):
                    problems.append(
                        f"{where}[{i}] is {type(token).__name__}, not a string. "
                        "The dictionary declares `list of strings`; a `{ref: ...}` "
                        "that reached the engine unexpanded matches nothing and "
                        "says nothing (the ontology.suppress lesson)")

    return problems

def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--instance", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--arm-of", metavar="BASE_BUNDLE_SHA256", default=None,
                    help="compile a scratch ARM of the landed base whose bundle.json has "
                         "this sha256: bed-manifest completeness is judged on the base's "
                         "fields only, added fields are stamped as arm_added_fields")
    ap.add_argument("--emitter", default=None,
                    help="the REGISTERED emitter that wrote --instance (scripts/v63/emitters.py), "
                         "stamped into compile_provenance with --emitter-receipt")
    ap.add_argument("--emitter-receipt", type=Path, default=None,
                    help="the receipt that emitter wrote; its repo path and sha256 are stamped")
    ap.add_argument("--rd-pack-block", action="append", default=[], metavar="BLOCK",
                    help="record this pack block name in compile_provenance.rd_pack_blocks (an R&D emission's "
                         "request). Nothing is inlined or checked: a bundle at 6.3.48 or newer includes no pack. "
                         "Repeatable.")
    ap.add_argument("--master-snapshot", action="append", default=[], metavar="DOMAIN=SHA256",
                    help="schema v6.3.32+: ASSERT that this domain's `@current` references resolve to this "
                         "snapshot id (the recorded one when reproducing a landed artifact, else the live "
                         "CURRENT's); a different hash is REFUSED (compile.master_data.receipt_mismatch). "
                         "Never moves a resolution. Repeatable.")
    ap.add_argument("--masterdata-root", type=Path, default=None,
                    help="schema v6.3.32+: resolve master references against this content root instead of "
                         "references/masterdata/ (a scratch tree carrying a promote-written CURRENT, or a fixture "
                         "root). Every CURRENT check applies unchanged (compile.master_data.current_*).")
    ap.add_argument("--require-engine", metavar="KGSPIN_CORE_COMMIT", default=None,
                    help="compile only when the installed kgspin-core was installed from this full commit (refused "
                         "otherwise); the installed kgspin-core is used and recorded in compile_provenance.engine. "
                         "Without it, and without KGSPIN_BLUEPRINT_CORE_PINS set, the installed kgspin-core is used as well")
    ap.add_argument("--against", type=Path, default=None,
                    help="schema v6.3.23+: the predecessor the tuning-mode cop diffs this emission "
                         "against — an OVERRIDE (default: the instance's own content at git HEAD, "
                         "else its lineage predecessor: the record its bootstrap_edit header names, "
                         "else the nearest earlier landed version of its domain)")
    args = ap.parse_args(argv)
    global REQUIRE_ENGINE
    REQUIRE_ENGINE = args.require_engine

    predecessor: object = LANDED_PREDECESSOR
    if args.against is not None:
        predecessor = (yaml.safe_load(args.against.read_text(encoding="utf-8")), str(args.against))

    emitter = None
    if (args.emitter is None) != (args.emitter_receipt is None):
        print("REFUSING to compile: --emitter and --emitter-receipt go together")
        return 2
    if args.emitter is not None:
        from fnmatch import fnmatch

        from . import emitters as emitters_mod
        reg = emitters_mod.BY_NAME.get(args.emitter)
        if reg is None or reg is emitters_mod.RD_EMIT:
            print(f"REFUSING to compile: --emitter {args.emitter!r} is not a registered emitter "
                  "that stamps through the compiler "
                  f"({[e.name for e in emitters_mod.REGISTERED if e is not emitters_mod.RD_EMIT]})")
            return 2
        receipt = args.emitter_receipt.resolve()
        try:
            rel = str(receipt.relative_to(emitters_mod.REPO))
        except ValueError:
            rel = ""
        if not receipt.is_file() or not any(fnmatch(rel, g) for g in reg.receipts):
            print(f"REFUSING to compile: {args.emitter_receipt} is not a receipt on disk under "
                  f"{list(reg.receipts)}")
            return 2
        emitter = {"name": reg.name, "receipt": rel,
                   "receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest()}

    if args.arm_of is not None and "references/bundles" in \
            str(args.output.resolve()).replace("\\", "/"):
        print(f"REFUSING to compile {args.instance.name} as an arm into {args.output}: "
              "an arm is scratch and never lands under references/bundles/.")
        return 2

    # A CompileError is a REFUSAL, not a crash: it carries the rule that stopped
    # the compile, and a reader who has to find that sentence inside a traceback
    # reads the traceback instead. `land_instance.py` and `land_compiled.py`
    # already answer this way (`REFUSING to land ...`, exit 2); this makes the
    # compile match, so a refusal looks the same wherever the chain refuses.
    try:
        result = compile_instance(args.instance, arm_of=args.arm_of, emitter=emitter,
                                  rd_pack_blocks=tuple(args.rd_pack_block),
                                  amendment_predecessor=predecessor,
                                  master_snapshot=master_ref_mod.parse_explicit(args.master_snapshot),
                                  **({"masterdata_root": args.masterdata_root}
                                     if args.masterdata_root is not None else {}))
    except CompileError as exc:
        print(f"REFUSING to compile {args.instance.name}: {exc}")
        print(f"  no output written to {args.output}")
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(result.to_json(), encoding="utf-8")

    artifact = json.loads(args.output.read_text(encoding="utf-8"))
    source = yaml.safe_load(args.instance.read_text(encoding="utf-8"))
    problems = _assert_carried(artifact, source)

    print(f"wrote {args.output}")
    print(f"  source_digest {artifact['compile_provenance']['source_digest']}")
    _prov = artifact["compile_provenance"]
    print("  pack receipt  " + (f"{_prov['pack_receipt']} sha256 {_prov['pack_receipt_sha256']} (recorded)"
                                if "pack_receipt_sha256" in _prov else
                                "not recorded"))
    if args.arm_of is not None:
        added = artifact["compile_provenance"]["arm_added_fields"]
        print(f"  ARM of {args.arm_of} · {len(added)} added field(s) exempt from the "
              "bed manifest: " + (", ".join(added) or "none"))
        findings = artifact["compile_provenance"].get("tuning_mode_findings") or {}
        if findings:
            print("  SCRATCH ARM — tuning-mode cop findings recorded, not refused (a scratch "
                  "arm may carry them; land_compiled.py refuses this artifact): "
                  + "; ".join(f"{k} {len(v)}: " + ", ".join(e["leaf"] for e in v)
                              for k, v in findings.items()))
    print(f"  types {len(artifact['evidence_weights'])} "
          f"({artifact['evidence_weights_basis']}) · "
          f"rels {len(artifact['relationships'])} · "
          + (f"list fields {sum(1 for k in artifact['list_fields'] if '__' not in k)} (core's list layer)"
             if "list_fields" in artifact else
             f"refs {(artifact.get('linguistic_packs') or artifact.get('linguistic_pack'))['refs_resolved']}"))
    protagonist = artifact.get("protagonist") or {}
    tokens = sum(len(e["tokens"]) for e in protagonist.get("self_reference") or ())
    print(f"  protagonist {protagonist.get('declaration_type')} · "
          f"self_reference {tokens} tokens")
    pack_block = artifact.get("linguistic_pack") or artifact.get("linguistic_packs") or {}
    included = pack_block.get("included") or []
    print(f"  pack {pack_block.get('name') or pack_block.get('pinned')} {pack_block.get('version') or ''} INCLUDED "
          + ", ".join(f"{n} ({len(pack_block['vocabulary'][n])})" for n in included))
    print(f"  vocabulary_digest {pack_block.get('vocabulary_digest')}")
    if result.pack_resolution:
        print(f"  pack file        {result.pack_resolution}")
    # v6.3.2 blocks, printed so a compile RUN says whether they arrived — the
    # per-block assertions above are silent on success, and a demo transcript
    # that shows only "no problems" cannot distinguish carried from absent.
    ont = artifact.get("ontology") or {}
    lists = ont.get("effective_lists") or {}
    print(f"  v6.3.2 suppress {len(ont.get('suppress') or ())} entries · "
          f"span_completion {sum(1 for b in lists.values() if 'span_completion' in b)}"
          f"/{len(lists)} types · "
          f"confidence_floor {sum(1 for b in lists.values() if 'confidence_floor' in b)}"
          f"/{len(lists)} types")
    rels = artifact.get("relationships") or {}
    print("         rel blocks " + " · ".join(
        f"{b} {sum(1 for r in rels.values() if b in r)}/{len(rels)}"
        for b in REL_V632_BLOCKS))
    # v6.3.3 lever CONTENT, printed WITH ITS TOKEN COUNTS for the same reason
    # one level down. "the lever is enabled" was true of all three of these
    # through v6.3.2 and none of them refused a single binding in 257 measured
    # cells, because the list they consult was empty. A run that prints
    # `generic_noun_lexicon 6/6 rels, 66 tokens` says the thing that was missing;
    # `precision 6/6` said only that a block arrived.
    def _lists(lever, field):
        found = [_precision_list(r.get("precision"), lever, field) for r in rels.values()]
        carried = [x for x in found if x is not None]
        return len(carried), sum(len(x) for x in carried)
    print("         lever content " + " · ".join(
        f"{field} {n}/{len(rels)} rels, {tokens} entries"
        for lever, field in PRECISION_CONTENT_LISTS
        for n, tokens in [_lists(lever, field)]))
    # v6.3.7 — the CUE SETS and the multi-role ANCHOR ROLES, printed with their
    # numbers for exactly the reason the lever content above is: "the predicate
    # has a cue block" was the claim, and a cue block with a threshold nothing
    # can reach is the same no-op the empty lexicons were. A run that prints
    # `offers 8 tokens, threshold 1.0, available mass 4.6` says the thing that
    # matters; `cues 1/6` says only that a block arrived.
    for rel, block in cues_mod.blocks(source):
        block = block if isinstance(block, dict) else {}
        print(f"  v6.3.7 cues {rel}: {len(block.get('tokens') or ())} tokens · "
              f"threshold {block.get('threshold')} · available mass "
              f"{cues_mod.available_mass(source, rel):g} · vector sha "
              f"{conformance.cue_vector_digest(source, rel)[:16]}")
    for where, predicate, weight in roles_mod.triggers(source):
        print(f"         trigger role {where} -> {predicate} @ {weight}")
    flagged = sorted(cues_mod.type_signature_pairs(source))
    if flagged:
        print("         type_signature " + " · ".join(
            f"{rel} {sorted(cues_mod.type_signature_pairs(source)[rel])}"
            for rel in flagged))
    for warning in result.warnings:
        print(f"  WARN {warning}")
    for problem in problems:
        print(f"  FAILED ASSERTION {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
