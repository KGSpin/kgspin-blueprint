#!/usr/bin/env python3
"""THE BED SCENARIO MANIFEST — every field of a conformance-bed bundle, and the
passage(s) that trigger it.

    python3 -m scripts.v63.bed_manifest build --instance <landed instance yaml>
                                              [--coverage <markdown out>]
    python3 -m scripts.v63.bed_manifest check --instance <landed instance yaml>

WHAT A BED IS. A conformance bed (a "lorem ipsum" bed) is a synthetic domain in
which every engine-read field has a trigger BY CONSTRUCTION: one passage per
scenario, engineered so one mechanism must fire. A real document does not
guarantee that a field's mechanism is present, so a flat read on real text cannot
be told from a field that was never exercised. The bed is how the two are told
apart, and this manifest is the bed's completeness receipt.

WHY A MANIFEST AND NOT A BLOCK IN THE BUNDLE. The
bundle CONSUMES the manifest; it does not carry it. Schema v6.3.9 has no slot for
scenario tags, and a new top-level key would be a schema version. More to the
point, the passages belong to the bed and change on the bed's cadence — a catalogue
rewrite must not be a bundle emission.

THE CONTRACT, in three lines:
  * `fields(doc)` enumerates the bundle's fields. It is the ONE definition of
    "field" the compile check, the build and the coverage table all use.
  * every field has a manifest entry. An entry is TAGGED (>= 1 passage) or
    PENDING (none yet). PENDING SATISFIES THE COMPILE, and the runner refuses to
    grade a PENDING field — so an incomplete catalogue is visible and legal, and a
    field nobody listed is neither.
  * `scripts/v63/compile_v63.py` refuses an instance whose bed manifest is
    missing an entry for any field, naming the fields. It finds the manifest by
    the instance's `identity.name` under `references/beds/`; a domain with no bed
    directory is not a bed and is not checked.

FIELD IDS ARE BUNDLE READ PATHS. `evidence_weights.<TYPE>.<family>.value`,
`relationships.<REL>.cues.tokens[<i>].weight` and
`relationships.<REL>.confidence_floor.<source>` are the paths the passage
manifest already uses, and they are the paths into the compiled `bundle.json`. A
type-scoped list is `ontology.effective_lists.<TYPE>.<slot>`, which is where the
engine reads it. Two kinds of field are not in the artifact and keep their
INSTANCE path: a parent-tier list (`ontology.<PARENT>.<slot>`, unioned into its
children at compile) and a master-data URI (DEPLOYMENT; bound at run time).

WHAT IS NOT A FIELD: prose (`definition`, `description`), identity, `status`,
`extraction_hints` (AGENTIC) and `sections` (genre-authored). None of them is a
lever, so none of them is graded.

THE TWO INPUTS OF A BUILD, and neither is typed into this file:
  the PASSAGE MANIFEST  the bed's passage roster and each field-arm passage's
                        fields, frozen into `references/beds/<bed>/receipts/`.
  the BED TAGS          `references/beds/<bed>/scenario-tags.yaml`, hand-authored:
                        the conformance passages' fields, the bundle-side fields a
                        field-arm passage also exercises, per-field notes, and the
                        disposition of every bundle-material requirement.
A tag naming a field the bundle does not have, or a passage the roster does not
have, is a REFUSAL — a tag grading nothing reads exactly like a tag that works.

ONE MORE THING THE BED OWNS, derived from the bed
tags and recorded in the manifest with a digest:
  the MASTER-DATA FILE  `references/beds/<bed>/master-data.json`, GENERATED from the
                        tags' `master_data_records`. kgspin-core reads master data
                        from a `--master-data` file bound as the `identity_snap`
                        service (scripts/spec/run_v63_extract.py::_load_master_data;
                        spine_bindings.py::identity_snap reads ctx.services["master_data"]),
                        keyed by the surface's NORMALIZED form — never from
                        bundle.json, which the schema says carries only the URI.
                        So the file IS the slot the engine reads, and the build
                        writes it in the shape and under the keys the runner accepts.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
import copy
import hashlib
import json
import subprocess
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if __package__:  # imported as part of a package: `scripts.v63` in a checkout, `kgspin_blueprint.scripts.v63` installed
    from . import code_reads as code_reads_mod
    from . import model_labels as model_labels_mod
    from . import phenomena_tags as phenomena_tags_mod
    from . import schema_floor
else:  # pragma: no cover - run as a file: put the checkout root on the import path
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from scripts.v63 import code_reads as code_reads_mod  # noqa: E402
    from scripts.v63 import model_labels as model_labels_mod  # noqa: E402
    from scripts.v63 import phenomena_tags as phenomena_tags_mod  # noqa: E402
    from scripts.v63 import schema_floor  # noqa: E402

BEDS = REPO / "references/beds"
SCHEMAS = REPO / "references/schemas"
MANIFEST_NAME = "manifest.json"
TAGS_NAME = "scenario-tags.yaml"
MASTER_DATA_NAME = "master-data.json"
FORMAT = 1

TAGGED = "TAGGED"
PENDING = "PENDING"
STATUS_VOCABULARY = {
    TAGGED: "At least one passage triggers the field. The runner grades it.",
    PENDING: ("No passage yet. Satisfies the compile; the runner REFUSES to grade it, "
              "so the gap is reported rather than read as flat."),
}
DIGEST_PLACEHOLDER = "PENDING"
WITHDRAWN = "WITHDRAWN"
WITHDRAWN_MEANING = ("No passage CAN exercise the field on this bed (the reason is on the entry). "
                     "Not graded and not PENDING: the gap is a ruling, not a missing passage.")
DELETED_FIELD = "DELETED_FIELD"
DELETED_FIELD_MEANING = ("The field was deleted from the bundle by a later version; the manifest's own instance does not "
                   "carry it (the reason is on the entry). Kept so earlier landed versions still compile. Not graded.")
#: a field the tuning workflow's spec arms that kgspin-core
#: REFUSES TO LOAD (the arm would create it: `cues` beside a `bind`, `protagonist_role` on an undirected predicate).
REFUSED_BY_CONTRACT = "REFUSED_BY_CONTRACT"
REFUSED_BY_CONTRACT_MEANING = ("The engine refuses to load an artifact that carries the field (the core test that pins "
                               "the refusal is on the entry). Not graded and not PENDING: a contract, not a missing "
                               "passage.")
KNOWN_STATUSES = {**STATUS_VOCABULARY, WITHDRAWN: WITHDRAWN_MEANING, DELETED_FIELD: DELETED_FIELD_MEANING,
                  REFUSED_BY_CONTRACT: REFUSED_BY_CONTRACT_MEANING}
ABSENT_IN_INSTANCE = "absent_in_instance"
ABSENT_READS_AS = "absent_reads_as"

_TYPE_LISTS = ("anchors", "keywords", "stoplist", "negation")
_TYPE_SCALARS = ("span_completion", "confidence_floor", "surface_policy", "model_label")
#: Schema 6.3.19's `relationships.<REL>.seats.<role>` levers.
_SEATS = ("subject", "object")
_PARENT_LISTS = ("stoplist", "keywords", "anchors", "negation")
_REL_SLOTS = ("subject_types", "object_types", "symmetric", "protagonist_role",
              "excludes", "relation_kind", "signal_strength", "anchors", "negation",
              "self_loop",
              "reading_order_first_seat",
              "embedded_master",
              "model_label",
              # Schema 6.3.30: the per-predicate cue fold.
              "cue_fold")
#: Schema 6.3.28's per-seat seat-prior seeding floor (`relationships.<REL>.seat_prior_seeding_floor.<seat>`): one
#: field per seat, written or declared absent (`absent_fields:`), at the id the tuning workflow's per-seat levers use.
_SEEDING_FLOOR = "seat_prior_seeding_floor"


class ManifestError(ValueError):
    """A manifest that cannot be built, or a bundle it does not cover."""


# -- cue tokens against anchor tokens ------

_TOKEN_STRIP_CHARS = ".,;:!?\"'()[]"
#: no default pack: the package ships no single-file language pack, so a `{ref:}` token is refused by name
PACK: Path | None = None


def token_key(surface: str) -> str:
    """A surface as core compares it for an anchor match."""
    return " ".join(t.strip(_TOKEN_STRIP_CHARS) for t in str(surface).lower().split())


def _resolver(pack: Path | str | None):
    """Token surfaces of a literal, a literal list or a `{ref:}` map (pack loaded once,
    on the first ref). Reads an instance and a compiled artifact alike."""
    index = None

    def surfaces(tokens: object) -> list[str]:
        nonlocal index
        if isinstance(tokens, dict):
            if __package__:
                from . import refs, uri as uri_mod
            else:  # pragma: no cover - run as a file
                from scripts.v63 import refs, uri as uri_mod
            if index is None:
                if pack is None:
                    raise ManifestError(f"token {tokens!r} is a `{{ref:}}`, and no pack file was given to resolve it "
                                        "(the package ships no default one)")
                index = refs.load_pack(pack)
            values, _problem = uri_mod.resolve(tokens.get("ref"), index)
            return [str(v) for v in values or ()]
        if isinstance(tokens, str):
            return [tokens]
        return [str(t) for t in tokens or ()]
    return surfaces


def anchor_index(doc: dict, pack: Path | str | None = PACK) -> dict[str, list[str]]:
    """Every token of EVERY predicate's anchor list, keyed as core compares it, to the
    lists that carry it."""
    surfaces = _resolver(pack)
    out: dict[str, list[str]] = {}
    for name, spec in ((doc or {}).get("relationships") or {}).items():
        for i, entry in enumerate((spec or {}).get("anchors") or ()):
            for surface in surfaces((entry or {}).get("tokens")):
                out.setdefault(token_key(surface), []).append(
                    f"relationships.{name}.anchors[{i}]")
    return out


def cue_anchor_collisions(doc: dict, pack: Path | str | None = PACK) -> list[str]:
    """Every cue token equal to a token of ANY predicate's anchor list.

    WHY ANY AND NOT ITS OWN: a passage written to carry a cue
    and exclude every anchor cannot do it when the cue string fires some predicate's
    anchor. It is ruled out for the whole bundle, so a later edit cannot reintroduce
    the defect v5 removes through a neighbour.
    """
    surfaces = _resolver(pack)
    anchors = anchor_index(doc, pack)
    out: list[str] = []
    for name, spec in ((doc or {}).get("relationships") or {}).items():
        cues = (spec or {}).get("cues")
        if not isinstance(cues, dict):
            continue
        for i, record in enumerate(cues.get("tokens") or ()):
            raw = record.get("token") if "token" in record else {"ref": record.get("ref")}
            for surface in surfaces(raw):
                for where in anchors.get(token_key(surface), ()):
                    out.append(f"relationships.{name}.cues.tokens[{i}] `{surface}` is an "
                               f"anchor token of {where}")
    return out


class RetiredRefs:
    """A bed tag that names a passage an ADOPTION retired is HISTORY, not a refusal (the lorem
    v32 pruning step (a); the `deleted_fields:` / `passages_at_deletion` precedent): the reference is skipped and recorded
    under the manifest's `retired_tag_refs` (emitted only when non-empty, so a manifest with no such reference keeps its
    bytes). A record keeps its LIVE passages; one left with none is recorded as emptied, unless a live passage still
    needs it. An id neither in the roster nor retired by an adoption is still a typo, and still refused."""

    def __init__(self, retired: dict[str, str], adopted: list[dict] | None = None):
        self.retired = retired
        self.adopted = adopted or []
        self.refs: dict[str, dict[str, int]] = {}
        self.fields: set[str] = set()
        self.emptied: list[str] = []
        self.kept_live: list[str] = []
        self._groups: dict[str, str] | None = None
        self._fields_of: dict[str, set[str]] = {}

    def skip(self, section: str, pid: str, field: str | None = None) -> bool:
        if pid not in self.retired:
            return False
        sec = self.refs.setdefault(section, {})
        sec[pid] = sec.get(pid, 0) + 1
        if field:
            self.fields.add(field)
        return True

    def groups(self) -> dict[str, str]:
        """retired id -> its roster `group`, read from the bytes its adopted roster records (lazily: only a route that
        claims nothing needs it)."""
        if self._groups is None:
            self._groups = {}
            for rec in self.adopted:
                if not rec.get("retired"):
                    continue
                doc = json.loads((REPO / rec["path"]).read_text(encoding="utf-8"))
                for row in doc.get("retired_passages") or ():
                    src = row.get("source") or {}
                    f = (src.get("files") or {}).get("expected.json") or {}
                    rev = src.get("commit")
                    if not (f.get("path") and rev):
                        continue
                    repo = src.get("repo")
                    cwd = REPO if repo in (None, "kgspin-blueprint") else REPO.parent / str(repo)
                    r = subprocess.run(["git", "-C", str(cwd), "show", f"{rev}:{f['path']}"], capture_output=True)
                    if r.returncode == 0:
                        try:
                            gold = json.loads(r.stdout)
                        except ValueError:
                            continue
                        self._groups[str(row["passage"])] = str(gold.get("group") or "")
                        self._fields_of[str(row["passage"])] = {str(f) for f in gold.get("fields_under_test") or ()}
        return self._groups

    def tagged_only_by_retired(self, fid: str) -> bool:
        """Whether a retired row tagged `fid` (by a bed tag skipped here, or by its own `fields_under_test`)."""
        if fid in self.fields:
            return True
        self.groups()
        return any(fid in fs for fs in self._fields_of.values())

    def block(self) -> dict | None:
        out: dict = {sec: dict(sorted(v.items())) for sec, v in sorted(self.refs.items())}
        if self.emptied:
            out["records_emptied"] = sorted(self.emptied)
        if self.kept_live:
            out["records_kept_by_a_live_tagger"] = sorted(self.kept_live)
        return out or None


def cue_tokens_block(doc: dict, tag_doc: dict, entries: dict, known: set[str],
                     problems: list[str], rr: "RetiredRefs | None" = None) -> dict | None:
    """The cue tokens the passages must carry, and the passages to rewrite.

    Every predicate's cue vector is recorded with the passages that exercise each
    token's weight. The tags' `cue_retargets:` name the tokens a version moved.
    Refused, each by name:
      - a retarget whose `to` is not the instance's token;
      - a passage that exercises a retargeted token and is not named for the rewrite
        (it would keep the old string);
      - any cue token that is an anchor token (`cue_anchor_collisions`).
    """
    predicates: dict[str, dict] = {}
    for name, spec in ((doc or {}).get("relationships") or {}).items():
        cues = (spec or {}).get("cues")
        if not isinstance(cues, dict):
            continue
        rows = []
        for i, record in enumerate(cues.get("tokens") or ()):
            fid = f"relationships.{name}.cues.tokens[{i}].weight"
            said = {"token": record["token"]} if "token" in record else {"ref": record.get("ref")}
            rows.append({"index": i, **said, "weight": record.get("weight"),
                         "passages": list((entries.get(fid) or {}).get("passages") or [])})
        predicates[name] = {"threshold": cues.get("threshold"), "tokens": rows}
    for collision in cue_anchor_collisions(doc):
        problems.append(f"cue_tokens: {collision}. A passage cannot carry this cue and "
                        "exclude the anchor.")
    retargets = []
    for record in tag_doc.get("cue_retargets") or ():
        name, index = str(record.get("predicate")), int(record.get("index") or 0)
        old, new = str(record.get("from") or ""), str(record.get("to") or "")
        passages = [str(p) for p in record.get("passages") or ()
                    if not (rr and rr.skip("cue_retargets", str(p)))]
        where = f"cue_retargets: {name}.cues.tokens[{index}]"
        rows = (predicates.get(name) or {}).get("tokens") or []
        if index >= len(rows):
            problems.append(f"{where} is not a cue token of the instance")
            continue
        if rows[index].get("token") != new:
            problems.append(f"{where} retargets to {new!r} and the instance carries "
                            f"{rows[index].get('token')!r}")
        if not old or old == new:
            problems.append(f"{where} names no token it moved from")
        problems.extend(f"{where}: {pid!r} is not in the passage roster"
                        for pid in passages if pid not in known)
        missed = [pid for pid in rows[index]["passages"] if pid not in passages]
        if missed:
            problems.append(f"{where}: {missed} exercise this token and are not named for "
                            "the rewrite")
        rows[index]["retargeted_from"] = old
        retargets.append({"predicate": name, "index": index, "from": old, "to": new,
                          "passages": passages,
                          "why": " ".join(str(record.get("why") or "").split())})
    if not predicates:
        return None
    return {"predicates": predicates, "retargets": retargets}


# -- the master-data file: the slot the engine reads for the identity registry ----

_DOTTED_ABBR = re.compile(r"(?<![\w.])(?:[A-Za-z]{1,2}\.){1,}[A-Za-z]{1,2}\.?(?![\w])")


def normalize_surface(surface: str) -> str:
    """The identity key kgspin-core's master-data step looks a surface up under.

    Reproduced from `kgspin_core/flow/spine_bindings.py::_normalize` (core 42d7018):
    punctuation dropped except the dots of a dotted abbreviation, whitespace
    collapsed, lower-cased. The runner WARNS on a record key that is not its own
    normalization and that key then never matches anything, so the build writes
    the key the step will compute rather than the surface as authored. A core check
    asks core's own function for the same keys.
    """
    kept = _DOTTED_ABBR.sub(lambda m: m.group(0).rstrip(".").replace(".", "\x00"), surface)
    return (re.sub(r"\s+", " ", re.sub(r"[^\w\s\x00]", "", kept))
            .strip().lower().replace("\x00", "."))


def calibrated_types(doc: dict) -> set[str]:
    """The domain types the instance declares `evidence_weights` for."""
    return {name for body in (doc.get("ontology") or {}).values() if isinstance(body, dict)
            for name, spec in body.items()
            if name.isupper() and isinstance(spec, dict) and "evidence_weights" in spec}


ALIAS_RECORD_V = (6, 3, 31)
ALIAS_RECORD_KEYS = ("id", "type", "source", "confidence", "surface", "common")
ALIAS_RECORDS_KEY = "master_data_aliases"
NULL_PRIOR_WEIGHT_V = (6, 3, 33)
NULL_PRIOR_WEIGHT_KEY = "null_prior_weight"


def master_data_records_for(tag_doc: dict, version: str | None) -> list[dict]:
    """The master list a build of an instance at `version` reads (and its manifest echoes)."""
    key = ALIAS_RECORDS_KEY if _version_key(version) >= ALIAS_RECORD_V else "master_data_records"
    return list(tag_doc.get(key) or [])


def _version_key(version: str | None) -> tuple[int, ...]:
    parts = str(version or "").strip().lstrip("v").split(".")
    return tuple(int(p) for p in parts) if parts and all(p.isdigit() for p in parts) else ()


def master_data_document(records: list[dict], *, bundle_name: str,
                         calibrated: set[str], version: str | None = None) -> dict:
    """The `--master-data` file for one bed, in the shape core's runner accepts.

    FROM SCHEMA 6.3.31 (an instance at 6.3.31 or above) the record shape is the master-record shape, read by core's embedded-master span
    stage: `_alias_document` below. Below it, the shape this docstring describes, unchanged, so every earlier
    bed's file rebuilds to its own bytes.

    `{records: {<normalized surface>: {id, type, source, surface, passage}}}` —
    `id` and `type` are what the step reads (`hit["type"]`, `hit.get("id")`);
    `source` names the marker (`master_data:<source>`); the rest is provenance the
    runner ignores. Refused: a duplicate key (two surfaces normalizing to one
    identity would silently keep the last), and a record whose type the bundle
    does not calibrate — core's runner DROPS such a record before the run,
    and in a bed a dropped record is a passage that can never fire.
    """
    if _version_key(version) >= ALIAS_RECORD_V:
        return _alias_document(records, bundle_name=bundle_name, calibrated=calibrated,
                               null_prior_weight=_version_key(version) >= NULL_PRIOR_WEIGHT_V)
    out: dict[str, dict] = {}
    problems: list[str] = []
    for r in records:
        entry, type_name = str(r.get("entry") or ""), str(r.get("type") or "")
        if not entry or not type_name:
            problems.append(f"master_data_records: {r!r} needs `type` and `entry`")
            continue
        key = normalize_surface(entry)
        if key in out:
            problems.append(f"master_data_records: {entry!r} and "
                            f"{out[key]['surface']!r} normalize to one key {key!r}")
            continue
        if type_name not in calibrated:
            problems.append(f"master_data_records: {entry!r} names type {type_name!r}, "
                            f"which the bundle declares no evidence_weights for; core's "
                            f"runner would drop it")
            continue
        out[key] = {"id": f"{bundle_name}:{type_name}:{entry}", "type": type_name,
                    "source": f"{bundle_name}-bed", "surface": entry,
                    "passage": str(r.get("passage") or "")}
    if problems:
        raise ManifestError("the master-data file cannot be built:\n  "
                            + "\n  ".join(problems))
    return {"artifact": "bed_master_data", "generator": "python3 -m scripts.v63.bed_manifest build",
            "bundle": bundle_name, "n_records": len(out), "records": out,
            "key": "kgspin_core.flow.spine_bindings._normalize(surface)"}


def _alias_document(records: list[dict], *, bundle_name: str, calibrated: set[str],
                    null_prior_weight: bool = False) -> dict:
    """Schema 6.3.31+ (the embedded-master claim): one record per ALIAS, keyed by core's
    `_normalize(surface)`, each EXACTLY `{id, type, source, confidence, surface, common}`. Aliases of one master
    share its `id`. Input: a `master_data_aliases` entry `{type, entry, passage, aliases: [{surface, common,
    common_reason?}]}` — `entry` names the master, and `common` is REQUIRED and boolean on every alias (core reads
    `alias.common` and never derives it; an absent one would be ledgered `alias_common_unreported`).
    `common_reason` and `passage` pass through in `provenance`, keyed like `records`, which core never reads.
    Refused: a missing `aliases` list, an alias without a boolean `common`, two aliases normalizing to one key,
    and a type the bundle does not calibrate (dropped by core). With `null_prior_weight` (a 6.3.33+ build) an alias's optional
    `null_prior_weight` (a number in [0, 1], never a boolean) is written into its record after `common`; outside [0, 1]
    or not a number is refused. Below 6.3.33 the key is ignored and the record keeps its exact six keys."""
    out: dict[str, dict] = {}
    provenance: dict[str, dict] = {}
    problems: list[str] = []
    for r in records:
        entry, type_name = str(r.get("entry") or ""), str(r.get("type") or "")
        aliases = r.get("aliases")
        if not entry or not type_name:
            problems.append(f"{ALIAS_RECORDS_KEY}: {r!r} needs `type` and `entry`")
            continue
        if not isinstance(aliases, list) or not aliases:
            problems.append(f"{ALIAS_RECORDS_KEY}: {entry!r} declares no `aliases` list; from schema 6.3.31 "
                            "every master lists its aliases, each with a boolean `common`")
            continue
        if type_name not in calibrated:
            problems.append(f"{ALIAS_RECORDS_KEY}: {entry!r} names type {type_name!r}, "
                            f"which the bundle declares no evidence_weights for; core's "
                            f"runner would drop it")
            continue
        for alias in aliases:
            surface = str((alias or {}).get("surface") or "") if isinstance(alias, dict) else ""
            common = alias.get("common") if isinstance(alias, dict) else None
            if not surface or not isinstance(common, bool):
                problems.append(f"{ALIAS_RECORDS_KEY}: {entry!r} alias {alias!r} needs `surface` and a "
                                "boolean `common`")
                continue
            key = normalize_surface(surface)
            if key in out:
                problems.append(f"{ALIAS_RECORDS_KEY}: {surface!r} and {out[key]['surface']!r} "
                                f"normalize to one key {key!r}")
                continue
            record = {"id": f"{bundle_name}:{type_name}:{entry}", "type": type_name,
                      "source": f"{bundle_name}-bed", "confidence": 1.0, "surface": surface,
                      "common": common}
            if null_prior_weight and NULL_PRIOR_WEIGHT_KEY in alias:
                w = alias[NULL_PRIOR_WEIGHT_KEY]
                if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0.0 <= float(w) <= 1.0:
                    problems.append(f"{ALIAS_RECORDS_KEY}: {entry!r} alias {surface!r} {NULL_PRIOR_WEIGHT_KEY} "
                                    f"{w!r} is not a number in [0, 1]")
                    continue
                record[NULL_PRIOR_WEIGHT_KEY] = float(w)
            out[key] = record
            provenance[key] = {"passage": str(r.get("passage") or ""),
                               **({"common_reason": str(alias["common_reason"])}
                                  if alias.get("common_reason") else {})}
    if problems:
        raise ManifestError("the master-data file cannot be built:\n  "
                            + "\n  ".join(problems))
    return {"artifact": "bed_master_data", "generator": "python3 -m scripts.v63.bed_manifest build",
            "bundle": bundle_name, "n_records": len(out), "records": out, "provenance": provenance,
            "record_keys": list(ALIAS_RECORD_KEYS),
            **({"optional_record_keys": [NULL_PRIOR_WEIGHT_KEY]}
               if any(NULL_PRIOR_WEIGHT_KEY in r for r in out.values()) else {}),
            "key": "kgspin_core.flow.spine_bindings._normalize(surface)"}


def master_data_dumps(document: dict) -> str:
    return json.dumps(document, indent=1, ensure_ascii=False) + "\n"


# -- the one definition of "field" -------------------------------------------

TYPED_LEAVES = {"precision/licensing_cue": ("enabled", "cue_window_tokens", "inversion_cues"),
                "anchors/bind": ("subject", "object", "role_types"),
                "precision/citation_shape_sieve": ("enabled", "reject_pattern"),
                "precision/generic_endpoint_sieve": ("enabled", "generic_noun_lexicon")}
TYPED_LEAVES_FROM = 29
SIEVE_LEAVES = ("precision/citation_shape_sieve", "precision/generic_endpoint_sieve")
SIEVE_LEAVES_FROM = 31

ENTRY_LEAVES = {"anchors": ("case", "birth", "birth_max_tokens", "match"), "keywords": ("case",),
                "stoplist": ("case", "zero_determiner")}  # anchors' birth / birth_max_tokens: 6.3.37
ENTRY_LEAVES_FROM = (6, 3, 36)
GRAMMAR_LEAVES_FROM = (6, 3, 46)
SCHEMA_ARCHIVE = REPO / "references" / "schemas"


def _schema_tuple(doc: dict) -> tuple[int, ...]:
    raw = str((doc.get("identity") or {}).get("bundle_schema_version") or "")
    try:
        return tuple(int(p) for p in raw.split("."))
    except ValueError:
        return ()


def grammar_leaves(doc: dict) -> dict[str, tuple[str, ...]] | None:
    """entry slot (schema path, `/`-separated) -> its writable sub-settings, from the instance's own schema version's
    entry grammar; None below GRAMMAR_LEAVES_FROM (the hand list applies) or when the archive holds no grammar."""
    if _schema_tuple(doc) < GRAMMAR_LEAVES_FROM:
        return None
    version = ".".join(str(x) for x in _schema_tuple(doc))
    path = SCHEMA_ARCHIVE / f"v{version}.entry-grammar.json"
    if not path.is_file():
        raise ManifestError(f"schema {version}: no entry grammar at {_rel(path)}; the entry leaves of a "
                            f">= {'.'.join(map(str, GRAMMAR_LEAVES_FROM))} instance are read from it")
    return _grammar_leaves(str(path))


@lru_cache(maxsize=4)
def _grammar_leaves(path: str) -> dict[str, tuple[str, ...]]:
    grammar = json.loads(Path(path).read_text(encoding="utf-8"))
    out: dict[str, tuple[str, ...]] = {}
    for g in grammar.get("slots") or ():
        refused = {next(iter(c["if"])) for c in g.get("conditionals") or ()
                   if c.get("then") == "refused" and isinstance(c.get("if"), dict) and len(c["if"]) == 1
                   and list(c["if"].values()) == ["*"]}
        names = [n for n in list(g.get("adornments") or {}) + list(g.get("fields") or {}) if n not in refused]
        out[g["path"].replace(".", "/")] = tuple(dict.fromkeys(names))
    return out


ABSENT_IN_ARM = "absent_in_arm"
_ARM_ABSENT_LISTS = ("anchors", "negation")


def absent_entry_leaves(doc: dict) -> dict[str, str]:
    """`{field id: slot}` of every grammar-declared sub-setting an anchor / negation entry of `doc` (a relationship's,
    an ontology parent tier's or a domain type's) leaves ABSENT (the ids `fields()` would list were the entry to write
    it). Empty below the entry grammar."""
    leaves = grammar_leaves(doc)
    if leaves is None:
        return {}
    full = copy.deepcopy(doc)

    def fill(entries, slot: str) -> None:
        for entry in entries if isinstance(entries, list) else ():
            if isinstance(entry, dict):
                for leaf in leaves.get(slot, ()):
                    if leaf != "bind":
                        entry.setdefault(leaf, None)
    for key in _ARM_ABSENT_LISTS:
        for spec in (full.get("relationships") or {}).values():
            if isinstance(spec, dict):
                fill(spec.get(key), f"relationships/<REL_NAME>/{key}")
        for body in (full.get("ontology") or {}).values():
            if not isinstance(body, dict):
                continue
            fill(body.get(key), f"ontology/<SPACY_TYPE>/{key}")
            for name, spec in body.items():
                if name.isupper() and isinstance(spec, dict):
                    fill(spec.get(key), f"ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/{key}")
    have = dict(fields(doc))
    return {fid: slot for fid, slot in fields(full) if fid not in have}


def _entry_leaf_ids(base: str, slot: str, entries, leaves, offset: int = 0) -> list[tuple[str, str]]:
    out = []
    for i, entry in enumerate(entries if isinstance(entries, list) else ()):
        for leaf in leaves:
            if isinstance(entry, dict) and leaf in entry:
                out.append((f"{base}[{offset + i}].{leaf}", slot))
    return out


def _entry_leaves(doc: dict) -> bool:
    raw = str((doc.get("identity") or {}).get("bundle_schema_version") or "")
    try:
        return tuple(int(p) for p in raw.split(".")) >= ENTRY_LEAVES_FROM
    except ValueError:
        return False


def _declared_bed(doc: dict) -> bool:
    """True when `doc` declares `identity.kind: conformance_bed` (the lorem bed does; no shipped example does)."""
    return (doc.get("identity") or {}).get("kind") == "conformance_bed"


def _typed_leaves(doc: dict) -> bool:
    """True when `doc` is a bed instance at or after TYPED_LEAVES_FROM (its containers are listed as typed leaves), or
    an instance declaring `identity.kind: conformance_bed` at schema GRAMMAR_LEAVES_FROM or later, whose schema
    declares those leaves as slots of their own (a bed whose `domain_version` carries no `-v<n>` line index, such as
    the lorem bed, is dated by its schema). Any other instance reads exactly as before."""
    n = _line_index((doc.get("identity") or {}).get("domain_version"))
    return (n is not None and n >= TYPED_LEAVES_FROM) or (
        _declared_bed(doc) and _schema_tuple(doc) >= GRAMMAR_LEAVES_FROM)


def _sieve_leaves(doc: dict) -> bool:
    """True when `doc` is a bed instance at or after SIEVE_LEAVES_FROM (its two precision sieves are typed leaves), or
    an instance declaring `identity.kind: conformance_bed` at schema GRAMMAR_LEAVES_FROM or later (see
    `_typed_leaves`)."""
    n = _line_index((doc.get("identity") or {}).get("domain_version"))
    return (n is not None and n >= SIEVE_LEAVES_FROM) or (
        _declared_bed(doc) and _schema_tuple(doc) >= GRAMMAR_LEAVES_FROM)


def _typed_key(doc: dict, key: str) -> bool:
    """Is the `TYPED_LEAVES` key `key` listed as typed leaves for this instance (its own floor for the sieves)."""
    return key in TYPED_LEAVES and _typed_leaves(doc) and (key not in SIEVE_LEAVES or _sieve_leaves(doc))


def leaf_map(doc: dict) -> dict[str, list[str]]:
    """container field id -> its typed-leaf field ids, for the containers `fields()` lists as leaves (empty before v29).
    A tag of the container is a tag of each leaf (the rule: the container's passages grade every leaf)."""
    if not _typed_leaves(doc):
        return {}
    out: dict[str, list[str]] = {}
    for fid, _slot in fields(doc):
        parts = fid.rsplit(".", 1)
        if len(parts) == 2 and (parts[0].endswith(".bind") or ".precision.licensing_cue" in parts[0]):
            if parts[1] in TYPED_LEAVES["anchors/bind"] + TYPED_LEAVES["precision/licensing_cue"]:
                out.setdefault(parts[0], []).append(fid)
        elif len(parts) == 2 and ".precision." in parts[0]:
            lever = parts[0].rsplit(".", 1)[1]
            if f"precision/{lever}" in SIEVE_LEAVES and _typed_key(doc, f"precision/{lever}") \
                    and parts[1] in TYPED_LEAVES[f"precision/{lever}"]:
                out.setdefault(parts[0], []).append(fid)
    return out


def _seat_choice_fields(block, base: str, slot: str) -> list[tuple[str, str]]:
    """Schema 6.3.45 `seat_choice` fields: `<base>.seat_choice.weights.<w>.value` (slot `<slot>/seat_choice/weights`) per
    weight cell, and `<base>.seat_choice.<key>` (slot `<slot>/seat_choice/<key>`) per other key it writes."""
    if not isinstance(block, dict):
        return []
    out = [(f"{base}.seat_choice.weights.{w}.value", f"{slot}/seat_choice/weights")
           for w, cell in (block.get("weights") or {}).items() if isinstance(cell, dict) and "value" in cell]
    out += [(f"{base}.seat_choice.{key}", f"{slot}/seat_choice/{key}") for key in block if key != "weights"]
    return out


def fields(doc: dict) -> list[tuple[str, str]]:
    """`(field id, schema slot)` for every field of one instance, in document order."""
    out: list[tuple[str, str]] = []
    ontology = doc.get("ontology") or {}
    for parent, body in ontology.items():
        if not isinstance(body, dict):
            continue
        for sugar in _PARENT_LISTS:
            if sugar in body:
                out.append((f"ontology.{parent}.{sugar}", f"ontology/<SPACY_TYPE>/{sugar}"))
        for name, spec in body.items():
            if not (name.isupper() and isinstance(spec, dict)):
                continue
            slot = "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>"
            for family, cell in (spec.get("evidence_weights") or {}).items():
                if family == "model_label_drop" and isinstance(cell, dict):
                    # a MAP label -> calibration cell, not a cell: one id per declared label, on the label slot
                    for label in sorted(k for k in cell if not str(k).endswith("__origins")):
                        out.append((f"evidence_weights.{name}.model_label_drop.{label}",
                                    f"{slot}/evidence_weights/model_label_drop/<LABEL>"))
                    continue
                out.append((f"evidence_weights.{name}.{family}.value",
                            f"{slot}/evidence_weights"))
                if isinstance(cell, dict) and "normalization" in cell:
                    out.append((f"evidence_weights.{name}.{family}.normalization",
                                f"{slot}/evidence_weights"))
            for key in _TYPE_LISTS + _TYPE_SCALARS:
                if key in spec:
                    out.append((f"ontology.effective_lists.{name}.{key}", f"{slot}/{key}"))
            derived = grammar_leaves(doc)
            if derived is not None:
                for key in _PARENT_LISTS:
                    parent_entries = body.get(key) if isinstance(body.get(key), list) else []
                    # a parent-tier entry flows into each child's effective list ahead of the child's own entries:
                    # the concrete id is the child's, the slot is the PARENT tier's
                    out += _entry_leaf_ids(f"ontology.effective_lists.{name}.{key}", f"ontology/<SPACY_TYPE>/{key}",
                                           parent_entries, derived.get(f"ontology/<SPACY_TYPE>/{key}", ()))
                    out += _entry_leaf_ids(f"ontology.effective_lists.{name}.{key}", f"{slot}/{key}",
                                           spec.get(key), derived.get(f"{slot}/{key}", ()),
                                           offset=len(parent_entries))
            elif _entry_leaves(doc):
                for key, leaves in ENTRY_LEAVES.items():
                    offset = len(body.get(key) or ()) if isinstance(body.get(key), list) else 0
                    for i, entry in enumerate(spec.get(key) or () if isinstance(spec.get(key), list) else ()):
                        for leaf in leaves:
                            if isinstance(entry, dict) and leaf in entry:
                                out.append((f"ontology.effective_lists.{name}.{key}[{offset + i}].{leaf}",
                                            f"{slot}/{key}"))
            if "master_data" in spec:
                out.append((f"ontology.{parent}.{name}.master_data", f"{slot}/master_data"))
    if "suppress" in ontology:
        out.append(("ontology.suppress", "ontology/suppress"))
    derived = grammar_leaves(doc)
    if derived is not None:
        out += _entry_leaf_ids("ontology.suppress", "ontology/suppress", ontology.get("suppress"),
                               derived.get("ontology/suppress", ()))
        protagonist = doc.get("protagonist") or {}
        out += _entry_leaf_ids("protagonist.self_reference", "protagonist/self_reference",
                               protagonist.get("self_reference") if isinstance(protagonist, dict) else None,
                               derived.get("protagonist/self_reference", ()))

    for rel, spec in (doc.get("relationships") or {}).items():
        if not isinstance(spec, dict):
            continue
        base, slot = f"relationships.{rel}", "relationships/<REL_NAME>"
        for key in _REL_SLOTS:
            if key in spec:
                out.append((f"{base}.{key}", f"{slot}/{key}"))
        typed = _typed_leaves(doc)
        if derived is not None:
            out += _entry_leaf_ids(f"{base}.anchors", f"{slot}/anchors", spec.get("anchors"),
                                   tuple(x for x in derived.get(f"{slot}/anchors", ()) if x != "bind"))
            out += _entry_leaf_ids(f"{base}.negation", f"{slot}/negation", spec.get("negation"),
                                   derived.get(f"{slot}/negation", ()))
        for i, entry in enumerate(spec.get("anchors") or ()):
            if isinstance(entry, dict) and "bind" in entry:
                if typed and isinstance(entry["bind"], dict):
                    for leaf in TYPED_LEAVES["anchors/bind"]:
                        if leaf in entry["bind"]:
                            out.append((f"{base}.anchors[{i}].bind.{leaf}", f"{slot}/anchors/bind/{leaf}"))
                    continue
                out.append((f"{base}.anchors[{i}].bind", f"{slot}/anchors/bind"))
        for lever, block in (spec.get("precision") or {}).items():
            if typed and _typed_key(doc, f"precision/{lever}") and isinstance(block, dict):
                for leaf in TYPED_LEAVES[f"precision/{lever}"]:
                    if leaf in block:
                        out.append((f"{base}.precision.{lever}.{leaf}", f"{slot}/precision/{lever}/{leaf}"))
                continue
            out.append((f"{base}.precision.{lever}", f"{slot}/precision/{lever}"))
        map_flags = _map_formation_slots(str((doc.get("identity") or {}).get("bundle_schema_version") or ""))
        for flag, value in (spec.get("formation") or {}).items():
            if flag in map_flags and isinstance(value, dict):
                # A formation slot the instance's own schema declares as `map DOMAIN_TYPE -> ...`
                # (schema v6.3.26 `co_member_pairs`) is ONE FIELD PER CELL (relationship x entity
                # type), because a cell is the arm the tuning workflow sweeps; the same id a declared-absent
                # cell is tagged under (`absent_fields:`), so landing a cell keeps its entry's name.
                # Read off the archive's `value:` line, never off a slot name.
                for type_id in value:
                    out.append((f"{base}.formation.{flag}.{type_id}", f"{slot}/formation/{flag}"))
                continue
            out.append((f"{base}.formation.{flag}", f"{slot}/formation/{flag}"))
        # Schema 6.3.19 seat levers: one field per (seat, lever), and one per floor CELL (a cell keyed by the
        # seat's own type is the arm the tuning workflow sweeps; the ids are the tuning workflow's `relationships.<R>.seats....`).
        for seat in _SEATS:
            levers = ((spec.get("seats") or {}).get(seat) or {}) if isinstance(spec.get("seats"), dict) else {}
            if "dominance_ratio" in levers:
                out.append((f"{base}.seats.{seat}.dominance_ratio", f"{slot}/seats/{seat}/dominance_ratio"))
            for type_id in (levers.get("confidence_floor") or {}):
                out.append((f"{base}.seats.{seat}.confidence_floor.{type_id}",
                            f"{slot}/seats/{seat}/confidence_floor"))
        # Schema 6.3.31: one field per genre override of the embedded-master flag.
        for genre in (spec.get("embedded_master_by_genre") or {}) \
                if isinstance(spec.get("embedded_master_by_genre"), dict) else ():
            out.append((f"{base}.embedded_master_by_genre.{genre}", f"{slot}/embedded_master_by_genre"))
        floor_ = spec.get(_SEEDING_FLOOR)
        if isinstance(floor_, dict):
            for seat in _SEATS:
                if seat in floor_:
                    out.append((f"{base}.{_SEEDING_FLOOR}.{seat}", f"{slot}/{_SEEDING_FLOOR}/{seat}"))
        cues = spec.get("cues")
        if isinstance(cues, dict):
            if "threshold" in cues:
                out.append((f"{base}.cues.threshold", f"{slot}/cues/threshold"))
            for i, _record in enumerate(cues.get("tokens") or ()):
                # A declared conformance bed lists the weight as its own leaf; any other instance as before
                out.append((f"{base}.cues.tokens[{i}].weight",
                            f"{slot}/cues/tokens/weight" if _declared_bed(doc) else f"{slot}/cues/tokens"))
                # Item (2): a token's `stem` is a swept field of the tuning workflow's spec
                # (`relationships.<p>.cues.tokens[i].stem`); enumerated where the record writes it
                if isinstance(_record, dict) and "stem" in _record:
                    out.append((f"{base}.cues.tokens[{i}].stem", f"{slot}/cues/tokens/stem"))
                # From 6.3.46 (grammar-derived leaves): the record's literal `token` is a swept field too
                if derived is not None and isinstance(_record, dict) and "token" in _record:
                    out.append((f"{base}.cues.tokens[{i}].token", f"{slot}/cues/tokens/token"))
        floor = spec.get("confidence_floor")
        if isinstance(floor, dict):
            for source in floor:
                out.append((f"{base}.confidence_floor.{source}",
                            f"{slot}/confidence_floor"))
        elif "confidence_floor" in spec:
            out.append((f"{base}.confidence_floor", f"{slot}/confidence_floor"))
        # Schema 6.3.35: the relationship collapse's per-producer
        # weights, one field per producer cell's `value` (its `lineage` is BOOTSTRAP_ONLY). No instance before the
        # collapse arm writes them, so every earlier field list keeps its ids.
        for producer, cell in (spec.get("evidence_weights") or {}).items():
            if isinstance(cell, dict) and "value" in cell:
                out.append((f"{base}.evidence_weights.{producer}.value", f"{slot}/evidence_weights"))
        out += _seat_choice_fields(spec.get("seat_choice"), base, slot)
        if "contradictors" in spec:
            out.append((f"{base}.contradictors", f"{slot}/contradictors"))

    # Schema 6.3.45: the relationship defaults' seat choice, the same fields at the top level
    defaults = doc.get("relationship_defaults")
    if isinstance(defaults, dict):
        out += _seat_choice_fields(defaults.get("seat_choice"), "relationship_defaults", "relationship_defaults")

    if "gliner_label_mode" in doc:
        out.append(("gliner_label_mode", "gliner_label_mode"))

    factors = doc.get("embedded_master_factors")
    if isinstance(factors, dict):
        for name in ("naked_bound", "common_alias_penalty", "tail_common_penalty"):
            if name in factors:
                out.append((f"embedded_master_factors.{name}", f"embedded_master_factors/{name}"))
        for genre, body in (factors.get("by_genre") or {}).items() \
                if isinstance(factors.get("by_genre"), dict) else ():
            for name in (body or {}) if isinstance(body, dict) else ():
                out.append((f"embedded_master_factors.by_genre.{genre}.{name}", "embedded_master_factors/by_genre"))

    # Schema 6.3.42 `list_vote` (top level):
    # one field per declared lever cell's `value` (its `lineage` is BOOTSTRAP_ONLY). The landed base writes none (it
    # reads the compiler-filled bootstrap); the list-vote arm declares `min_margin`, so every earlier manifest keeps its
    # bytes.
    vote = doc.get("list_vote")
    if isinstance(vote, dict):
        for name, cell in vote.items():
            if isinstance(cell, dict) and "value" in cell:
                out.append((f"list_vote.{name}", f"list_vote/{name}"))

    model = doc.get("relation_model")
    if isinstance(model, dict):
        for name, value in model.items():
            if not isinstance(value, (dict, list)):
                out.append((f"relation_model.{name}", f"relation_model/{name}"))

    ner = doc.get("ner_models")
    if isinstance(ner, dict):
        for key in ("merge", "models"):
            if key in ner:
                out.append((f"ner_models.{key}", f"ner_models/{key}"))

    protagonist = doc.get("protagonist") or {}
    for key in ("declaration_type", "self_reference"):
        if key in protagonist:
            out.append((f"protagonist.{key}", f"protagonist/{key}"))
    resolution = doc.get("identity_resolution")
    if isinstance(resolution, dict):
        for key in ("dominance_ratio", "recency_window_sentences"):
            if key in resolution:
                out.append((f"identity_resolution.{key}", f"identity_resolution/{key}"))
        for family, cell in (resolution.get("families") or {}).items():
            if isinstance(cell, dict) and "weight" in cell:
                out.append((f"identity_resolution.families.{family}.weight",
                            f"identity_resolution/families/{family}/weight"))
        def _prior(record: object, fid: str, slot: str) -> None:
            if not isinstance(record, dict):
                return
            for key in ("arm", "weight_source"):
                if key in record:
                    out.append((f"{fid}.{key}", f"{slot}/{key}"))
            if isinstance(record.get("weight"), dict) and "value" in record["weight"]:
                out.append((f"{fid}.weight.value", f"{slot}/weight"))
        _prior(resolution.get("null_prior"), "identity_resolution.null_prior", "identity_resolution/null_prior")
        for genre, record in (resolution.get("null_prior_by_genre") or {}).items() \
                if isinstance(resolution.get("null_prior_by_genre"), dict) else ():
            _prior(record, f"identity_resolution.null_prior_by_genre.{genre}",
                   "identity_resolution/null_prior_by_genre/<GENRE_ID>")
    # Schema v6.3.13 `gliner_label_aliases` — one field per aliased TYPE, because the
    # tuning measures a type's label texts as one arm. Absent from every earlier
    # instance, so their manifests do not move.
    for type_id in (doc.get("gliner_label_aliases") or {}):
        out.append((f"gliner_label_aliases.{type_id}", "gliner_label_aliases"))
    # Schema v6.3.14 `sections.<SECTION_NAME>.key_value_templates` — one field per
    # template KEY (a key's template is one arm). Absent from every earlier
    # instance, so their manifests do not move.
    for section, body in (doc.get("sections") or {}).items():
        for key in ((body or {}).get("key_value_templates") or {}) if isinstance(body, dict) else ():
            out.append((f"sections.{section}.key_value_templates.{key}",
                        "sections/<SECTION_NAME>/key_value_templates"))
    return out


def field_ids(doc: dict) -> list[str]:
    return [fid for fid, _ in fields(doc)]


# -- the compile check ---------------------------------------------------------

def manifest_path(doc: dict, beds: Path = BEDS) -> Path:
    name = str((doc.get("identity") or {}).get("name") or "")
    return Path(beds) / name / MANIFEST_NAME


def load(path: Path | str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def missing_entries(doc: dict, manifest: dict, *, base_doc: dict | None = None) -> list[str]:
    """Fields of `doc` with NO manifest entry. PENDING is an entry.

    With `base_doc` (an ARM, see `resolve_arm_base`), only fields the base also has
    are judged; the leaves the arm adds are `arm_added_fields` and exempt.
    """
    entries = manifest.get("fields") or {}
    judged = set(field_ids(base_doc)) if base_doc is not None else None
    return [fid for fid in field_ids(doc)
            if fid not in entries and (judged is None or fid in judged)]


#
# A list-membership scenario builds its PRESENT arm as base instance + one token. The
# token ADDS a field (`relationships.<p>.cues.tokens[<n>].weight`) that no manifest
# lists, and it should not have to: an arm is scratch — never landed, never
# registered — and is stamped in `compile_provenance` as an arm OF A BASE DIGEST.
#
# THE BASE IS A LANDED RECORD, found by digest. `arm_of` is the sha256 of a landed
# `references/bundles/compiled/<name>/bundle.json`; its `compile_provenance.
# source_digest` names the landed instance the base was compiled from. A digest that
# chains to no landed object is refused: an exemption measured against bytes no
# repository holds is an exemption nobody can check.

COMPILED = REPO / "references/bundles/compiled"
DOMAINS = REPO / "references/bundles/domains"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def arm_added_fields(doc: dict, base_doc: dict) -> list[str]:
    """Fields of the arm the base does not have, in the arm's document order."""
    base = set(field_ids(base_doc))
    return [fid for fid in field_ids(doc) if fid not in base]


def resolve_arm_base(arm_of: str, *, compiled: Path = COMPILED,
                     domains: Path = DOMAINS) -> tuple[dict, Path, Path]:
    """`(base instance doc, base instance path, base artifact path)` for a base digest."""
    if not isinstance(arm_of, str) or not _SHA256.match(arm_of):
        raise ManifestError(f"--arm-of {arm_of!r} is not a full sha256 (64 lower-case hex) "
                            "of a landed compiled bundle.json")
    artifact = next((p for p in sorted(Path(compiled).glob("*/bundle.json"))
                     if hashlib.sha256(p.read_bytes()).hexdigest() == arm_of), None)
    if artifact is None:
        raise ManifestError(f"--arm-of {arm_of[:16]}…: no landed compiled bundle.json under "
                            f"{_rel(Path(compiled))} has that sha256. An arm is an arm of a "
                            "LANDED base.")
    source_digest = (json.loads(artifact.read_text(encoding="utf-8"))
                     .get("compile_provenance") or {}).get("source_digest")
    # compile_v63's formula: sha256(instance yaml text as utf-8)[:16].
    instance = next((p for p in sorted(Path(domains).rglob("*.yaml"))
                     if source_digest and hashlib.sha256(
                         p.read_text(encoding="utf-8").encode("utf-8")
                     ).hexdigest()[:16] == source_digest), None)
    if instance is None:
        raise ManifestError(f"--arm-of {arm_of[:16]}… is {_rel(artifact)}, but no landed "
                            f"instance under {_rel(Path(domains))} has its source_digest "
                            f"{source_digest!r}.")
    return yaml.safe_load(instance.read_text(encoding="utf-8")) or {}, instance, artifact


def extra_entries(doc: dict, manifest: dict) -> list[str]:
    """Manifest entries naming a field `doc` does not have (a DELETED_FIELD entry names one on
    purpose, and so does a declared-absent cell, `absent_in_instance`, and a REFUSED_BY_CONTRACT field: the engine
    refuses to load an artifact that carries it, so no instance can)."""
    present = set(field_ids(doc))
    return [fid for fid, e in (manifest.get("fields") or {}).items()
            if fid not in present and (e or {}).get("status") not in (DELETED_FIELD, REFUSED_BY_CONTRACT)
            and not (e or {}).get(ABSENT_IN_INSTANCE)]


def malformed_entries(manifest: dict) -> list[str]:
    """Entries whose status is outside the vocabulary, or disagrees with their passages.

    The vocabulary is the one the MANIFEST declares (`status_vocabulary`, written by the
    build), bounded by `KNOWN_STATUSES`: a manifest may not declare a status this module
    does not know, and an entry may not carry one its manifest does not declare. A
    WITHDRAWN entry has no passages and a non-empty `withdrawn_reason`.
    """
    out = []
    declared = manifest.get("status_vocabulary")
    vocabulary = (STATUS_VOCABULARY if declared is None
                  else {k: v for k, v in declared.items() if k in KNOWN_STATUSES})
    for status in sorted(set(declared or ()) - set(KNOWN_STATUSES)):
        out.append(f"status_vocabulary declares {status!r}, which is not one of "
                   f"{sorted(KNOWN_STATUSES)}")
    for fid, entry in (manifest.get("fields") or {}).items():
        status = (entry or {}).get("status")
        passages = (entry or {}).get("passages")
        if status not in vocabulary:
            out.append(f"{fid}: status {status!r} is not one of {sorted(vocabulary)}")
        elif not isinstance(passages, list):
            out.append(f"{fid}: passages is {type(passages).__name__}, not a list")
        elif (status == TAGGED) != bool(passages):
            out.append(f"{fid}: status {status} with {len(passages)} passage(s)")
        elif not set((entry or {}).get("carried_passages") or ()) <= set(passages):
            out.append(f"{fid}: carried_passages names a passage the entry does not list")
        elif status == WITHDRAWN and not " ".join(
                str((entry or {}).get("withdrawn_reason") or "").split()):
            out.append(f"{fid}: status WITHDRAWN gives no withdrawn_reason")
        elif status == DELETED_FIELD and not " ".join(
                str((entry or {}).get("deleted_reason") or "").split()):
            out.append(f"{fid}: status DELETED_FIELD gives no deleted_reason")
        elif status == REFUSED_BY_CONTRACT and "::" not in str((entry or {}).get("core_test") or ""):
            out.append(f"{fid}: status REFUSED_BY_CONTRACT names no core test (`<file>::<test>`)")
    return out


def withdrawn_entries(manifest: dict) -> list[tuple[str, str]]:
    """(field, reason) for every WITHDRAWN entry, in manifest order."""
    return [(fid, " ".join(str(e.get("withdrawn_reason") or "").split()))
            for fid, e in (manifest.get("fields") or {}).items()
            if (e or {}).get("status") == WITHDRAWN]


# -- the build -------------------------------------------------------------------

def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _rel(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(REPO))
    except ValueError:  # pragma: no cover - a path outside the repo
        return str(path)


def _surfaces(version: str) -> dict[str, str]:
    path = SCHEMAS / f"v{version}.surface.json"
    if not path.is_file():
        raise ManifestError(f"no surface export for schema {version} at {_rel(path)}")
    return {slot: rec.get("surface") for slot, rec in
            json.loads(path.read_text(encoding="utf-8"))["slots"].items()}


@lru_cache(maxsize=None)
def _map_formation_slots(version: str) -> frozenset:
    """The `relationships.<REL_NAME>.formation` slots schema `version` declares as `map DOMAIN_TYPE -> ...`
    (empty for a version with no archive, or none such). Cached: `fields()` runs on every compile."""
    path = SCHEMAS / f"v{version}.yaml"
    if not version or not path.is_file():
        return frozenset()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    formation = (((raw.get("relationships") or {}).get("<REL_NAME>") or {}).get("formation") or {})
    return frozenset(name for name, node in formation.items() if isinstance(node, dict)
                     and " ".join(str(node.get("value") or "").split()).startswith("map DOMAIN_TYPE"))


@lru_cache(maxsize=None)
def _slots_declared_anywhere() -> frozenset:
    """Every slot any archived surface export declares (the typo test for `absent_fields:`). Cached."""
    return frozenset(slot for p in sorted(SCHEMAS.glob("v6.3.*.surface.json"))
                     for slot in json.loads(p.read_text(encoding="utf-8"))["slots"])


ABSENT_SET_ONCE_FROM = (6, 3, 46)


def _absent_surface_ok(surface: str | None, version: str) -> bool:
    if surface == "TUNABLE":
        return True
    try:
        at = tuple(int(x) for x in str(version).split("."))
    except ValueError:
        return False
    return surface == "BOOTSTRAP_ONLY" and at >= ABSENT_SET_ONCE_FROM


#: `_absent_cell`'s answer for a slot only a LATER archive than the instance's declares.
_LATER_SLOT = "a slot only a later schema declares"


def _absent_scalar_slot(parts: list[str], version: str) -> tuple[str | None, str | None] | None:
    """An arm-created leaf is measured as an arm, never
    written into the base instance. A predicate-scoped SCALAR slot (`relationships.<rel>.<slot path>`, e.g.
    `self_loop`, `reading_order_first_seat`, `formation.subject_typing_by_role`) declared absent. Accepted only
    when the instance's own schema declares the slot TUNABLE, its value is an enum or an integer, and it declares NO
    `bootstrap:` / `schema_default:` (absence is core's own reading, not a number the instance failed to write).
    `None` when the path is not such a slot, so the caller's map-cell rules and messages apply unchanged."""
    slot = "/".join(["relationships", "<REL_NAME>", *parts[2:]])
    surface = _surfaces(version).get(slot)
    if surface is None:
        return (None, _LATER_SLOT) if slot in _slots_declared_anywhere() else None
    if not _absent_surface_ok(surface, version):
        return None, f"resolves to slot {slot!r}, which schema {version} declares {surface}, not TUNABLE"
    node = yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8")) or {}
    for name in slot.split("/"):
        node = node.get(name) if isinstance(node, dict) else None
    node = node or {}
    value = " ".join(str(node.get("value") or "").split())
    if value.startswith("map DOMAIN_TYPE"):
        return None
    # the slot's value must LEAD with an enum or an integer (a slot like `subject_coreference` that also takes a type
    # name or a list still reads as unarmed when absent); a float or a map leads with neither and stays refused
    if not value.startswith(("enum ", "integer")):
        return None, (f"resolves to slot {slot!r}, whose value is {value!r}; only an enumerated or integer scalar "
                      "slot may be declared absent")
    if "bootstrap" in node or "schema_default" in node:
        return None, (f"resolves to slot {slot!r}, which declares a default; an instance writes a defaulted slot, "
                      "never declares it absent")
    return slot, None


def _absent_family_weight(doc: dict, parts: list[str], version: str) -> tuple[str | None, str | None]:
    """`evidence_weights.<TYPE>.<family>.value` where
    the instance's TYPE writes no entry for a family the schema's `evidence_family_defaults` declares with `scope:
    every_type` and a `value`. Core reads the absent entry as that family default, so the bed declares the field absent
    (reading as the default) rather than writing a new instance version (an arm's created leaf is never written into
    the base). Refused: an undeclared type, a family the schema does not default for every type."""
    type_id, family = parts[1], parts[2]
    declared = {name for _, name, _ in model_labels_mod.types(doc)}
    if type_id not in declared:
        return None, f"names {type_id!r}, which is not a declared domain type ({sorted(declared)})"
    raw = yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8")) or {}
    default = (raw.get("evidence_family_defaults") or {}).get(family)
    if not isinstance(default, dict) or default.get("scope") != "every_type" or default.get("value") is None:
        return None, (f"names family {family!r}, which schema {version}'s evidence_family_defaults does not default for "
                      "every type")
    slot = "ontology/<SPACY_TYPE>/<DOMAIN_TYPE>/evidence_weights"
    if _surfaces(version).get(slot) != "TUNABLE":
        return None, f"resolves to slot {slot!r}, which schema {version} does not declare TUNABLE"
    return slot, None


def _absent_cell(doc: dict, fid: str, version: str) -> tuple[str | None, str | None]:
    """`(slot, None)` when `fid` is a cell of a TUNABLE `map DOMAIN_TYPE -> ...` slot under a predicate
    of `doc` — `relationships.<rel>.<path>.<TYPE>` — else `(None, why)`; `(None, _LATER_SLOT)` when the
    instance's own schema does not declare the slot and a later archive does. The slot, its surface and its
    `value:` line are read from the archive `version` names; the predicate and the type from `doc`."""
    parts = fid.split(".")
    if len(parts) == 4 and parts[0] == "evidence_weights" and parts[3] == "value":
        return _absent_family_weight(doc, parts, version)
    if len(parts) == 3 and parts[0] == "relationships" and isinstance((doc.get("relationships") or {}).get(parts[1]),
                                                                       dict):
        scalar = _absent_scalar_slot(parts, version)
        if scalar is not None:
            return scalar
    if len(parts) < 4 or parts[0] != "relationships":
        return None, "is not a cell of a predicate-scoped map slot (`relationships.<rel>.<slot path>.<TYPE>`)"
    rel, type_id = parts[1], parts[-1]
    if not isinstance((doc.get("relationships") or {}).get(rel), dict):
        return None, f"names predicate {rel!r}, which the instance does not declare"
    if type_id in _SEATS:
        # SCHEMA 6.3.28: a SEAT member of a per-seat TUNABLE slot (`relationships.<rel>.seat_prior_seeding_floor.
        slot = "/".join(["relationships", "<REL_NAME>", *parts[2:]])
        surface = _surfaces(version).get(slot)
        if surface is None and slot in _slots_declared_anywhere():
            return None, _LATER_SLOT
        if not _absent_surface_ok(surface, version):
            return None, f"resolves to slot {slot!r}, which schema {version} declares {surface or 'nowhere'}, not TUNABLE"
        return slot, None
    declared = {name for _, name, _ in model_labels_mod.types(doc)}
    if type_id not in declared:
        scalar = _absent_scalar_slot(parts, version)
        if scalar is not None:
            return scalar
        return None, f"names {type_id!r}, which is not a declared domain type ({sorted(declared)})"
    slot = "/".join(["relationships", "<REL_NAME>", *parts[2:-1]])
    surface = _surfaces(version).get(slot)
    if surface is None and slot in _slots_declared_anywhere():
        return None, _LATER_SLOT
    if not _absent_surface_ok(surface, version):
        return None, f"resolves to slot {slot!r}, which schema {version} declares {surface or 'nowhere'}, not TUNABLE"
    node = yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8")) or {}
    for name in slot.split("/"):
        node = node.get(name) if isinstance(node, dict) else None
    value = " ".join(str((node or {}).get("value") or "").split())
    if not value.startswith("map DOMAIN_TYPE"):
        return None, f"resolves to slot {slot!r}, whose value is {value!r}, not a map keyed by DOMAIN_TYPE"
    return slot, None


def _retracted_names(version: str) -> set[str]:
    """Keys the schema RETRACTED inside a slot this line still declares."""
    raw = yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8")) or {}
    names = {str(r.get("role") if r.get("field") is None else r.get("field"))
             for r in ((raw.get("role_contract") or {}).get("retracted") or ())}
    names |= {str(d.get("key")) for d in
              ((raw.get("legacy_key_index") or {}).get("deprecated") or ())}
    return names


def _role_contract(version: str) -> dict:
    raw = yaml.safe_load((SCHEMAS / f"v{version}.yaml").read_text(encoding="utf-8")) or {}
    return raw.get("role_contract") or {}


def _empty_roles(version: str) -> set[str]:
    return {str(r.get("role")) for r in (_role_contract(version).get("roles") or ())
            if not r.get("fields")}


def _instance_slots(doc: dict) -> dict[str, int]:
    """How many times each schema slot pattern is instantiated in `doc`."""
    counts: dict[str, int] = {}

    def bump(pattern: str) -> None:
        counts[pattern] = counts.get(pattern, 0) + 1

    def walk(node: object, pattern: str) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item, pattern)
            return
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            if pattern == "ontology":
                child = "ontology/suppress" if key == "suppress" else "ontology/<SPACY_TYPE>"
            elif pattern == "ontology/<SPACY_TYPE>" and str(key).isupper():
                child = f"{pattern}/<DOMAIN_TYPE>"
            elif pattern == "relationships":
                child = "relationships/<REL_NAME>"
            elif pattern == "sections":
                # v6.3.14: a section is keyed by a genre section name.
                child = "sections/<SECTION_NAME>"
            else:
                child = f"{pattern}/{key}" if pattern else str(key)
            bump(child)
            if not child.endswith("/evidence_weights"):
                walk(value, child)

    walk(doc, "")
    return counts


UNLOADABLE = "unloadable_slots"
#: refused when the instance writes the slot; binds the newest landed instance only (like `unloadable_slots:`).
NOT_INSTANTIATED_SLOTS = "not_instantiated_slots"


def slot_coverage(doc: dict, version: str, unloadable: dict | None = None,
                  problems: list[str] | None = None, not_instantiated: dict | None = None) -> list[dict]:
    """Every engine-read schema slot, and whether this instance instantiates it."""
    surfaces = _surfaces(version)
    counts = _instance_slots(doc)
    retracted = _retracted_names(version)
    empty_roles = _empty_roles(version)
    # The multi-role LIST spelling of `anchors[].use` is legal only when the schema
    # supports a combination; with none, conformance refuses every list, so the slot
    # has no legal value at this version.
    no_combinations = not (_role_contract(version).get("combinations") or ())
    rows = []
    for slot, surface in surfaces.items():
        engine_read = surface == "TUNABLE" or (
            surface == "STRUCTURAL" and "/formation/" in slot) or (
            surface == "DEPLOYMENT" and slot.startswith("ontology/"))
        if not engine_read:
            continue
        parts = slot.split("/")
        n = counts.get(slot, 0)
        if set(parts) & retracted:
            status = "RETRACTED"
        elif parts[-1] in empty_roles and parts[-2] == "anchors":
            status = "EMPTY_BY_CONTRACT"
        elif parts[-1] == "use" and parts[-2] == "anchors" and no_combinations and not n:
            status = "NOT_LEGAL"
        else:
            status = "PRESENT" if n else "ABSENT"
        row = {"slot": slot, "surface": surface, "instances": n, "status": status}
        declared = (unloadable or {}).get(slot)
        if declared is not None:
            reason = " ".join(str((declared or {}).get("reason") or "").split())
            cite = " ".join(str((declared or {}).get("refused_by") or "").split())
            if n:
                (problems if problems is not None else []).append(
                    f"{UNLOADABLE}: {slot!r} is written {n} time(s) by the instance; a slot the engine refuses "
                    "cannot also be carried")
            elif not reason or not cite:
                (problems if problems is not None else []).append(
                    f"{UNLOADABLE}: {slot!r} needs both `reason` and `refused_by`")
            elif status == "ABSENT":
                row.update(status="NOT_LEGAL", not_legal_reason=reason, refused_by=cite)
        ruled = (not_instantiated or {}).get(slot)
        if ruled is not None:
            reason = " ".join(str((ruled or {}).get("reason") or "").split())
            by = " ".join(str((ruled or {}).get("ruled_by") or "").split())
            if n:
                (problems if problems is not None else []).append(
                    f"{NOT_INSTANTIATED_SLOTS}: {slot!r} is written {n} time(s) by the instance")
            elif not reason or not by:
                (problems if problems is not None else []).append(
                    f"{NOT_INSTANTIATED_SLOTS}: {slot!r} needs both `reason` and `ruled_by`")
            elif row["status"] == "ABSENT":
                row.update(status="NOT_INSTANTIATED", not_instantiated_reason=reason, ruled_by=by)
        rows.append(row)
    if not_instantiated and problems is not None:
        known = {r["slot"] for r in rows}
        problems.extend(f"{NOT_INSTANTIATED_SLOTS}: {slot!r} is not an engine-read slot of schema {version}"
                        for slot in not_instantiated if slot not in known)
    if unloadable and problems is not None:
        known = {r["slot"] for r in rows}
        problems.extend(f"{UNLOADABLE}: {slot!r} is not an engine-read slot of schema {version}"
                        for slot in unloadable if slot not in known)
    return rows


def route_flows(declared: dict | None, passage_doc: dict,
                problems: list[str], rr: "RetiredRefs | None" = None) -> tuple[dict | None, dict[str, str]]:
    """The flow each passage runs on, from the tags' `flows:` block.

    A passage runs on `flows.default` unless a route claims it. A route names a flow
    under `references/flows/` and the passage-manifest GROUPS it takes (a group
    `cue_claim_floor` claims every passage whose group is `cue_claim_floor/<...>`).
    Refused, each by name: a flow with no file (a route to nothing reads like a route
    that works), a route that claims no passage, a passage two routes claim.

    WHY THE BED OWNS THIS: a passage's exclusion
    can be unsatisfiable on one flow — the passages' "no H-module proposal" on lorem_deep —
    and the runner must be told which flow the grade is read under. Flow choice changes
    on the bed's cadence, not the bundle's, which is why it is not bundle content.
    """
    if not declared:
        return None, {}
    default = str(declared.get("default") or "")
    flows_dir = REPO / "references/flows"

    def flow_file(name: str) -> Path | None:
        path = flows_dir / f"{name}.FLOW-v6.3.yaml"
        if not path.is_file():
            problems.append(f"flows: {name!r} has no file at {_rel(path)}")
            return None
        return path

    default_path = flow_file(default)
    passage_flow: dict[str, str] = {}
    routes = []
    rows = list(passage_doc.get("passages") or ())
    roster = {str(p["passage"]) for p in rows}
    for route in declared.get("routes") or ():
        name, groups = str(route.get("flow") or ""), [str(g) for g in route.get("groups") or ()]
        listed = [str(p) for p in route.get("passages") or () if not (rr and rr.skip("flows", str(p)))]
        for pid in listed:
            if pid not in roster:
                problems.append(f"flows: route {name!r} lists {pid!r}, which is not in the "
                                "passage roster")
        path = flow_file(name)
        claimed = [str(p["passage"]) for p in rows
                   if any(str(p.get("group") or "").startswith(f"{g}/") for g in groups)
                   or str(p["passage"]) in listed]
        if not claimed:
            # a route whose passages an adoption retired (listed, or of its groups) is history, not a typo
            had_retired = rr is not None and (
                any(str(p) in rr.retired for p in route.get("passages") or ())
                or any(any(gr.startswith(f"{g}/") for g in groups) for gr in rr.groups().values()))
            if had_retired:
                rr.emptied.append(f"flows: route {name} (groups {groups})")
                continue
            problems.append(f"flows: route {name!r} (groups {groups}) claims no passage")
        for pid in claimed:
            if pid in passage_flow:
                problems.append(f"flows: {pid} is claimed by {passage_flow[pid]!r} and {name!r}")
            passage_flow[pid] = name
        routes.append({"flow": name, "path": _rel(path) if path else None,
                       "sha256": _sha256(path) if path else None, "groups": groups,
                       **({"listed": listed} if listed else {}),
                       "passages": claimed, "why": " ".join(str(route.get("why") or "").split())})
    for p in rows:
        own = str(p.get("flow") or "").split("@", 1)[0]
        pid = str(p["passage"])
        if own and own != passage_flow.get(pid, default):
            problems.append(f"flows: {pid} declares flow {own!r} and the bed routes it to "
                            f"{passage_flow.get(pid, default)!r} — route it, or re-adopt the row")
    return {"default": default, "default_path": _rel(default_path) if default_path else None,
            "default_sha256": _sha256(default_path) if default_path else None,
            "routes": routes, "passage_flow": passage_flow}, passage_flow


FLOW_CLASSES = ("D", "DH", "F", "FG")
FN_EXPECTED = ("edge", "no_edge")
INFERENTIAL_MIN = 3


def fn_class_coverage(rows: list[dict], problems: list[str]) -> dict | None:
    """The FN-CLASS dimension of the bed.

    A passage carries `fn_class` (the false-negative class it reproduces) and `found_by` (the report,
    decision or change that found it) TOGETHER or not at all. Refused, by name: `fn_class` without
    `found_by`, `found_by` without `fn_class` — an untagged class is a row nobody can trace, and a
    provenance with no class grades nothing. Also refused: an `expected_classes` entry that is not a
    pipeline reachability class (D, DH, F, FG) and an `expected` that is not edge / no_edge.

    The coverage table is class x passages x expected pipeline classes x `power_status`:
    `inferential` when the class has >= 3 passages, else `exploratory` (no inferential claim
    is ever drawn from a class with fewer than three). Emitted only when a row carries `fn_class`,
    so every manifest built before FN classes existed keeps its bytes.
    """
    classes: dict[str, dict] = {}
    passages: dict[str, dict] = {}
    for p in rows:
        pid = str(p["passage"])
        fn, fb = p.get("fn_class"), p.get("found_by")
        if fn and not fb:
            problems.append(f"fn_class: {pid} carries fn_class {fn!r} without found_by")
            continue
        if fb and not fn:
            problems.append(f"fn_class: {pid} carries found_by {fb!r} without fn_class")
            continue
        if not fn:
            continue
        found = [str(x) for x in (fb if isinstance(fb, list) else [fb])]
        expected_classes = [str(c) for c in p.get("expected_classes") or ()]
        unknown = [c for c in expected_classes if c not in FLOW_CLASSES]
        if unknown or not expected_classes:
            problems.append(f"fn_class: {pid} expected_classes {expected_classes} — each must be one of "
                            f"{list(FLOW_CLASSES)}, and at least one")
        expected = p.get("expected")
        if expected not in FN_EXPECTED:
            problems.append(f"fn_class: {pid} expected {expected!r} is not one of {list(FN_EXPECTED)}")
        row = {"fn_class": str(fn), "found_by": found, "expected_classes": expected_classes,
               "expected": expected, "expected_delta_digest": p.get("expected_delta_digest"),
               **({"mechanism_pending": p["mechanism_pending"]} if p.get("mechanism_pending") else {}),
               **({"main_entity": p["main_entity"]} if p.get("main_entity") else {})}
        passages[pid] = row
        c = classes.setdefault(str(fn), {"passages": [], "found_by": [], "expected_classes": [],
                                         "negative_controls": [], "mechanism_pending": {}})
        c["passages"].append(pid)
        c["found_by"] += [x for x in found if x not in c["found_by"]]
        c["expected_classes"] = [k for k in FLOW_CLASSES if k in set(c["expected_classes"]) | set(expected_classes)]
        if expected == "no_edge":
            c["negative_controls"].append(pid)
        if row.get("mechanism_pending"):
            c["mechanism_pending"][pid] = row["mechanism_pending"]
    if not passages:
        return None
    for c in classes.values():
        c["power_status"] = "inferential" if len(c["passages"]) >= INFERENTIAL_MIN else "exploratory"
    return {"power_rule": f"inferential when a class has >= {INFERENTIAL_MIN} passages, else exploratory; "
                          "no inferential claim is drawn from an exploratory class",
            "classes": dict(sorted(classes.items())), "passages": passages}


ADOPTED_ARTIFACT = "adopted_passage_manifest"


EXPECTED_DELTA_FIELDS = "expected_delta_digest_fields"


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


GENRE_KEY = "genre"


def _genre_path_exists(doc: object, dotted: str) -> bool:
    node = doc
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def genre_block(tag_doc: dict, roster: set[str], problems: list[str],
                rr: "RetiredRefs | None" = None) -> dict | None:
    """The manifest's `genre` entry: `{path, sha256, name, version, tags}`; None when the tags declare no genre.

    Refused, by name: a path that is not a file under references/genres/, a feature that is not a dotted path of that
    file, a tagged passage the roster does not carry, and a feature with no passages."""
    declared = tag_doc.get(GENRE_KEY)
    if not declared:
        return None
    rel = str((declared or {}).get("path") or "")
    path = REPO / rel
    if not rel.startswith("references/genres/") or not path.is_file():
        problems.append(f"{GENRE_KEY}: path {rel!r} is not a genre file under references/genres/")
        return None
    doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    tags: dict[str, list[str]] = {}
    for feature, pids in (declared.get("tags") or {}).items():
        feature = str(feature)
        if not _genre_path_exists(doc, feature):
            problems.append(f"{GENRE_KEY}: feature {feature!r} is not a path of {rel}")
            continue
        listed = [str(x) for x in (pids or ()) if not (rr and rr.skip(GENRE_KEY, str(x)))]
        stray = [x for x in listed if x not in roster]
        if stray or not listed:
            problems.append(f"{GENRE_KEY}: feature {feature!r} tags {stray or 'no passage'}, which the roster does not "
                            "carry" if stray else f"{GENRE_KEY}: feature {feature!r} tags no passage")
            continue
        tags[feature] = listed
    identity = doc.get("identity") or {}
    return {"path": rel, "sha256": _sha256(path), "name": identity.get("name"), "version": identity.get("version"),
            "tags": tags}


def edge_case_passages(adopted: list[dict], problems: list[str]) -> dict[str, dict]:
    """Coverage credits the measured response, and a mismatch becomes a finding: every adopted
    gold that carries a top-level `edge_case: {finding, rca}` is an EDGE-CASE passage, kept to show where tuning needs a
    different resolution. pid -> {finding, rca}, so the gate and the rubric read it. A label without both keys as
    non-empty text is refused; an unlabelled gold adds nothing (every earlier manifest keeps its bytes)."""
    out: dict[str, dict] = {}
    for record in adopted:
        root = (REPO / str(record["path"])).parent / "gold"
        for pid in record.get("roster") or ():
            path = root / str(pid) / "expected.json"
            if not path.is_file():
                continue
            ec = json.loads(path.read_text(encoding="utf-8")).get("edge_case")
            if ec is None:
                continue
            if not (isinstance(ec, dict) and set(ec) == {"finding", "rca"}
                    and all(isinstance(ec[k], str) and ec[k].strip() for k in ec)):
                problems.append(f"edge_case: {pid!r} must carry {{finding, rca}}, both non-empty text")
                continue
            out[str(pid)] = {"finding": " ".join(ec["finding"].split()), "rca": " ".join(ec["rca"].split())}
    return dict(sorted(out.items()))


def expected_delta_digests(tag_doc: dict, entries: dict, adopted: list[dict], problems: list[str],
                           later_only: set[str] = frozenset()) -> None:
    """Write `expected_delta_digest` on each field the bed tags name under `expected_delta_digest_fields:`.

    The digest is the sha256 of the canonical JSON of `[{passage, arms}]`, one row per passage that TAGS the field and
    whose adopted `gold/<passage>/expected.json` carries an `arms_expected_output_delta` block (`arms` = that block),
    in the entry's passage order. The entry also records `expected_delta_passages` (the rows hashed) and
    `expected_delta_missing` (tagging passages with no arms block, or no adopted gold file): a passage without a block
    is LISTED, never hashed as nothing. With no row at all the digest stays the placeholder. A named field only a LATER
    landed instance carries is skipped (the live-tags rule). Refused: any other named field that is not a TAGGED,
    TUNABLE entry (TAGGED, or PENDING: a field whose passages are not adopted yet keeps the placeholder and lists nothing). Fields not named keep the placeholder, so every earlier manifest keeps its bytes.
    """
    named = [str(f) for f in (tag_doc.get(EXPECTED_DELTA_FIELDS) or ())]
    if not named:
        return
    gold: dict[str, Path] = {}
    for record in adopted:
        root = (REPO / str(record["path"])).parent / "gold"
        for pid in record.get("roster") or ():
            gold.setdefault(str(pid), root / str(pid) / "expected.json")
    for fid in named:
        entry = entries.get(fid)
        if entry is None and fid in later_only:
            continue
        if entry is None or entry.get("surface") != "TUNABLE" or entry.get("status") not in (TAGGED, PENDING):
            problems.append(f"{EXPECTED_DELTA_FIELDS}: {fid!r} is not a TAGGED or PENDING TUNABLE field of this "
                            "manifest")
            continue
        rows, missing = [], []
        for pid in entry["passages"]:
            path = gold.get(pid)
            arms = None
            if path is not None and path.is_file():
                arms = json.loads(path.read_text(encoding="utf-8")).get("arms_expected_output_delta")
            if isinstance(arms, dict) and arms:
                rows.append({"passage": pid, "arms": arms})
            else:
                missing.append(pid)
        if rows:
            entry["expected_delta_digest"] = hashlib.sha256(_canonical(rows).encode("utf-8")).hexdigest()
        entry["expected_delta_passages"] = [r["passage"] for r in rows]
        entry["expected_delta_missing"] = missing


def union_adopted(receipt_doc: dict, declared: object) -> tuple[dict, list[dict]]:
    """The receipt's passage document, widened by the tags' `adopted_passages:`.

    WHY A SECOND ROSTER. The
    receipt is a frozen copy of the generator's output; proposals from other
    work that a plan ADOPTS land through `scripts/v63/adopt_passages.py`,
    which copies them verbatim from a commit and writes a roster of its own. The
    receipt is not rewritten to carry them — it stays byte-equal to what the generator
    emitted — so the manifest reads both and records each adopted roster by path
    and sha256.

    Refused, by name: a declared roster that is not a file, is not an adopted
    passage manifest, or carries an id the receipt (or an earlier adopted roster)
    already has — one id naming two passages is a tag that grades whichever the
    runner happened to read.
    """
    passages = list(receipt_doc.get("passages") or ())
    required = list(receipt_doc.get("bundle_material_required_from_lorem_v638_v1") or ())
    seen = {str(p["passage"]) for p in passages}
    records: list[dict] = []
    for raw in declared or ():
        path = REPO / str(raw)
        if not path.is_file():
            raise ManifestError(f"adopted_passages: {raw} is not a file")
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc.get("artifact") != ADOPTED_ARTIFACT:
            raise ManifestError(f"adopted_passages: {raw} is not an {ADOPTED_ARTIFACT} "
                                f"(artifact {doc.get('artifact')!r})")
        ids = []
        for passage in doc.get("passages") or ():
            pid = str(passage["passage"])
            if pid in seen:
                raise ManifestError(f"adopted_passages: {raw} adopts {pid!r}, which the "
                                    "roster already carries")
            seen.add(pid)
            ids.append(pid)
            passages.append(passage)
        required.extend(doc.get("bundle_material_required") or ())
        retired_ids = [str(r["passage"]) for r in doc.get("retired_passages") or ()]
        records.append({"path": _rel(path), "sha256": _sha256(path),
                        "adoption": doc.get("adoption"), "generator": doc.get("generator"),
                        "roster": ids,
                        # retired through the adoption spec (adopt_passages `retired:`); emitted only when present
                        **({"retired": retired_ids} if retired_ids else {})})
    merged = dict(receipt_doc)
    merged["passages"] = passages
    merged["bundle_material_required_from_lorem_v638_v1"] = required
    return merged, records


class _UniqueKeyLoader(yaml.SafeLoader):
    """A SafeLoader that refuses a mapping with a repeated key: YAML keeps the
    LAST of two equal keys, so a second `tags:` entry for a field silently dropped the first one's passages."""


def _construct_unique(loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    seen: set = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise ManifestError(f"the bed tags repeat the key {key!r} (line {key_node.start_mark.line + 1}); YAML "
                                "would keep only the last, silently dropping the first entry")
        seen.add(key)
    return loader.construct_mapping(node, deep=deep)


_UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique)


def _load_unique(path: Path) -> dict:
    return yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader) or {}


def _line_index(version: object) -> int | None:
    """`6.3.8-v21` -> 21: the bed line's emission index (None when the version has no `-v<n>` tail)."""
    m = re.search(r"-v(\d+)$", str(version or ""))
    return int(m.group(1)) if m else None


def _later_landed(identity: dict) -> list[dict]:
    """The landed instances of this bed whose line index is LATER than `identity`'s."""
    mine = _line_index(identity.get("domain_version"))
    if mine is None:
        return []
    out = []
    for other in sorted((DOMAINS / str(identity.get("name") or "")).glob("*.yaml")):
        doc = yaml.safe_load(other.read_text(encoding="utf-8")) or {}
        theirs = _line_index((doc.get("identity") or {}).get("domain_version"))
        if theirs is not None and theirs > mine:
            out.append(doc)
    return out


def carried_passage_ids(passage_doc: dict) -> set[str]:
    """The roster rows stamped `carried`: re-adopted onto a re-based arm, not measured on this base."""
    return {str(p["passage"]) for p in passage_doc.get("passages") or () if p.get("carried")}


def note_carried(entry: dict, pid: str, carried: set[str]) -> None:
    """List a carried passage under the entry's `carried_passages`; the key exists only once one is carried."""
    if pid in carried and pid not in entry.setdefault("carried_passages", []):
        entry["carried_passages"].append(pid)


def _later_only_fields(identity: dict, present: set[str]) -> set[str]:
    return {fid for doc in _later_landed(identity) for fid in field_ids(doc)} - present


BED_ARM_KINDS = ("TYPE-ADD", "TOKEN-ADD")


def _adopted_text(adopted: list[dict], pid: str) -> str | None:
    for rec in adopted:
        if pid in rec["roster"]:
            path = REPO / Path(rec["path"]).parent / "corpus" / f"{pid}.txt"
            return path.read_text(encoding="utf-8") if path.is_file() else None
    return None


def bed_arms_block(doc: dict, tag_doc: dict, entries: dict, passage_doc: dict, adopted: list[dict],
                   problems: list[str], rr: "RetiredRefs | None" = None) -> dict:
    """`bed_arms:` — a per-field arm the BED declares, where the sweep's generic arms cannot reach the passage.

      TYPE-ADD   on a `subject_types` / `object_types` field: `value` is the instance's list PLUS the type(s) the
                 field's passages need (PERSON / COMMERCIAL_OFFERING / CORPORATE_LEADER). The generic PLUS-ONE adds
                 the first declared key (ALPHA), which no passage of these fields can seat; ABSENT is NOT LEGAL on a
                 seat with a typed floor (an inert per-type cell).
      TOKEN-ADD  on an `anchors` / `cues.tokens` field: `add` is one REAL surface that is not yet a token of the
                 list and that at least one ADOPTED passage tagged to the field carries in its text. It replaces the
                 generic PLUS-ONE, which added the passage's gold-triple label (`competes_with(Brassvane, Corvane)`)
                 and could never match text.

    Refused, by name: a field the manifest has not TAGGED, a kind outside the vocabulary, a TYPE-ADD whose value is
    not the instance list plus at least one DECLARED domain type, a TOKEN-ADD whose surface the list already carries
    or no adopted tagged passage contains, and an empty `why`. Emitted only when declared.
    """
    declared_types = {name for spec in (doc.get("ontology") or {}).values() if isinstance(spec, dict)
                      for name, sub in spec.items() if name.isupper() and isinstance(sub, dict)}
    out: dict[str, list[dict]] = {}
    for fid, arms in (tag_doc.get("bed_arms") or {}).items():
        fid = str(fid)
        entry = entries.get(fid)
        if entry is None and fid.endswith(".cues.tokens"):
            block = fid[: -len("tokens")]
            kids = [e for k, e in entries.items() if k.startswith(block) and e["status"] == TAGGED]
            entry = {"status": TAGGED if kids else PENDING,
                     "passages": sorted({pid for e in kids for pid in e["passages"]})} if kids else None
        if entry is None or entry["status"] != TAGGED:
            if rr is not None and rr.tagged_only_by_retired(fid):
                # every tag of the field named a passage an adoption retired: the arm is history
                rr.emptied.append(f"bed_arms: {fid}")
                continue
            problems.append(f"bed_arms: {fid!r} is not a TAGGED field of this manifest")
            continue
        rows = []
        for arm in arms or ():
            kind, why = str(arm.get("arm")), " ".join(str(arm.get("why") or "").split())
            if kind not in BED_ARM_KINDS or not why:
                problems.append(f"bed_arms: {fid}: arm {kind!r} is not one of {list(BED_ARM_KINDS)}, or gives no why")
                continue
            m = re.fullmatch(r"relationships\.([^.]+)\.(subject_types|object_types)", fid)
            if kind == "TYPE-ADD":
                if not m:
                    problems.append(f"bed_arms: {fid}: TYPE-ADD applies to a subject_types/object_types field only")
                    continue
                current = [str(t) for t in ((doc.get("relationships") or {}).get(m.group(1)) or {}).get(m.group(2)) or ()]
                value = [str(t) for t in arm.get("value") or ()]
                added = [t for t in value if t not in current]
                if value[:len(current)] != current or not added or not set(added) <= declared_types:
                    problems.append(f"bed_arms: {fid}: TYPE-ADD value {value} must be the instance list {current} "
                                    f"followed by at least one declared domain type ({sorted(declared_types)})")
                    continue
                rows.append({"arm": kind, "value": value, "added": added, "why": why})
                continue
            surface = arm.get("add")
            surface_text = surface if isinstance(surface, str) else (
                (surface or {}).get("token") or ((surface or {}).get("tokens") or [None])[0])
            m2 = re.fullmatch(r"relationships\.([^.]+)\.(anchors|cues\.tokens)", fid)
            if not m2 or not isinstance(surface_text, str) or not surface_text.strip():
                problems.append(f"bed_arms: {fid}: TOKEN-ADD applies to an anchors / cues.tokens field and names "
                                "one surface to add")
                continue
            rel = (doc.get("relationships") or {}).get(m2.group(1)) or {}
            have = {" ".join(str(t).lower().split()) for t in _flat_tokens(
                rel.get("anchors") if m2.group(2) == "anchors" else (rel.get("cues") or {}).get("tokens"))}
            key = " ".join(surface_text.lower().split())
            carrying = [pid for pid in entry["passages"]
                        if (txt := _adopted_text(adopted, pid)) and key in " ".join(txt.lower().split())]
            if key in have:
                problems.append(f"bed_arms: {fid}: {surface_text!r} is already a token of the list")
                continue
            if not carrying:
                problems.append(f"bed_arms: {fid}: no adopted passage tagged to the field carries {surface_text!r}")
                continue
            rows.append({"arm": kind, "add": surface, "why": why, "passages_carrying": carrying})
        if rows:
            out[fid] = rows
    return dict(sorted(out.items()))


def _flat_tokens(node) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [t for x in node for t in _flat_tokens(x)]
    if isinstance(node, dict):
        return _flat_tokens(node.get("tokens")) + _flat_tokens(node.get("token"))
    return []


def build(instance: Path | str, *, tags: Path | str | None = None) -> dict:
    """The manifest for one landed instance."""
    instance = Path(instance)
    doc = yaml.safe_load(instance.read_text(encoding="utf-8")) or {}
    identity = doc.get("identity") or {}
    bed = BEDS / str(identity.get("name") or "")
    tags = Path(tags) if tags else bed / TAGS_NAME
    tag_doc = _load_unique(tags)

    passages_path = REPO / str(tag_doc.get("passages") or "")
    if not passages_path.is_file():
        raise ManifestError(f"{_rel(tags)} names no readable `passages:` manifest")
    receipt_doc = json.loads(passages_path.read_text(encoding="utf-8"))
    receipt_roster = [str(p["passage"]) for p in receipt_doc.get("passages") or ()]
    if not receipt_roster:
        raise ManifestError(f"{_rel(passages_path)} lists no passages")
    passage_doc, adopted = union_adopted(receipt_doc, tag_doc.get("adopted_passages"))
    roster = [str(p["passage"]) for p in passage_doc["passages"]]
    known = set(roster)
    carried = carried_passage_ids(passage_doc)
    problems: list[str] = []
    retired_here = {str(k): " ".join(str(v or "").split()) for k, v in (tag_doc.get("retired_passages") or {}).items()}
    for pid, reason in retired_here.items():
        if pid not in known:
            problems.append(f"retired_passages: {pid!r} is not in the passage roster")
        elif not reason:
            problems.append(f"retired_passages: {pid!r} gives no reason")
    known -= set(retired_here)
    retired_by_adoption = {pid: rec["adoption"] for rec in adopted for pid in rec.get("retired") or ()}
    rr = RetiredRefs(retired_by_adoption, adopted)
    untags: dict[str, set[str]] = {}
    roster_fields = {str(p["passage"]): {str(f) for f in p.get("fields") or ()} for p in passage_doc["passages"]}
    for pid, record in (tag_doc.get("untags") or {}).items():
        pid, record = str(pid), record or {}
        if rr.skip("untags", pid):
            continue
        why = " ".join(str(record.get("why") or "").split())
        wanted = {str(f) for f in record.get("fields") or ()}
        if not why or not wanted:
            problems.append(f"untags: {pid!r} must name `fields:` and give a `why:`")
            continue
        stray = sorted(wanted - roster_fields.get(pid, set()))
        if stray:
            problems.append(f"untags: {pid!r} does not carry {stray} in its roster; untag only what a roster tags")
            continue
        untags[pid] = wanted

    ordered = fields(doc)
    present = {fid for fid, _ in ordered}
    surfaces = _surfaces(str(identity.get("bundle_schema_version")))
    entries: dict[str, dict] = {
        fid: {"slot": slot, "surface": surfaces.get(slot), "status": PENDING,
              "passages": [], "tagged_by": [], "expected_delta_digest": DIGEST_PLACEHOLDER,
              "notes": []}
        for fid, slot in ordered}

    later_only = _later_only_fields(identity, present)

    declared_deleted = {str(k) for k in (tag_doc.get("deleted_fields") or {})} - present
    deleted_tagged: dict[str, list[str]] = {}
    declared_absent = {str(k) for k in (tag_doc.get("absent_fields") or {})} - present

    # Item (A): a tag of a container this instance lists as typed leaves is a tag of
    # each leaf (the tuning workflow's `leaf_of` rule), so frozen rows that name the container are mapped, never reworded
    leaves_of = leaf_map(doc)

    def tag(fid: str, pid: str, by: str, via_container: bool = False) -> None:
        if fid in leaves_of:
            sieve = any(f".precision.{lever.split('/', 1)[1]}" in fid for lever in SIEVE_LEAVES)
            for leaf in leaves_of[fid]:
                tag(leaf, pid, by, via_container=sieve)
            return
        if pid not in known and rr.skip(by, pid, fid):
            return
        if fid in later_only:
            return
        if fid in declared_absent and by == "passage-manifest":
            return
        if fid in declared_deleted:
            if pid not in deleted_tagged.setdefault(fid, []):
                deleted_tagged[fid].append(pid)
            return
        if fid not in present:
            problems.append(f"{by}: {pid} tags {fid!r}, which is not a field of "
                            f"{instance.name}")
            return
        if pid in retired_here:
            problems.append(f"{by}: {fid} is tagged with {pid!r}, which the bed RETIRED "
                            f"({retired_here[pid]}); drop the tag")
            return
        if pid not in known:
            problems.append(f"{by}: {fid} is tagged with {pid!r}, which is not in the "
                            "passage roster" + (f" (retired by adoption {retired_by_adoption[pid]})"
                                                if pid in retired_by_adoption else ""))
            return
        entry = entries[fid]
        if via_container:
            if pid not in entry.setdefault("container_passages", []):
                entry["container_passages"].append(pid)
            return
        if pid not in entry["passages"]:
            entry["passages"].append(pid)
        note_carried(entry, pid, carried)
        if by not in entry["tagged_by"]:
            entry["tagged_by"].append(by)

    arm_entries: dict[str, dict] = {}
    this_bundle = _landed_bundle_sha(instance)
    arm_docs: dict[str, dict] = {}
    arm_rows: set[str] = set()          # the passages graded on an arm of THIS instance (the absent-field block reads it)
    absent_declared = {str(k) for k in (tag_doc.get("absent_fields") or {})}

    def arm_tag(passage: dict) -> None:
        pid, arm = str(passage["passage"]), passage["arm"]
        if arm.get("arm_of_bundle_sha256") != this_bundle:
            return
        path = str(arm.get("path") or "")
        if path not in arm_docs:
            view = _arm_view(path)
            if isinstance(view, str):
                problems.append(f"arm: {pid} names arm {path!r}, which {view}")
                return
            arm_doc, bundle_sha, _ = view
            if bundle_sha != arm.get("bundle_sha256"):
                problems.append(f"arm: {pid} names arm bundle {str(arm.get('bundle_sha256'))[:12]}..., and {path}/"
                                "bundle.json has other bytes (re-adopt from the arm's commit)")
                return
            arm_docs[path] = {"fields": dict(fields(arm_doc)), "leaves": leaf_map(arm_doc),
                              "absent_leaves": absent_entry_leaves(arm_doc),
                              "surfaces": _surfaces(str((arm_doc.get("identity") or {}).get("bundle_schema_version")))}
        known_arm = arm_docs[path]
        arm_rows.add(pid)
        own = [str(f) for f in passage.get("fields") or ()]
        own = [f for f in own if f not in untags.get(pid, ())]
        leaves = known_arm["leaves"]
        for fid in [leaf for f in own for leaf in leaves.get(f, [f])]:
            absent_in_arm = False
            if fid in known_arm["fields"]:
                slot = known_arm["fields"][fid]
            elif fid in known_arm["absent_leaves"]:
                # an entry sub-setting the ARM leaves absent at its authored level (the grader writes it as the other
                # level): its slot is the entry list's, as when written (`ABSENT_IN_ARM`)
                slot, absent_in_arm = known_arm["absent_leaves"][fid], True
            elif fid in absent_declared:
                slot, why = _absent_cell(doc, fid, str(identity.get("bundle_schema_version")))
                if why:
                    problems.append(f"arm: {pid} tags declared-absent {fid!r}, which {why}")
                    continue
            else:
                problems.append(f"arm: {pid} tags {fid!r}, which is not a field of the arm {path}")
                continue
            entry = arm_entries.setdefault(fid, {"slot": slot, "surface": known_arm["surfaces"].get(slot),
                                                 "status": TAGGED, "arm": path,
                                                 "arm_bundle_sha256": arm.get("bundle_sha256"),
                                                 "passages": [], "tagged_by": ["passage-manifest"],
                                                 **({ABSENT_IN_ARM: True} if absent_in_arm else {})})
            if entry["arm"] != path:
                problems.append(f"arm: {fid!r} is tagged on two arms ({entry['arm']}, {path})")
            elif pid not in entry["passages"]:
                entry["passages"].append(pid)
                note_carried(entry, pid, carried)

    for passage in passage_doc.get("passages") or ():
        pid = str(passage["passage"])
        if pid in retired_here:
            continue
        if passage.get("arm"):
            arm_tag(passage)
            continue
        for fid in passage.get("fields") or ():
            if str(fid) in untags.get(pid, ()):
                continue
            tag(str(fid), pid, "passage-manifest")
    for fid, record in (tag_doc.get("arm_withdrawn") or {}).items():
        fid, record = str(fid), record or {}
        path, reason = str(record.get("arm") or ""), " ".join(str(record.get("reason") or "").split())
        view = _arm_view(path) if path else "holds no single instance yaml + bundle.json"
        if isinstance(view, str):
            problems.append(f"arm_withdrawn: {fid!r} names arm {path!r}, which {view}")
            continue
        if view[2] != this_bundle:
            continue
        if not reason:
            problems.append(f"arm_withdrawn: {fid!r} gives no reason")
            continue
        if path not in arm_docs:
            arm_doc = view[0]
            arm_docs[path] = {"fields": dict(fields(arm_doc)), "leaves": leaf_map(arm_doc),
                              "absent_leaves": absent_entry_leaves(arm_doc),
                              "surfaces": _surfaces(str((arm_doc.get("identity") or {}).get("bundle_schema_version")))}
        if fid not in arm_docs[path]["fields"]:
            problems.append(f"arm_withdrawn: {fid!r} is not a field of the arm {path}")
            continue
        if fid in arm_entries:
            problems.append(f"arm_withdrawn: {fid!r} is graded on an arm by {arm_entries[fid]['passages']}; a field a "
                            "passage exercises cannot be withdrawn")
            continue
        slot = arm_docs[path]["fields"][fid]
        arm_entries[fid] = {"slot": slot, "surface": arm_docs[path]["surfaces"].get(slot), "status": WITHDRAWN,
                            "arm": path, "arm_bundle_sha256": view[1], "passages": [],
                            "tagged_by": ["arm-withdrawn"], "withdrawn_reason": reason}
    for fid, record in (tag_doc.get("tags") or {}).items():
        if str(fid) in later_only:
            continue
        for pid in (record or {}).get("passages") or ():
            tag(str(fid), str(pid), "bed-tags")
        if (record or {}).get("note"):
            entries.get(str(fid), {}).setdefault("notes", []).append(
                " ".join(str(record["note"]).split()))
    for fid, note in (tag_doc.get("notes") or {}).items():
        if str(fid) in later_only:
            continue
        if str(fid) in declared_deleted:
            continue
        if str(fid) in leaves_of:            # a note on a container listed as typed leaves notes each leaf
            for leaf in leaves_of[str(fid)]:
                entries[leaf]["notes"].append(" ".join(str(note).split()))
            continue
        if str(fid) not in present:
            problems.append(f"notes: {fid!r} is not a field of {instance.name}")
            continue
        entries[str(fid)]["notes"].append(" ".join(str(note).split()))

    withdrawn = {str(k): " ".join(str(v or "").split())
                 for k, v in (tag_doc.get("withdrawn") or {}).items() if str(k) not in later_only}
    for fid, reason in withdrawn.items():
        if fid not in present:
            problems.append(f"withdrawn: {fid!r} is not a field of {instance.name}")
        elif not reason:
            problems.append(f"withdrawn: {fid!r} gives no reason")

    flows, passage_flow = route_flows(tag_doc.get("flows"), passage_doc, problems, rr)
    passage_notes: dict[str, str] = {}
    for pid, note in (tag_doc.get("passage_notes") or {}).items():
        text = " ".join(str(note or "").split())
        if str(pid) not in known and rr.skip("passage_notes", str(pid)):
            continue
        if str(pid) not in known:
            problems.append(f"passage_notes: {pid!r} is not in the passage roster")
        elif not text:
            problems.append(f"passage_notes: {pid!r} gives no note")
        else:
            passage_notes[str(pid)] = text
    known_gaps: dict[str, str] = {}
    for pid, note in (tag_doc.get("known_gaps") or {}).items():
        text = " ".join(str(note or "").split())
        if str(pid) not in known and rr.skip("known_gaps", str(pid)):
            continue
        if str(pid) not in known:
            problems.append(f"known_gaps: {pid!r} is not in the passage roster")
        elif not text:
            problems.append(f"known_gaps: {pid!r} gives no note")
        else:
            known_gaps[str(pid)] = text
    fn_classes = fn_class_coverage(list(passage_doc.get("passages") or ()), problems)

    order = {pid: i for i, pid in enumerate(roster)}
    for entry in entries.values():
        entry["passages"].sort(key=order.get)
        entry["status"] = TAGGED if entry["passages"] else PENDING
    for fid, reason in withdrawn.items():
        entry = entries.get(fid)
        if entry is None:
            continue
        if entry["passages"]:
            problems.append(f"withdrawn: {fid!r} is tagged by {entry['passages']}; a field a "
                            "passage exercises cannot be withdrawn")
            continue
        entry["status"] = WITHDRAWN
        entry["withdrawn_reason"] = reason
    # a field the instance writes, a predicate it does not declare, a slot no schema archive declares, no core test.
    refused = tag_doc.get("refused_by_contract") or {}
    for fid, record in refused.items():
        fid, record = str(fid), record or {}
        parts = fid.split(".")
        test_ref = " ".join(str(record.get("core_test") or "").split())
        reason = " ".join(str(record.get("reason") or "").split())
        if fid in present:
            problems.append(f"refused_by_contract: {fid!r} is a field {instance.name} writes")
            continue
        if parts[0] != "relationships" or len(parts) < 3 or not isinstance(
                (doc.get("relationships") or {}).get(parts[1]), dict):
            problems.append(f"refused_by_contract: {fid!r} names no predicate {instance.name} declares")
            continue
        slot = "/".join(["relationships", "<REL_NAME>", *parts[2:]])
        # Item (1): a CELL of a `map DOMAIN_TYPE -> ...` formation slot
        # (`...formation.co_member_pairs.<TYPE>`, the id fields() gives a cell) resolves to its map slot
        if slot not in _slots_declared_anywhere() and len(parts) >= 5 and parts[2] == "formation" \
                and parts[-1].isupper() and parts[3] in _map_formation_slots(
                    str(identity.get("bundle_schema_version") or "")):
            slot = "/".join(["relationships", "<REL_NAME>", *parts[2:-1]])
        if slot not in _slots_declared_anywhere():
            problems.append(f"refused_by_contract: {fid!r} resolves to slot {slot!r}, which no schema declares")
            continue
        if "::" not in test_ref or not reason:
            problems.append(f"refused_by_contract: {fid!r} needs a `core_test` (<file>::<test>) and a `reason`")
            continue
        entries[fid] = {"slot": slot, "surface": surfaces.get(slot), "status": REFUSED_BY_CONTRACT, "passages": [],
                        "tagged_by": ["refused-by-contract"], "expected_delta_digest": DIGEST_PLACEHOLDER, "notes": [],
                        "core_test": test_ref, "refused_reason": reason,
                        **({"rows": int(record["rows"])} if record.get("rows") is not None else {})}
    retired = {str(k): " ".join(str(v or "").split())
               for k, v in (tag_doc.get("deleted_fields") or {}).items()}
    if retired:
        # a field EARLIER landed instances carried (an instance OLDER than
        # the deletion never had the field, so building it adds no DELETED entry; a name no landed instance carries
        # at all is still refused below)
        landed, earlier = set(), set()
        mine = _line_index(identity.get("domain_version"))
        for other in sorted((DOMAINS / str(identity.get("name") or "")).glob("*.yaml")):
            other_doc = yaml.safe_load(other.read_text(encoding="utf-8")) or {}
            ids = set(field_ids(other_doc))
            landed |= ids
            theirs = _line_index((other_doc.get("identity") or {}).get("domain_version"))
            if mine is None or theirs is None or theirs < mine:
                earlier |= ids
    for fid, reason in retired.items():
        if not reason:
            problems.append(f"deleted_fields: {fid!r} gives no reason")
        elif fid in present:
            continue
        elif fid not in landed:
            problems.append(f"deleted_fields: {fid!r} is a field of no landed {identity.get('name')} instance")
        elif fid not in earlier:
            continue
        else:
            entries[fid] = {"slot": None, "surface": None, "status": DELETED_FIELD, "passages": [], "tagged_by": [],
                            "expected_delta_digest": DIGEST_PLACEHOLDER, "notes": [], "deleted_reason": reason,
                            **({"passages_at_deletion": deleted_tagged[fid]} if deleted_tagged.get(fid) else {})}
    retired = {k: v for k, v in retired.items() if k in entries and entries[k]["status"] == DELETED_FIELD}
    # Item (A): a container this instance lists as typed leaves is no longer a field
    # of it, but every earlier landed instance carries it; it is kept as a DELETED_FIELD naming its leaves, so those
    # instances still compile against this manifest (the deleted-field rule, applied by construction)
    for container, leaves in leaves_of.items():
        if container not in entries:
            entries[container] = {"slot": None, "surface": None, "status": DELETED_FIELD, "passages": [],
                                  "tagged_by": [], "expected_delta_digest": DIGEST_PLACEHOLDER, "notes": [],
                                  "deleted_reason": ("Split into its typed leaves from lorem v29 (each container "
                                                     "maps to its typed leaves, `leaf_of`): "
                                                     + ", ".join(leaves) + ". Earlier landed instances carry the "
                                                     "container; its passages grade each leaf."),
                                  "split_into": leaves}
    absent = tag_doc.get("absent_fields") or {}
    version_ = str(identity.get("bundle_schema_version"))
    for fid, record in absent.items():
        fid, record = str(fid), record or {}
        if fid in present:
            problems.append(f"absent_fields: {fid!r} is a field {instance.name} writes; tag it under `tags:`")
            continue
        slot, why = _absent_cell(doc, fid, version_)
        if why is _LATER_SLOT:
            continue
        reads_as = " ".join(str(record.get(ABSENT_READS_AS) or "").split())
        declared_pids = [str(pid) for pid in record.get("passages") or ()]
        pids = [pid for pid in declared_pids if not (pid not in known and rr.skip("absent_fields", pid, fid))]
        if why:
            problems.append(f"absent_fields: {fid!r} {why}")
            continue
        if declared_pids and not pids:
            # every passage the record named was retired by an adoption: keep the record LIVE when a live roster row
            # still tags the cell (it needs the record), else it is history
            live = [str(p["passage"]) for p in passage_doc["passages"]
                    if str(p["passage"]) in known and fid in {str(f) for f in p.get("fields") or ()}]
            if live:
                pids = live
                rr.kept_live.append(f"absent_fields: {fid} ({', '.join(live)})")
            else:
                rr.emptied.append(f"absent_fields: {fid}")
                continue
        if not reads_as:
            problems.append(f"absent_fields: {fid!r} gives no `{ABSENT_READS_AS}` (the engine's reading of the "
                            "absent cell)")
            continue
        unknown = [pid for pid in pids if pid not in known]
        if unknown or not pids:
            problems.append(f"absent_fields: {fid!r} is tagged with {unknown or 'no passage'}; a declared-absent "
                            "cell names the roster passages that carry it")
            continue
        base_pids = [pid for pid in pids if pid not in arm_rows]
        entries[fid] = {"slot": slot, "surface": surfaces.get(slot), "status": TAGGED if base_pids else PENDING,
                        "passages": sorted(dict.fromkeys(base_pids), key=lambda pid: roster.index(pid)),
                        "tagged_by": ["absent-fields"], "expected_delta_digest": DIGEST_PLACEHOLDER,
                        "notes": ([" ".join(str(record["note"]).split())] if record.get("note") else []),
                        ABSENT_IN_INSTANCE: True, ABSENT_READS_AS: reads_as}
    for entry in entries.values():
        routed = {pid: passage_flow.get(pid, flows["default"]) for pid in entry["passages"]} \
            if flows else {}
        if any(pid in passage_flow for pid in entry["passages"]):
            if len(set(routed.values())) == 1:
                entry["flow"] = next(iter(routed.values()))
            else:
                entry["flow_by_passage"] = routed

    cue_tokens = cue_tokens_block(doc, tag_doc, entries, known, problems, rr)

    required = [(str(m.get("passage")), str(m.get("kind")))
                for m in passage_doc.get("bundle_material_required_from_lorem_v638_v1") or ()]
    dispositions = {(str(d.get("passage")), str(d.get("kind"))): d
                    for d in tag_doc.get("bundle_material") or ()}
    material = []
    for (pid, kind), requirement in zip(
            required, passage_doc.get("bundle_material_required_from_lorem_v638_v1") or ()):
        disposition = dispositions.get((pid, kind))
        if disposition is None:
            problems.append(f"bundle_material: {pid}/{kind} has no disposition")
            continue
        material.append({**requirement, "disposition": disposition.get("disposition"),
                         "why": " ".join(str(disposition.get("why") or "").split())})
    for key in dispositions:
        if key not in required:
            problems.append(f"bundle_material: {key[0]}/{key[1]} is not a requirement of "
                            "the passage manifest")

    bed_arms = bed_arms_block(doc, tag_doc, entries, passage_doc, adopted, problems, rr)
    expected_delta_digests(tag_doc, entries, adopted, problems, later_only)
    edge_cases = edge_case_passages(adopted, problems)
    genre = genre_block(tag_doc, set(roster), problems, rr)

    if problems:
        raise ManifestError("the manifest cannot be built:\n  " + "\n  ".join(problems))

    master_data = master_data_document(
        master_data_records_for(tag_doc, str(identity.get("bundle_schema_version") or "")),
        bundle_name=str(identity.get("name")), calibrated=calibrated_types(doc),
        version=str(identity.get("bundle_schema_version") or ""))

    # A base field graded ONLY on an arm (object_typing_by_role, which the base's bind makes
    # unobservable) keeps its base entry; the note says where its grade lives, so its PENDING is not read as a gap.
    for fid, arm_entry in arm_entries.items():
        if fid in entries:
            entries[fid].setdefault("notes", []).append(
                f"graded on the arm {arm_entry['arm']} (`arm_fields`): {', '.join(arm_entry['passages'])}")
    referenced ={pid for e in entries.values() for pid in e["passages"]}
    referenced |= {pid for e in arm_entries.values() for pid in e["passages"]}
    classes = {
        str(p["class_id"]): {"passage": str(p["passage"]), "status": p.get("status"),
                             "gold_edges": p.get("gold_edges"),
                             "negative_assertions": p.get("negative_assertions"),
                             "flow": p.get("flow"), "main_entity": p.get("main_entity"),
                             **({"why": p["why"]} if p.get("why") else {}),
                             **({"v13_reading": p["v13_reading"]} if p.get("v13_reading") else {})}
        for p in passage_doc.get("passages") or () if p.get("class_id")}
    version = str(identity.get("bundle_schema_version"))
    coverage_problems: list[str] = []
    unloadable = None if _later_landed(identity) else (tag_doc.get(UNLOADABLE) or None)
    not_inst = None if _later_landed(identity) else (tag_doc.get(NOT_INSTANTIATED_SLOTS) or None)
    coverage = slot_coverage(doc, version, unloadable, coverage_problems, not_inst)
    if coverage_problems:
        raise ManifestError("the manifest cannot be built:\n  " + "\n  ".join(coverage_problems))
    # The CODE half (schema v6.3.14 onward): every read core's read-sites artifact
    # declares, routed to the slot that carries it (`scripts/v63/code_reads.py`).
    code_rows: list[dict] = []
    if code_reads_mod.applies(version):
        code_rows = code_reads_mod.coverage(
            _instance_slots(doc), _surfaces(version),
            {r["slot"] for r in coverage if r["status"] != "RETRACTED"})
    return {
        "artifact": "bed_scenario_manifest",
        "format": FORMAT,
        "generator": "python3 -m scripts.v63.bed_manifest build",
        "bundle": {
            "name": identity.get("name"),
            "domain_version": identity.get("domain_version"),
            "bundle_schema_version": identity.get("bundle_schema_version"),
            "instance": _rel(instance),
            "instance_sha256": _sha256(instance),
        },
        "passage_manifest": {"path": _rel(passages_path),
                             "sha256": _sha256(passages_path), "roster": receipt_roster},
        **({"adopted_passage_manifests": adopted} if adopted else {}),
        "bed_tags": {"path": _rel(tags), "sha256": _sha256(tags)},
        "status_vocabulary": {**({**STATUS_VOCABULARY, WITHDRAWN: WITHDRAWN_MEANING,
                                  **({DELETED_FIELD: DELETED_FIELD_MEANING} if retired else {})}
                                 if withdrawn else
                                 {**STATUS_VOCABULARY, **({DELETED_FIELD: DELETED_FIELD_MEANING} if retired else {})}),
                              **({REFUSED_BY_CONTRACT: REFUSED_BY_CONTRACT_MEANING} if refused else {})},
        "summary": {
            "fields": len(entries),
            TAGGED: sum(1 for e in entries.values() if e["status"] == TAGGED),
            PENDING: sum(1 for e in entries.values() if e["status"] == PENDING),
            **({WITHDRAWN: sum(1 for e in entries.values() if e["status"] == WITHDRAWN)}
               if withdrawn else {}),
            **({DELETED_FIELD: sum(1 for e in entries.values() if e["status"] == DELETED_FIELD)}
               if retired else {}),
            **({REFUSED_BY_CONTRACT: sum(1 for e in entries.values() if e["status"] == REFUSED_BY_CONTRACT)}
               if refused else {}),
            **({ABSENT_IN_INSTANCE: sum(1 for e in entries.values() if e.get(ABSENT_IN_INSTANCE))}
               if any(e.get(ABSENT_IN_INSTANCE) for e in entries.values()) else {}),
            **({"ARM_TAGGED": sum(1 for e in arm_entries.values() if e["status"] == TAGGED)} if arm_entries else {}),
            **({"ARM_WITHDRAWN": sum(1 for e in arm_entries.values() if e["status"] == WITHDRAWN)}
               if any(e["status"] == WITHDRAWN for e in arm_entries.values()) else {}),
            "passages_in_roster": len(roster),
            "passages_referenced": len(referenced),
            "passages_unreferenced": [p for p in roster if p not in referenced],
            "engine_read_slots": len(coverage),
            "slots_absent": [r["slot"] for r in coverage if r["status"] == "ABSENT"]
            + code_reads_mod.absent(code_rows),
            **({"code_reads": len(code_rows),
                "code_reads_by_status": {
                    st: sum(1 for r in code_rows if r["status"] == st)
                    for st in sorted({r["status"] for r in code_rows})}}
               if code_rows else {}),
        },
        "fields": entries,
        **({"arm_fields": arm_entries} if arm_entries else {}),
        "bundle_material": material,
        "master_data_records": master_data_records_for(tag_doc, str(identity.get("bundle_schema_version") or "")),
        "master_data_file": {
            "path": _rel(bed / MASTER_DATA_NAME),
            "sha256": hashlib.sha256(master_data_dumps(master_data).encode("utf-8")).hexdigest(),
            "n_records": master_data["n_records"],
            "runner_flag": "--master-data",
            "document": master_data,
        },
        "slot_coverage": coverage,
        **({"code_read_coverage": {"routing": _rel(code_reads_mod.ROUTING),
                                   "rows": code_rows}} if code_rows else {}),
        **({"flows": flows} if flows else {}),
        **({"cue_tokens": cue_tokens} if cue_tokens else {}),
        **({"classes": dict(sorted(classes.items()))} if classes else {}),
        **({"fn_classes": fn_classes} if fn_classes else {}),
        **({"passage_notes": dict(sorted(passage_notes.items()))} if passage_notes else {}),
        **({"edge_case_passages": edge_cases} if edge_cases else {}),
        **({"retired_passages": {**{pid: {"via": "bed-tags", "reason": why} for pid, why in retired_here.items()},
                                 **{pid: {"via": f"adoption {name}"} for pid, name in retired_by_adoption.items()}}}
           if (retired_here or retired_by_adoption) else {}),
        **({"untags": {pid: sorted(fs) for pid, fs in sorted(untags.items())}} if untags else {}),
        **({"retired_tag_refs": rr.block()} if rr.block() else {}),
        **({"known_gaps": dict(sorted(known_gaps.items()))} if known_gaps else {}),
        **({"bed_arms": bed_arms} if bed_arms else {}),
        **({"genre": genre} if genre else {}),
        **({"phenomena": phenomena} if (phenomena := phenomena_tags_mod.load(bed / phenomena_tags_mod.OUT.name))
           else {}),
    }


def _arm_view(path: str):
    """(instance doc, compiled bundle sha256, its arm_of) of an arm directory, or the refusal clause.

    An arm directory holds ONE instance yaml + its compiled `bundle.json`."""
    arm_dir = REPO / path
    if not arm_dir.is_dir():
        return "holds no single instance yaml + bundle.json"
    bundle = arm_dir / "bundle.json"
    yamls = sorted(arm_dir.glob("*.yaml"))
    if len(yamls) != 1 or not bundle.is_file():
        return "holds no single instance yaml + bundle.json"
    raw = bundle.read_bytes()
    return (yaml.safe_load(yamls[0].read_text(encoding="utf-8")) or {}, hashlib.sha256(raw).hexdigest(),
            (json.loads(raw).get("compile_provenance") or {}).get("arm_of"))


def _landed_bundle_sha(instance: Path) -> str | None:
    """sha256 of the landed compiled bundle whose `compile_provenance.source_digest` is this instance's (compile_v63's
    formula: sha256 of the instance text, first 16 hex), or None when none is landed."""
    digest = hashlib.sha256(instance.read_text(encoding="utf-8").encode("utf-8")).hexdigest()[:16]
    for path in sorted(COMPILED.glob("*/bundle.json")):
        prov = (json.loads(path.read_text(encoding="utf-8")).get("compile_provenance") or {})
        if prov.get("source_digest") == digest and not prov.get("arm_of"):
            return hashlib.sha256(path.read_bytes()).hexdigest()
    return None


def dumps(manifest: dict) -> str:
    return json.dumps(manifest, indent=1, ensure_ascii=False) + "\n"


# -- the coverage table, derived FROM the manifest ----------------------------

def render_coverage(manifest: dict) -> str:
    b, s = manifest["bundle"], manifest["summary"]
    out: list[str] = []
    w = out.append
    w(f"# {str(b['name']).upper()} FIELD COVERAGE — {b['name']}-v{b['domain_version']}")
    w("")
    w("GENERATED by `python3 -m scripts.v63.bed_manifest build` FROM the bed manifest")
    w(f"`{_manifest_rel(manifest)}`. Regenerate rather than edit: every row below is a")
    w("manifest entry, and the manifest is what the compile checks.")
    w("")
    w(f"- instance `{b['instance']}` (sha256 `{b['instance_sha256']}`), schema "
      f"{b['bundle_schema_version']}")
    adopted = manifest.get("adopted_passage_manifests") or []
    w(f"- passage manifest `{manifest['passage_manifest']['path']}` (sha256 "
      f"`{manifest['passage_manifest']['sha256']}`), "
      + (f"{len(manifest['passage_manifest']['roster'])} passages"
         if adopted else f"{s['passages_in_roster']} passages"))
    for record in adopted:
        w(f"- adopted passages `{record['path']}` (sha256 `{record['sha256']}`), "
          f"{len(record['roster'])} passages: {', '.join(record['roster'])}")
    w(f"- bed tags `{manifest['bed_tags']['path']}` (sha256 `{manifest['bed_tags']['sha256']}`)")
    w("")
    w("## Summary")
    w("")
    w(f"| fields | TAGGED | GAP (PENDING) | passages referenced | unreferenced | "
      f"engine-read slots | slots absent |")
    w("|---|---|---|---|---|---|---|")
    w(f"| {s['fields']} | {s[TAGGED]} | {s[PENDING]} | {s['passages_referenced']} / "
      f"{s['passages_in_roster']} | {', '.join(s['passages_unreferenced']) or 'none'} | "
      f"{s['engine_read_slots']} | {', '.join(s['slots_absent']) or 'none'} |")
    w("")
    if s.get(REFUSED_BY_CONTRACT):
        w(f"{s[REFUSED_BY_CONTRACT]} field(s) are **REFUSED-BY-CONTRACT**: kgspin-core refuses to load an artifact that "
          "carries them (each row names the core test that pins it); they are neither graded nor a gap.")
        w("")
    arm_fields = manifest.get("arm_fields") or {}
    if arm_fields:
        w(f"{len(arm_fields)} field(s) are **ARM-TAGGED**: graded on a sibling arm of this instance (the field is the "
          "arm's, not the base's), listed under `## Arm-tagged fields`.")
        w("")
    w("A field marked **GAP** has a `PENDING` manifest entry: it satisfies the compile and")
    w("the runner will refuse to grade it. A note on a TAGGED field records where the")
    w("passage's design and this bundle's mechanism disagree.")
    w("")
    if arm_fields:
        w("## Arm-tagged fields")
        w("")
        w("| field | surface | arm | passages |")
        w("|---|---|---|---|")
        for fid, e in arm_fields.items():
            w(f"| `{fid}` | {e['surface']} | `{e['arm']}` (bundle {str(e['arm_bundle_sha256'])[:12]}) | "
              f"{', '.join(e['passages']) or 'WITHDRAWN: ' + _cell(e.get('withdrawn_reason', ''))} |")
        w("")
    flows = manifest.get("flows")
    if flows:
        w("## Flows")
        w("")
        w(f"Every passage runs on `{flows['default']}` (`{flows['default_path']}`, sha256 "
          f"`{flows['default_sha256']}`) unless a route below claims it. A field whose")
        w("passages all run on one routed flow carries `flow` in the manifest; a mixed one")
        w("carries `flow_by_passage`.")
        w("")
        w("| flow | file (sha256) | groups | passages | why |")
        w("|---|---|---|---|---|")
        for r in flows["routes"]:
            w(f"| `{r['flow']}` | `{r['path']}` (`{r['sha256']}`) | {', '.join(r['groups'])} | "
              f"{', '.join(r['passages'])} | {_cell(r['why'])} |")
        w("")
    cues = manifest.get("cue_tokens")
    if cues:
        w("## Cue tokens")
        w("")
        w("Every cue token, with the passages that exercise its weight. The build REFUSES a")
        w("cue token equal to a token of ANY predicate's anchor list, compared as core")
        w("compares an anchor (lower case, `.,;:!?\"'()[]` stripped): a passage cannot carry")
        w("such a cue and exclude the anchor.")
        w("")
        w("| predicate | index | token | weight | passages |")
        w("|---|---|---|---|---|")
        for name, spec in cues["predicates"].items():
            for t in spec["tokens"]:
                shown = f"`{t['token']}`" if "token" in t else f"ref `{t['ref']}`"
                if t.get("retargeted_from"):
                    shown += f" (was `{t['retargeted_from']}`)"
                w(f"| {name} | {t['index']} | {shown} | {t['weight']} | "
                  f"{', '.join(t['passages']) or '—'} |")
        w("")
        if cues["retargets"]:
            w("### Retargeted cue tokens — the passages to rewrite")
            w("")
            w("| predicate | index | from | to | passages | why |")
            w("|---|---|---|---|---|---|")
            for r in cues["retargets"]:
                w(f"| {r['predicate']} | {r['index']} | `{r['from']}` | `{r['to']}` | "
                  f"{', '.join(r['passages'])} | {_cell(r['why'])} |")
            w("")
    fn = manifest.get("fn_classes")
    if fn:
        w("## FN classes")
        w("")
        w("Every false-negative class a PRD, ADR or bug named, with the passages that reproduce it and")
        w("the pipeline reachability classes (D discovery_rapid, DH discovery_deep, F fan_out_rapid, FG")
        w(f"fan_out_deep) expected to exercise it. Power: {fn['power_rule']}.")
        w("")
        w("| FN class | passages | expected classes | power_status | negative controls | mechanism pending | found by |")
        w("|---|---|---|---|---|---|---|")
        for name, c in fn["classes"].items():
            pending = ", ".join(f"{p}: {v}" for p, v in c["mechanism_pending"].items())
            w(f"| `{name}` | {', '.join(c['passages'])} ({len(c['passages'])}) | "
              f"{', '.join(c['expected_classes'])} | **{c['power_status']}** | "
              f"{', '.join(c['negative_controls']) or '—'} | {_cell(pending) or '—'} | "
              f"{_cell('; '.join(c['found_by']))} |")
        w("")
    pnotes = manifest.get("passage_notes")
    if pnotes:
        w("## Passage notes")
        w("")
        w("| passage | note |")
        w("|---|---|")
        for pid, note in pnotes.items():
            w(f"| {pid} | {_cell(note)} |")
        w("")
    w("## Bundle material the passages require")
    w("")
    w("| passage | kind | target | token / rule | disposition | why |")
    w("|---|---|---|---|---|---|")
    for m in manifest["bundle_material"]:
        target = m.get("type") or m.get("predicate") or ""
        if m.get("seat"):
            target += f" ({m['seat']} seat)"
        token = m.get("token") or m.get("rule") or ""
        w(f"| {m['passage']} | {m['kind']} | {target} | `{token}` | **{m['disposition']}** | "
          f"{_cell(m['why'])} |")
    w("")
    w("## Fields")
    for title, prefix in (("Evidence weights", "evidence_weights."),
                          ("Type and parent lists", "ontology."),
                          ("Relationships", "relationships."),
                          ("Protagonist", "protagonist.")):
        rows = [(fid, e) for fid, e in manifest["fields"].items() if fid.startswith(prefix)]
        w("")
        w(f"### {title} ({len(rows)})")
        w("")
        w("| field | surface | passages | notes |")
        w("|---|---|---|---|")
        for fid, e in rows:
            passages = ", ".join(e["passages"]) if e["passages"] else "**GAP**"
            if e.get("status") == REFUSED_BY_CONTRACT:
                passages = (f"**REFUSED-BY-CONTRACT** ({e.get('rows', '?')} v27 rows; core `{e['core_test']}`)")
            elif e.get("flow"):
                passages += f" (flow `{e['flow']}`)"
            elif e.get("flow_by_passage"):
                passages = ", ".join(f"{p} (`{f}`)" for p, f in e["flow_by_passage"].items())
            w(f"| `{fid}` | {e['surface']} | {passages} | {_cell(' '.join(e['notes']))} |")
    w("")
    md = manifest["master_data_file"]
    w("## Master-data records (bed registry material — the runner's `--master-data` file)")
    w("")
    w(f"File `{md['path']}` (sha256 `{md['sha256']}`), {md['n_records']} records, keyed by")
    w("kgspin-core's normalized surface. Not bundle content: the bundle carries the URI and")
    w("the weight cell; core binds the records from this file at run time.")
    w("")
    w("| type | entry | key the step looks up | passage |")
    w("|---|---|---|---|")
    keys = {v["surface"]: k for k, v in md["document"]["records"].items()}
    for r in manifest["master_data_records"]:
        looked_up = (", ".join(f"`{keys.get(a.get('surface'), '')}`" + (" (common)" if a.get("common") else "")
                               for a in r["aliases"])
                     if "record_keys" in md["document"] and isinstance(r.get("aliases"), list)
                     else f"`{keys.get(r.get('entry'), '')}`")
        w(f"| {r.get('type')} | `{r.get('entry')}` | {looked_up} | "
          f"{r.get('passage')} |")
    w("")
    w("## Engine-read schema slots")
    w("")
    w("| slot | surface | instances | status |")
    w("|---|---|---|---|")
    for r in manifest["slot_coverage"]:
        w(f"| `{r['slot']}` | {r['surface']} | {r['instances']} | {r['status']} |")
    w("")
    code = manifest.get("code_read_coverage")
    if code:
        # Schema v6.3.14 onward only, so every earlier rendering is byte-unchanged.
        top = [(fid, e) for fid, e in manifest["fields"].items()
               if fid.split(".", 1)[0] in _TOP_LEVEL_FIELD_SLOTS]
        w(f"## Top-level and section slots ({len(top)})")
        w("")
        w("| field | surface | passages | notes |")
        w("|---|---|---|---|")
        for fid, e in top:
            passages = ", ".join(e["passages"]) if e["passages"] else "**GAP**"
            w(f"| `{fid}` | {e['surface']} | {passages} | {_cell(' '.join(e['notes']))} |")
        w("")
        w("## Code reads (kgspin-core's read-sites artifact)")
        w("")
        w(f"Every read core declares on the v6.3 path, routed by `{code['routing']}` to the")
        w("instance slot that carries it or to the ruling that disposes of it. ABSENT,")
        w("UNROUTED and NO_RULING rows count in `slots_absent` as `code:<read>`.")
        w("")
        w("| read | slot | ruling | status |")
        w("|---|---|---|---|")
        for r in code["rows"]:
            w(f"| `{r['read']}` | {('`' + r['slot'] + '`') if r.get('slot') else '—'} | "
              f"{r.get('ruling') or '—'} | {r['status']} |")
        w("")
    return "\n".join(out)


_TOP_LEVEL_FIELD_SLOTS = ("gliner_label_aliases", "sections")


def _manifest_rel(manifest: dict) -> str:
    return f"references/beds/{manifest['bundle']['name']}/{MANIFEST_NAME}"


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


# -- CLI -----------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build")
    b.add_argument("--instance", required=True, type=Path)
    b.add_argument("--tags", type=Path)
    b.add_argument("--manifest", type=Path, help="default references/beds/<name>/manifest.json")
    b.add_argument("--coverage", type=Path, help="also render the coverage table here")
    c = sub.add_parser("check")
    c.add_argument("--instance", required=True, type=Path)
    c.add_argument("--manifest", type=Path, help="the manifest to check (required: the package ships no beds)")
    c.add_argument("--arm-of", metavar="BASE_BUNDLE_SHA256", default=None,
                   help="judge an ARM: only the landed base's fields need an entry")
    args = ap.parse_args(argv)

    doc = yaml.safe_load(args.instance.read_text(encoding="utf-8")) or {}
    older = schema_floor.refusal("bed_manifest", doc)
    if older:
        print(f"REFUSING: {older}", file=sys.stderr)
        return 2
    if args.command == "check" and args.manifest is None:
        print("REFUSING to check: name the manifest with --manifest (the package ships no "
              "references/beds/, so there is no default)", file=sys.stderr)
        return 2
    target = args.manifest or manifest_path(doc)
    if args.command == "check":
        manifest = load(target)
        base_doc = None
        if args.arm_of is not None:
            try:
                base_doc, base_path, _ = resolve_arm_base(args.arm_of)
            except ManifestError as exc:
                print(f"REFUSING to check: {exc}", file=sys.stderr)
                return 2
            added = arm_added_fields(doc, base_doc)
            print(f"ARM of {_rel(base_path)}: {len(added)} added field(s) exempt: "
                  + (", ".join(added) or "none"))
        missing = missing_entries(doc, manifest, base_doc=base_doc)
        extra = extra_entries(doc, manifest)
        bad = malformed_entries(manifest)
        print(f"{_rel(target)}: {len(field_ids(doc))} fields, {len(missing)} without an "
              f"entry, {len(extra)} entries for no field, {len(bad)} malformed")
        for line in missing + extra + bad:
            print(f"  {line}")
        return 1 if (missing or bad) else 0

    try:
        manifest = build(args.instance, tags=args.tags)
    except ManifestError as exc:
        print(f"REFUSING to build: {exc}", file=sys.stderr)
        return 2
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(dumps(manifest), encoding="utf-8")
    md_path = target.parent / MASTER_DATA_NAME
    md_path.write_text(master_data_dumps(manifest["master_data_file"]["document"]),
                       encoding="utf-8")
    s = manifest["summary"]
    print(f"wrote {_rel(target)}")
    print(f"wrote {_rel(md_path)}  ({manifest['master_data_file']['n_records']} records, "
          f"sha256 {manifest['master_data_file']['sha256'][:12]})")
    print(f"  fields {s['fields']} · TAGGED {s[TAGGED]} · PENDING {s[PENDING]} · passages "
          f"{s['passages_referenced']}/{s['passages_in_roster']} referenced · slots absent "
          f"{len(s['slots_absent'])}")
    if args.coverage:
        args.coverage.parent.mkdir(parents=True, exist_ok=True)
        args.coverage.write_text(render_coverage(manifest), encoding="utf-8")
        print(f"wrote {_rel(args.coverage)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
