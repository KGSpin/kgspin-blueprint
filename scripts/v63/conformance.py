"""Conformance: walk an instance against its dictionary, and the dictionary itself.

This is the gate WORKS-DEFINITION-v1.md tier 1 means by "artifacts compile
through registry+gates". It walks the two trees side by side, because the v6.3
dictionaries were written to make exactly that possible: "a dictionary reads as a
skeleton of a valid file" (MODEL.md sect. 2).

WHAT IT REFUSES TO DO. It never guesses. A key it does not recognise is looked up
in the migration map first, so an author who writes a v6.2-era key is told where
that key WENT (gate G-E) instead of being told it is unknown. A reference it
cannot resolve because the artifact is not in hand (master/, calib/) is DEFERRED
to compile, where the compiler holds the full set (A13) — not passed, not failed.

FINDING LEVELS
  error    the instance is not conformant.
  legacy   a killed, RENAMED or DEPRECATED key, resolved to its disposition.
           Also an error — but a different message, because the author needs the
           destination, or (for a deprecation, which has none) the ruling that
           removed the field and the evidence behind it.
  warn     conformant, and something a reviewer should see (an A17 entry relying
           on a default; a literal duplicating a pack token).
  defer    checkable, but not by this gate alone. Named, never silent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import adornments, bind as bind_mod, deprecations, dictionary, loader, migration
from . import cues as cues_mod, ingest as ingest_mod, roles as roles_mod
from . import later_slots as later_slots_mod
from . import selfref as selfref_mod, shapes
from . import model_labels as model_labels_mod
from . import co_member as co_member_mod
from . import seeding_floor as seeding_floor_mod
from . import cue_fold as cue_fold_mod
from . import cue_reach as cue_reach_mod
from . import embedded_master as embedded_master_mod
from . import list_vote as list_vote_mod
from . import rel_mass as rel_mass_mod
from . import zero_determiner as zero_determiner_mod
from . import self_reference_case as self_reference_case_mod
from . import anchor_birth as anchor_birth_mod
from . import master_ref as master_ref_mod
from . import null_prior as null_prior_mod
from . import direction as direction_mod
from . import hierarchy as hierarchy_mod
from . import subtype_prior as subtype_prior_mod
from . import per_type_maps as per_type_maps_mod
from . import normalizer_registry as normalizer_registry_mod
from . import ner_models as ner_models_mod
from . import section_classes as section_classes_mod
from . import surface_policy as surface_policy_mod
from . import uri as uri_mod

ERROR, LEGACY, WARN, DEFER = "error", "legacy", "warn", "defer"

#: The STRUCTURE slots a genre with `identity.status: skeleton` may not carry
#: (genre schema, 2026-09-28). `processed_by` is checked beside them: a skeleton
#: declares it, empty.
SKELETON_FORBIDDEN = ("layout_signals", "extraction_start_signal", "text_normalization")

#: The canonical serialisation the FROZEN CUE VECTOR is digested over, stated
#: once here and quoted verbatim wherever a sha is reported, so a reader in
#: another repo can recompute it without guessing at a separator or a sort.
#:
#: TRIGGER ROLES ARE IN IT. A `trigger:` role sums into the same total, so a
#: digest over the block alone would go on matching while the mark's weight moved
#: — which is precisely the leaf the design pins at 1.0. The role is RETRACTED in
#: schema v6.3.8, so a 6.3.8 instance contributes an EMPTY `triggers` list; the
#: key stays in the payload because a 6.3.7 instance must still hash to what it
#: hashed to yesterday, and a formula that dropped the key would rewrite the
#: digest of every frozen vector on the shelf.
#:
#: REF CUES ARE IN IT, AND THE KEY IS ABSENT WHEN THERE ARE NONE. Schema v6.3.8
#: lets a cue record name a pack list (`{ref, weight}`) instead of a literal
#: token, and a vector that carried one without the digest covering it would be a
#: freeze with a hole in exactly the leaf the mark moved to. The `refs` key is
#: OMITTED rather than emitted empty, and that is the whole reason the change is
#: safe to make at all: every vector that predates the spelling hashes to the
#: byte-identical payload it hashed to before, so the digests already quoted in
#: landed artifacts and in the tuning workflow's hand-off do not move.
#:
#: THE DECLARATION IS HASHED, NOT THE RESOLVED SURFACES, and this function takes
#: no pack so it could not do otherwise. That is the right level anyway: the
#: frozen thing is the VECTOR the domain declared. A pack release that changes
#: what `brand_symbols` contains moves `vocabulary_digest` and `pack_digest` in
#: the compiled artifact, which is where a reader already looks for it.
CUE_VECTOR_DIGEST_FORMULA = (
    "cue_vector_digest = sha256(json.dumps({'threshold': <float>, 'tokens': "
    "[[token, bool(stem), float(weight)], ... sorted by token], 'triggers': "
    "[[path, float(weight)], ... sorted by path], 'refs': "
    "[[ref, float(weight)], ... sorted by ref, OMITTED when empty]}, "
    "sort_keys=True, separators=(',',':'), ensure_ascii=False)"
    ".encode('utf-8')).hexdigest()"
)


def cue_vector_digest(doc: dict, rel: str) -> str:
    """The sha256 of one predicate's FROZEN cue vector, over the formula above.

    Takes the DOCUMENT and not the block, because a cue vector is the block PLUS
    every `trigger:` role that names the predicate — see the formula's note.
    """
    import hashlib
    import json

    spec = ((doc.get("relationships") or {}) or {}).get(rel) or {}
    block = spec.get("cues") if isinstance(spec, dict) else None
    block = block if isinstance(block, dict) else {}
    tokens, refs = [], []
    for record in block.get("tokens") or ():
        if not isinstance(record, dict):
            continue
        if isinstance(record.get("ref"), str):
            refs.append([record["ref"], float(record.get("weight") or 0)])
            continue
        tokens.append([record.get("token"), bool(record.get("stem")),
                       float(record.get("weight") or 0)])
    payload = {
        "threshold": float(block.get("threshold") or 0),
        "tokens": sorted(tokens, key=lambda row: str(row[0])),
        "triggers": sorted(
            [[where, float(weight or 0)]
             for where, predicate, weight in roles_mod.triggers(doc)
             if predicate == rel],
            key=lambda row: row[0]),
    }
    if refs:
        payload["refs"] = sorted(refs, key=lambda row: str(row[0]))
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"),
                   ensure_ascii=False).encode("utf-8")).hexdigest()

# The spaCy label vocabulary is CLOSED and is the parent tier's key domain, but
# the ratified set enumerates it only as "(PERSON, ORG, PRODUCT, GPE, ...)".
#
# SCHEMA v6.3.29 (F11 amended): the parent
# tier is the fleet-owned vocabulary in references/ner_models.yaml, READ PER
# VERSION by `ner_models.parent_vocabulary` — these 18 at every version, plus
# the reserved OTHER from 6.3.29; from 6.3.29 a parent a declared NER model
# derives (`ner_models.declared_model_parents`). This constant stays the
# base set, and `tests/test_declared_ner_models.py` asserts it equals the
# registry's base, so the two can never disagree in silence.
SPACY_LABELS = frozenset({
    "PERSON", "NORP", "FAC", "ORG", "GPE", "LOC", "PRODUCT", "EVENT",
    "WORK_OF_ART", "LAW", "LANGUAGE", "DATE", "TIME", "PERCENT", "MONEY",
    "QUANTITY", "ORDINAL", "CARDINAL",
})

# `suppress` joined in schema v6.3.2 (SPEC F2): `ontology.suppress`, the
# type-less veto list. It is a sugar like the rest — entries are anchor
# objects — so it must be walked by `_entries`, or its refs and adornments
# would be checked by the scalar shape rule and every entry would pass.
SUGAR_FIELDS = ("anchors", "keywords", "stoplist", "self_reference", "negation",
                "suppress")

# KEY DOMAINS. A wildcard slot is not "any key": the dictionary declares what the
# keys may be ("KEY DOMAIN - uppercase, unique across the ontology"), and a gate
# that skips the check lets a wildcard swallow anything — including a killed key,
# which then passes silently. That is the failure this table exists to prevent.
LOWER_SNAKE = "lower_snake"
KEY_DOMAINS = {
    "<SPACY_TYPE>": "spacy_label",
    "<DOMAIN_TYPE>": "upper",
    "<REL_NAME>": LOWER_SNAKE,
    "<LIST_NAME>": LOWER_SNAKE,
    "<SECTION_NAME>": LOWER_SNAKE,
    "<DECORATOR_NAME>": LOWER_SNAKE,
    "<TEMPLATE_NAME>": LOWER_SNAKE,
    "<knob>": LOWER_SNAKE,
}


def _key_domain_problem(slot: str, key: str, parents: frozenset[str] = SPACY_LABELS) -> str:
    rule = KEY_DOMAINS.get(slot)
    if rule == "spacy_label" and key not in parents:
        return (f"{key!r} is not a spaCy label or a ruled parent, and no declared NER model derives it: "
                f"the parent tier's key domain is the CLOSED parent vocabulary at this schema version plus "
                f"the labels a declared model registers and its label_map targets ({', '.join(sorted(parents))}; "
                "references/ner_models.yaml). A new parent is a ruling, never an author's edit.")
    if rule == "upper" and not key.isupper():
        return f"{key!r} is not uppercase; the key domain is uppercase, unique."
    if rule == LOWER_SNAKE and not key.replace("_", "a").isalnum() or (
        rule == LOWER_SNAKE and key != key.lower()
    ):
        return f"{key!r} is not lower_snake; the key domain is lower_snake, unique."
    return ""


_BEDS = Path(__file__).resolve().parents[2] / "references/beds"

BED_KIND = "conformance_bed"

BED_DIRECTORY_FALLBACK = True

KIND_SLOT_SINCE = (6, 3, 11)


def declared_kind(data: dict) -> str:
    """The instance's `identity.kind`, or "" where it declares none."""
    return str(((data or {}).get("identity") or {}).get("kind") or "")


def _bed_directory(data: dict) -> bool:
    """The v4 detection: the name has hand-authored scenario tags under
    `references/beds/<name>/`. Narrowed to the authored file, so an empty
    directory does not make a bed."""
    name = str(((data or {}).get("identity") or {}).get("name") or "")
    return bool(name) and (_BEDS / name / "scenario-tags.yaml").is_file()


def is_conformance_bed(data: dict) -> bool:
    """True when the instance is a CONFORMANCE BED (PRD-120).

    Keyed on the declaration `identity.kind: conformance_bed`. Until the schema slot
    lands, the v4 directory detection also answers (`BED_DIRECTORY_FALLBACK`).
    """
    if declared_kind(data) == BED_KIND:
        return True
    if cues_mod._schema_version(data or {}) >= KIND_SLOT_SINCE:
        return False
    return BED_DIRECTORY_FALLBACK and _bed_directory(data)


def _find_ontology(data: dict) -> dict | None:
    """Find `ontology:` through dissolved wrappers — a legacy file keeps it
    inside `contract:`, and the two-tier check must still reach it."""
    if not isinstance(data, dict):
        return None
    if isinstance(data.get("ontology"), dict):
        return data["ontology"]
    for key in ("contract", "tuning"):
        found = _find_ontology(data.get(key))
        if found is not None:
            return found
    return None


@dataclass
class Finding:
    level: str
    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.level.upper():6s} {self.where}: {self.message}"


AM2_SESSION_KEY = "session"

AM2_PORTED_KEY = "ported_leaves"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def ported_leaves_defects(value) -> list[str]:
    """The shape a `ported_leaves` record must carry: a non-empty list of `{leaf, from: {session, candidate, sha}}`,
    `leaf` a dotted instance path, `sha` the candidate bundle's sha256, no leaf listed twice, no other key."""
    w = f"identity.provenance.{AM2_PORTED_KEY}"
    if not isinstance(value, list) or not value:
        return [f"{w} is not a non-empty list of {{leaf, from}} records"]
    d, seen = [], set()
    for i, e in enumerate(value):
        if not isinstance(e, dict) or set(e) != {"leaf", "from"}:
            d.append(f"{w}[{i}] must carry exactly `leaf` and `from`")
            continue
        leaf, src = e["leaf"], e["from"]
        if not isinstance(leaf, str) or not re.fullmatch(r"[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+", leaf):
            d.append(f"{w}[{i}].leaf is {leaf!r}, not a dotted instance path")
        elif leaf in seen:
            d.append(f"{w}[{i}].leaf {leaf!r} is listed twice")
        seen.add(leaf)
        if not isinstance(src, dict) or set(src) != {"session", "candidate", "sha"}:
            d.append(f"{w}[{i}].from must carry exactly `session`, `candidate` and `sha`")
        elif not (isinstance(src["session"], str) and src["session"] and isinstance(src["candidate"], str)
                  and src["candidate"] and isinstance(src["sha"], str) and _SHA256.match(src["sha"])):
            d.append(f"{w}[{i}].from needs a session id, a candidate label and a 64-hex sha256")
    return d


def _leaf_of(where: str) -> str:
    """The dotted instance leaf a lint location names: `<file>/ontology/P/T/keywords[2]` -> `ontology.P.T.keywords`,
    `<file>/relationships/R/anchors[3]/tokens[0]` -> `relationships.R.anchors`."""
    body = where.split("/", 1)[1] if "/" in where else where
    body = re.sub(r"\[\d+\](/tokens\[\d+\])?$", "", body)
    return body.replace("/", ".")


class Conformance:
    def __init__(self, dict_path: str | Path, pack_path: str | Path | None = None,
                 registry_vocabularies: dict | None = None):
        """`registry_vocabularies` closes the enum-from-engine-registry defers.

        The gate reported those as DEFERRED because the registry did not exist.
        It does now and carries `section_shape_classes`, so a value that is not
        in it is an error rather than a shrug — and an instance whose key field
        is permanently deferred is an instance nobody checked.
        """
        self.root = dictionary.load(dict_path)
        self.dict_path = Path(dict_path)
        self.findings: list[Finding] = []
        self.pack_index = uri_mod.PackIndex()
        self.pack_tokens: set[str] = set()
        if pack_path:
            result = loader.load_repaired(pack_path)
            if result.data:
                self.pack_index = uri_mod.index_pack(result.data)
                self.pack_tokens = self.pack_index.tokens()
        self.legacy = migration.by_key()
        # This VERSION's own renames, from the dictionary's `legacy_key_index:`
        # header. Kept apart from `self.legacy` on purpose: that map is the v6.3
        # LINE's kill register, shared by every dictionary on the line, and a
        # rename that happened BETWEEN two live v6.3 versions is legal in the
        # earlier one. Folding it in would make the 6.3.2 dictionary report its
        # own valid `window_tokens` as renamed.
        self.renamed: list[deprecations.Rename] = deprecations.renames_from_index(
            self.root.legacy_key_index)
        # This VERSION's own DEPRECATIONS, from the same header, kept apart from
        # the renames for the same per-version reason: `hub_eligible` is VALID in
        # 6.3.3 and the 6.3.3 dictionary must keep saying so. Read through
        # `deprecations.from_index`, which REFUSES a malformed entry rather than
        # skipping it — a skipped entry is a deprecation the dictionary claims and
        # no gate enforces, and it would present as a clean gate run.
        self.deprecated: list[deprecations.Deprecation] = deprecations.from_index(
            self.root.legacy_key_index)
        # This VERSION's own `bind_contract:` — the CLOSED kind vocabularies for
        # `anchors[].bind` (schema v6.3.6). Kept on the gate for the same
        # per-version reason the two above are: a dictionary that does not
        # declare the header admits no `bind` at all, and v6.3.1 through v6.3.5
        # must go on saying so rather than inheriting a later version's slot.
        # Read through `bind.contract`, which REFUSES a malformed header rather
        # than returning an empty one — an empty vocabulary is a slot nobody can
        # use, and it would present as a clean gate run.
        self.bind_contract = bind_mod.with_later_kinds(
            bind_mod.contract(self.root), self.root.schema_version)
        # This VERSION's own `role_contract:` — the CLOSED role vocabulary and
        # the supported COMBINATIONS for a multi-role `use:` (schema v6.3.7).
        # Kept on the gate for the same per-version reason the three above are: a
        # dictionary that does not declare the header admits no list `use:` at
        # all, and v6.3.1 through v6.3.6 must go on saying so rather than
        # inheriting a later version's shape. `roles.contract` REFUSES a
        # malformed header rather than returning an empty one.
        self.role_contract = roles_mod.contract(self.root)
        # determiners` is ratified the pack is what judges a token and this
        # repo's copy stops being consulted. `selfref.contract` REFUSES a
        # malformed contract rather than returning an empty one: an empty
        # contract is a rule nobody enforces and it presents as a clean run.
        self.selfref_contract = selfref_mod.resolve_classes(
            selfref_mod.contract(), self.pack_index)
        self.vocabularies = registry_vocabularies or {}
        # The parent tier's key domain AT THIS DICTIONARY'S VERSION (schema v6.3.29: the
        # registry's ruled and reserved parents join; every earlier version keeps the 18).
        # Per instance, `check_instance` adds the parents its declared models derive.
        self.parent_vocabulary = ner_models_mod.parent_vocabulary(str(self.root.schema_version or ""))
        self._doc_parent_vocabulary = self.parent_vocabulary
        # Every field name the dictionary declares, and where. A key in the
        # wrong place is a different problem from an unknown key, and the author
        # needs to be told which one they have.
        self.declared: dict[str, list[str]] = {}
        for node in self.root.walk():
            if node.path:
                self.declared.setdefault(node.name, []).append("/".join(node.path))

    # -- entry points ------------------------------------------------------
    def check_dictionary(self) -> list[Finding]:
        """Check the dictionary against itself: it must load, and its examples
        must match the types it declares."""
        out: list[Finding] = []
        for repair in self.root.repairs:
            out.append(Finding(ERROR, self.dict_path.name, repair.describe()))
        for node in dictionary.leaves(self.root):
            verdict = shapes.check_node(node)
            where = f"{self.dict_path.name}:{'/'.join(node.path)}"
            if verdict.status in (shapes.MISMATCH, shapes.UNPARSEABLE):
                out.append(Finding(ERROR, where, f"{verdict.status} — {verdict.detail}"))
            elif verdict.status == shapes.DEFERRED:
                out.append(Finding(DEFER, where, verdict.detail))
        self.findings.extend(out)
        return out

    def check_instance(self, instance_path: str | Path, *,
                       record_path: str | Path | None = None) -> list[Finding]:
        """`record_path` is where the file WILL live when it is judged from a scratch
        copy (a generator checking an emission before writing it): the genre
        normalizer grandfather list is keyed by the path of record."""
        result = loader.load_repaired(instance_path)
        name = Path(instance_path).name
        self._instance_path = Path(instance_path)
        self._record_path = Path(record_path) if record_path is not None else Path(instance_path)
        out: list[Finding] = []
        for repair in result.repairs:
            out.append(Finding(ERROR, name, repair.describe()))
        if result.data is None:
            out.append(Finding(ERROR, name, f"will not load — {result.error}"))
            self.findings.extend(out)
            return out
        self._bed_instance = is_conformance_bed(result.data)
        prov = ((result.data.get("identity") or {}).get("provenance") or {}) if isinstance(result.data, dict) else {}
        stamped = bool(prov.get("bootstrap_edit")) or bool(prov.get("session"))
        record = prov.get(AM2_PORTED_KEY)
        self._ported_leaves = (frozenset(e["leaf"] for e in record)
                               if stamped and record is not None and not ported_leaves_defects(record) else frozenset())
        # Slots and families only a LATER schema version declares (v6.3.13),
        # through the reader `compile_v63` uses, so both gates give one answer.
        # A top-level slot is reported by `_unknown` in place of "unknown key".
        if self._is_v7_pack():
            out.extend(self._head_field(result.data, name))
            out.extend(self._walk(result.data, self.root, (name,)))
            out.extend(self._v7_strings_only(result.data, name))
            out.extend(self._v7_pattern_blocks(result.data, name))
            self.findings.extend(out)
            return out
        later = later_slots_mod.undeclared(result.data, version=self.root.schema_version) \
            if isinstance(result.data, dict) else []
        self._later_slots = {where: message for where, message in later if "." not in where}
        # A NESTED later field (v6.3.14 onward) is also reported by `_unknown`, in
        # place of its generic "unknown key", when the walk reaches it; whatever the
        # walk does not reach (an evidence-family cell) is added after it.
        self._later_paths = {f"{name}/{where.replace('.', '/')}": message
                             for where, message in later if "." in where}
        self._later_reported: set[str] = set()
        # from 6.3.29 a parent beyond the static vocabulary is legal when this instance's
        # declared models derive it (a registered label its label_map targets) — the compile's rule.
        derived = frozenset()
        if isinstance(result.data, dict) and \
                ner_models_mod._version_of(self.root.schema_version) >= ner_models_mod.V6329:
            derived = ner_models_mod.declared_model_parents(result.data)
        self._doc_parent_vocabulary = self.parent_vocabulary | derived
        out.extend(self._head_field(result.data, name))
        out.extend(self._walk(result.data, self.root, (name,)))
        out.extend(Finding(ERROR, path, message)
                   for path, message in self._later_paths.items()
                   if path not in self._later_reported)
        out.extend(self._aliases(result.data, name))
        out.extend(self._two_tier(result.data, name))
        out.extend(self._self_reference_shape(result.data, name))
        out.extend(self._bind_token_conflicts(result.data, name))
        out.extend(self._cues(result.data, name))
        out.extend(self._subject_coreference(result.data, name))
        out.extend(self._compound_formation(result.data, name))
        out.extend(self._model_labels(result.data, name))
        out.extend(self._co_member(result.data, name))
        out.extend(self._seeding_floor(result.data, name))
        out.extend(self._cue_fold(result.data, name))
        out.extend(self._embedded_master(result.data, name))
        out.extend(self._list_vote(result.data, name))
        out.extend(self._rel_mass(result.data, name))
        out.extend(self._zero_determiner(result.data, name))
        out.extend(self._self_reference_case(result.data, name))
        out.extend(self._anchor_birth(result.data, name))
        out.extend(self._master_ref(result.data, name))
        out.extend(self._null_prior(result.data, name))
        out.extend(self._direction(result.data, name))
        out.extend(self._hierarchy(result.data, name))
        out.extend(self._subtype_prior(result.data, name))
        out.extend(self._per_type_maps(result.data, name))
        out.extend(self._ingest_chain(result.data, name))
        out.extend(self._ner_models(result.data, name))
        out.extend(self._section_classes(result.data, name))
        out.extend(self._declared_provenance_stamps(result.data, name))
        out.extend(self._skeleton(result.data, name))
        self.findings.extend(out)
        return out

    @staticmethod
    def _v7_strings_only(data, name: str) -> list[Finding]:
        """Pack schema 7.0's rule: a word block holds strings only (CTO ruling L5; BUG-923). A bare `no` loads as
        a boolean and every reader then drops or mis-spells it, so the gate refuses any non-string element of a
        block's `values` (or of a class list of a classed block)."""
        out = []
        if not isinstance(data, dict):
            return out
        for section in ("vocabulary", "word_classes", "morphology", "semantics"):
            for block, body in (data.get(section) or {}).items():
                vals = body.get("values") if isinstance(body, dict) else None
                lists = vals.items() if isinstance(vals, dict) else [("", vals)] if isinstance(vals, list) else []
                for cls, lst in lists:
                    for i, v in enumerate(lst if isinstance(lst, list) else []):
                        if not isinstance(v, str):
                            where = f"{name}/{section}/{block}/values" + (f"/{cls}" if cls else "") + f"[{i}]"
                            out.append(Finding(ERROR, where, f"{v!r} is a {type(v).__name__}, not a string: a word "
                                               "block holds strings only (pack schema 7.0; quote it)"))
        return out

    @staticmethod
    def _v7_pattern_blocks(data, name: str) -> list[Finding]:
        """Pack schema 7.0's written-form pattern blocks (CEO ruling F1; CTO F5): every entry is exactly
        {key, pattern, meaning, enabled}, keys are unique, and every pattern COMPILES with the `regex` module, the
        one kgspin-core declares (scripts/v63/patterns.py states the rule once)."""
        from . import patterns as patterns_mod
        out = []
        if not isinstance(data, dict):
            return out
        for section in patterns_mod.SECTIONS:
            for block, body in (data.get(section) or {}).items():
                if isinstance(body, dict) and "entries" in body and block not in (
                        "legal_forms", "corporate_legal_forms", "honorifics"):
                    out.extend(Finding(ERROR, f"{name}/{section}/{block}", p)
                               for p in patterns_mod.problems(block, body))
        return out

    def _is_v7_pack(self) -> bool:
        major = str(self.root.schema_version or "").split(".")[0]
        return getattr(self.root, "artifact", "") == "linguistic_pack" and major.isdigit() and int(major) >= 7

    # -- checks ------------------------------------------------------------
    def _head_field(self, data: dict, name: str) -> list[Finding]:
        """The schema-version field must be the head of the file (CEO ruling)."""
        head_fields = {"bundle_schema_version", "pack_schema_version",
                       "pipeline_schema_version", "genre_schema_version"}
        keys = list(data)
        if not keys:
            return [Finding(ERROR, name, "file is empty")]
        first = keys[0]
        if first == "include" and len(keys) > 1:
            first = keys[1]                              # schema 6.3.47: `include:` may precede the identity block
        if first in head_fields:
            return []
        if first == "identity" and isinstance(data["identity"], dict):
            inner = list(data["identity"])
            if inner and inner[0] in head_fields:
                return []
            return [Finding(
                ERROR, f"{name}:identity",
                f"the schema-version field must head the file; identity opens with "
                f"{inner[0]!r}" if inner else "identity is empty",
            )]
        return [Finding(
            ERROR, name,
            f"the file opens with {first!r}; the schema-version field must be the "
            "head of the YAML",
        )]

    def _walk(self, node: object, spec: dictionary.Node, path: tuple[str, ...]) -> list[Finding]:
        out: list[Finding] = []
        if not isinstance(node, dict):
            return out
        for key, value in node.items():
            where = "/".join(path + (key,))
            if key.startswith("_"):
                continue
            child = spec.children.get(key)
            if child is None and key in self.legacy:
                # Look the killed key up BEFORE the wildcard slot: `<SPACY_TYPE>`
                # matches any key, so without this a dead wrapper resolves as a
                # perfectly good type name and the author is never told.
                child = None
            elif child is None:
                slot = spec.wildcard_child()
                if slot is not None:
                    problem = _key_domain_problem(slot.name, key, self._doc_parent_vocabulary)
                    if problem:
                        out.append(Finding(ERROR, where, problem))
                    child = slot
            if child is None:
                entry = self.legacy.get(key)
                if entry is not None and entry.transparent and isinstance(value, dict):
                    # The wrapper is dead and its children re-attach here, so
                    # keep walking: the author needs every key inside it named.
                    out.append(Finding(LEGACY, where, entry.loud_failure))
                    out.extend(self._walk(value, spec, path))
                    continue
                if path[-2:] == ("identity", "provenance") and key == AM2_SESSION_KEY:
                    from . import surface as surface_mod
                    out.extend(Finding(ERROR, where, d) for d in (
                        surface_mod._session_defects(value) if isinstance(value, dict)
                        else [f"{surface_mod.SESSION_STAMP} is {type(value).__name__}, not a mapping"]))
                    continue
                if path[-2:] == ("identity", "provenance") and key == AM2_PORTED_KEY:
                    out.extend(Finding(ERROR, where, d) for d in ported_leaves_defects(value))
                    continue
                if spec.children and re.match(r"^map\b", " ".join((spec.value or "").split()), re.I):
                    verdict = shapes.check(spec.value, {key: value})
                    if verdict.status == shapes.MISMATCH:
                        out.append(Finding(ERROR, where, verdict.detail))
                    continue
                out.append(self._unknown(key, where))
                continue
            if child.issued_only:
                out.append(Finding(
                    ERROR, where,
                    "issued-only: this field is compiler-stamped. Hand-writing one "
                    "is a gate error (MODEL.md sect. 2).",
                ))
                continue
            if child.schema_default:
                out.append(Finding(
                    ERROR, where,
                    f"schema-default: the schema fixes this behaviour for every predicate "
                    f"(`{child.schema_default}`); there is no per-bundle switch, so an "
                    "instance may not write it (schema v6.3.15, CTO RR-4 / RR-5).",
                ))
                continue
            if key in SUGAR_FIELDS and isinstance(value, list):
                out.extend(self._entries(value, key, where))
                continue
            if child.children and isinstance(value, dict):
                out.extend(self._walk(value, child, path + (key,)))
                continue
            if child.value:
                enum = self._registry_enum(child)
                if enum is not None:
                    if value not in enum:
                        out.append(Finding(
                            ERROR, where,
                            f"{value!r} is not in the engine registry's "
                            f"{child.name} vocabulary ({', '.join(sorted(enum))})",
                        ))
                    continue
                verdict = shapes.check(child.value, value)
                if verdict.status == shapes.MISMATCH:
                    out.append(Finding(ERROR, where, verdict.detail))
                elif verdict.status == shapes.DEFERRED:
                    out.append(Finding(DEFER, where, verdict.detail))
        return out

    def explain(self, key: str, where: str = "<key>") -> Finding:
        """What this gate says about one key it does not recognise.

        Public because it is the G-E contract: the loud-failure tests assert on
        exactly this, for every entry in the migration map.
        """
        return self._unknown(key, where)

    def _registry_enum(self, node) -> set[str] | None:
        """The registry vocabulary this field defers to, if it declares one."""
        if "engine-registry" not in (node.value or "").lower():
            return None
        for name, members in self.vocabularies.items():
            if node.name in name or name.startswith(node.name):
                return set(members)
        return None

    def _renamed(self, key: str, where: str) -> Finding | None:
        """This version's own rename, if the key is one and it is in the place
        the index says it was.

        The PLACE matters. `window_tokens` is a renamed domain field under
        `licensing_cue` and, elsewhere, the name of a dead pipeline knob — which
        is the whole reason the rename happened. A gate that answered on the
        name alone would hand the author of some future `window_tokens` the
        wrong destination, and re-create the collision inside the error message.
        """
        for entry in self.renamed:
            if key == entry.key and entry.applies_at(where):
                return Finding(LEGACY, where, entry.loud_failure)
        return None

    def _deprecated(self, key: str, where: str) -> Finding | None:
        """This version's own deprecation, if the key is one.

        A DEPRECATION has no destination, so the message carries what the author
        actually needs instead: the disposition line, the reason the field was
        removed, and the ruling — plus the version it was legal through, so an
        author who meant to keep the key knows which dictionary still declares it.
        """
        for entry in self.deprecated:
            if key == entry.key and entry.applies_at(where):
                return Finding(LEGACY, where, entry.loud_failure)
        return None

    def _aliases(self, data: object, name: str) -> list[Finding]:
        """`gliner_label_aliases` (v6.3.13) in a shape kgspin-core refuses at load.
        Only where this version declares the slot; below it the key is refused as
        undeclared and its contents are beside the point."""
        if not isinstance(data, dict) or later_slots_mod.ALIAS_SLOT not in self.root.children:
            return []
        out = [Finding(ERROR, f"{name}/{later_slots_mod.ALIAS_SLOT}", problem)
               for problem in later_slots_mod.alias_problems(data)]
        # Schema v6.3.14 `sections.<name>.key_value_templates`, where this version
        # declares it — the rules `compile_v63` refuses on, so both gates agree.
        section = self.root.children.get("sections")
        wildcard = section.wildcard_child() if section else None
        if wildcard is not None and later_slots_mod.KV_FIELD in wildcard.children:
            out.extend(Finding(ERROR, f"{name}/sections", problem)
                       for problem in later_slots_mod.kv_template_problems(data))
        return out

    def _unknown(self, key: str, where: str) -> Finding:
        later = getattr(self, "_later_slots", {}).get(key)
        if later is not None and where.count("/") == 1:
            return Finding(ERROR, where, later)
        nested = getattr(self, "_later_paths", {}).get(where)
        if nested is not None:
            self._later_reported.add(where)
            return Finding(ERROR, where, nested)
        # Deprecations first. The two sets are disjoint by construction (a key
        # cannot both survive under a new name and not survive), and a test
        # asserts it rather than leaving the order to carry the claim.
        gone = self._deprecated(key, where)
        if gone is not None:
            return gone
        renamed = self._renamed(key, where)
        if renamed is not None:
            return renamed
        entry = self.legacy.get(key)
        if entry is not None:
            message = entry.loud_failure
            others = [k for k in migration.collisions().get(key, []) if k != entry.key]
            if others:
                message += (
                    f" (the name is also claimed by {', '.join(others)} — say which "
                    "you mean)"
                )
            return Finding(LEGACY, where, message)
        elsewhere = self.declared.get(key)
        if elsewhere:
            return Finding(
                ERROR, where,
                f"{key!r} is declared at {', '.join(elsewhere)} — it is in the wrong "
                "place here, not unknown",
            )
        return Finding(ERROR, where, f"unknown key {key!r} — not in the dictionary")

    def _entries(self, entries: list, sugar: str, where: str) -> list[Finding]:
        out: list[Finding] = []
        for i, entry in enumerate(entries):
            spot = f"{where}[{i}]"
            effective = adornments.render(entry, sugar)
            for problem in effective.problems:
                out.append(Finding(ERROR, spot, problem))
            out.extend(self._tokens(effective.tokens, spot, sugar=sugar))
            # The `bind` adornment (schema v6.3.6). `adornments.py` ADMITS it on
            # the `anchors` sugar and declares no legal values, deliberately: the
            # legal values are two CLOSED vocabularies in the dictionary's own
            # `bind_contract:` header, and a copy of them in the adornment table
            # would be a second opinion about which kinds exist. So the kinds are
            # checked HERE, where both the contract and the PATH are in hand —
            # the path being what separates a relationship anchor (which has
            # seats) from a type anchor (which does not).
            out.extend(self._bind(entry, spot))
            # The MULTI-ROLE `use:` (schema v6.3.7), on the same argument as
            # `bind` directly above: `adornments.py` ADMITS the two role
            # sub-blocks and declares no legal values, because the legal fields
            # are the dictionary's `role_contract:` header — and the roles are
            # checked HERE, where both the contract and the PATH are in hand.
            # The path is what separates a DOMAIN-TYPE anchor (where the shape
            # is legal) from the parent tier and the relationship tier.
            out.extend(self._roles(entry, spot))
        for message in adornments.a17_violations(entries, sugar):
            out.append(Finding(WARN, where, message))
        return out

    def _bind(self, entry: object, where: str) -> list[Finding]:
        """Findings for the `bind` on ONE anchor entry, if it carries one.

        `declared` is keyed on whether THIS dictionary declares `bind_contract:`,
        not on a version number: the header is the declaration, and a floor in
        this gate would be a second opinion about which versions admit the slot.
        """
        problems = bind_mod.check_entry_at(
            where, entry, self.bind_contract,
            declared=self.bind_contract.declares())
        return [Finding(ERROR if p.level == bind_mod.ERROR else WARN, where,
                        p.message)
                for p in problems]

    def _roles(self, entry: object, where: str) -> list[Finding]:
        """Findings for the multi-role `use:` on ONE anchor entry, if it has one.

        `declared` is keyed on whether THIS dictionary declares `role_contract:`,
        not on a version number: the header is the declaration, and a floor in
        this gate would be a second opinion about which versions admit the shape.
        """
        problems = roles_mod.check_entry_at(
            where, entry, self.role_contract,
            declared=self.role_contract.declares())
        return [Finding(ERROR if p.level == roles_mod.ERROR else WARN, where,
                        p.message)
                for p in problems]

    def _cues(self, data: dict, name: str) -> list[Finding]:
        """The v6.3.7 cue sets and the two invariants that span the document.

        DOCUMENT-LEVEL, and it has to be: a trigger ROLE sums into a predicate's
        cue total from `ontology:`, and the type-signature invariant is a fact
        about a PAIR of predicates. `_walk` is handed one block at a time with
        the rest of the document nowhere in sight.

        A TRIGGER PREDICATE THAT NAMES NOTHING is checked here for the same
        reason, and it is the check that makes the trigger role worth declaring:
        a trigger pointing at a predicate this instance does not carry
        contributes to nothing and reads exactly like a trigger that works.
        """
        declared = self.role_contract.declares()
        out: list[Finding] = []
        ref_declared = cues_mod.ref_declared(self.root)
        for rel, block in cues_mod.blocks(data):
            for problem in cues_mod.check_block(block, declared=declared,
                                                ref_declared_=ref_declared):
                out.append(Finding(
                    ERROR if problem.level == cues_mod.ERROR else WARN,
                    f"{name}:relationships/{rel}/cues", problem.message))
        if not declared:
            return out
        for problem in roles_mod.unresolved_predicates(data):
            out.append(Finding(ERROR, f"{name}:ontology", problem.message))
        for problem in cues_mod.unsatisfiable(data):
            out.append(Finding(ERROR, f"{name}:relationships", problem.message))
        for problem in cues_mod.ambiguous_type_signatures(data):
            out.append(Finding(ERROR, f"{name}:relationships", problem.message))
        # A cue block on a relationship that arms no scoring seat: the engine refuses to load it.
        for message in cue_reach_mod.messages(data):
            out.append(Finding(ERROR, f"{name}:relationships", message))
        for problem in cues_mod.formation_warnings(data):
            out.append(Finding(WARN, f"{name}:relationships", problem.message))
        return out

    def _compound_formation(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.24's `compound_formation`, checked against the document.

        DOCUMENT-LEVEL for the reason `_cues` is: the predicate it names lives in
        `relationships:`, and `_walk` sees one block at a time. The shapes (`from`,
        `to`, `enabled`, and every `surface_policy` value) are the dictionary's
        `value:` lines, which the walk already checks. Runs only on a dictionary that
        declares the slot; below 6.3.24 `later_slots` has already refused the key.
        """
        if not isinstance(data, dict) or surface_policy_mod.FORMATION_SLOT not in self.root.children:
            return []
        return [Finding(ERROR, f"{name}/{surface_policy_mod.FORMATION_SLOT}", problem)
                for problem in surface_policy_mod.formation_problems(data)]

    def _model_labels(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.25's model labels, checked against the document.

        DOCUMENT-LEVEL for the reason `_compound_formation` is: `plain_set` needs every TYPE to
        carry a label, and the predicate labels are all-or-nothing across `relationships:` —
        `_walk` sees one block at a time. Runs only on a dictionary that declares the mode;
        below 6.3.25 `later_slots` has already refused the keys.
        """
        if not isinstance(data, dict) or model_labels_mod.MODE_SLOT not in self.root.children:
            return []
        return [Finding(ERROR, f"{name}/model_label", problem)
                for problem in model_labels_mod.problems(data)]

    def _co_member(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.26's `co_member_pairs` cells, checked against the document.

        DOCUMENT-LEVEL because a cell's KEY must be one of the instance's own declared domain
        types, which `_walk` (one block at a time) cannot see; the value shape is also the
        `value:` line's, and `scripts/v63/co_member.py` states it once for both gates. Runs only
        on a dictionary that declares the slot; below 6.3.26 `later_slots` has already refused it.
        """
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        formation = rel.children.get("formation") if rel is not None else None
        if not isinstance(data, dict) or formation is None or co_member_mod.SLOT not in formation.children:
            return []
        return [Finding(ERROR, f"{name}/{co_member_mod.SLOT}", problem)
                for problem in co_member_mod.problems(data)]

    def _seeding_floor(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.28's three relationship levers, checked against the document.

        The value shapes are the `value:` lines', and `scripts/v63/seeding_floor.py` states them once
        for both gates. Runs only on a dictionary that declares the floor; below 6.3.28 `later_slots`
        has already refused all three.
        """
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or seeding_floor_mod.FLOOR not in rel.children:
            return []
        return [Finding(ERROR, f"{name}/{seeding_floor_mod.FLOOR}", problem)
                for problem in seeding_floor_mod.problems(data)]

    def _cue_fold(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.30's per-predicate cue fold, checked against the document.

        The value shape is the `value:` line's, and `scripts/v63/cue_fold.py` states the refusals once
        for both gates. Runs only on a dictionary that declares the slot; below 6.3.30 `later_slots`
        has already refused it.
        """
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or cue_fold_mod.SLOT not in rel.children:
            return []
        return [Finding(ERROR, f"{name}/{cue_fold_mod.SLOT}", problem)
                for problem in cue_fold_mod.problems(data)]

    def _embedded_master(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.31's embedded-master claim, checked against the document.

        `scripts/v63/embedded_master.py` states the refusals once for both gates. Runs only on a dictionary that
        declares the slot; below 6.3.31 `later_slots` has already refused every new key by name.
        """
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or embedded_master_mod.SLOT not in rel.children:
            return []
        return [Finding(ERROR, f"{name}/{embedded_master_mod.SLOT}", problem)
                for problem in embedded_master_mod.problems(data)]

    def _list_vote(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.42's `list_vote`, checked against the document.

        `scripts/v63/list_vote.py` states the refusals once for both gates. Runs only on a dictionary that declares
        the slot; below 6.3.42 `later_slots` has already refused the key by name.
        """
        if not isinstance(data, dict) or list_vote_mod.SLOT not in self.root.children:
            return []
        return [Finding(ERROR, f"{name}/{list_vote_mod.SLOT}", problem) for problem in list_vote_mod.problems(data)]

    def _rel_mass(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.35's relationship collapse, checked against the document.

        `scripts/v63/rel_mass.py` states the refusals once for both gates. Runs only on a dictionary that declares
        the slot; below 6.3.35 `later_slots` has already refused `evidence_weights` by name.
        """
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or rel_mass_mod.SLOT not in rel.children:
            return []
        return [Finding(ERROR, f"{name}/{rel_mass_mod.SLOT}", problem) for problem in rel_mass_mod.problems(data)]

    def _anchor_birth(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.37's anchor birth (`birth`, `birth_max_tokens`), checked by `scripts/v63/anchor_birth.py`, the
        reader compile also calls."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{anchor_birth_mod.KEY}", problem) for problem in anchor_birth_mod.problems(data)]

    def _self_reference_case(self, data: dict, name: str) -> list[Finding]:
        """`protagonist.self_reference[].case` from 6.3.48: `positional` is not legal (`scripts/v63/self_reference_case.py`,
        the one reader both gates call; CTO b116, b123)."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/protagonist/self_reference", problem)
                for problem in self_reference_case_mod.problems(data)]

    def _zero_determiner(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.36's zero-determiner sieve, checked against the document.

        `scripts/v63/zero_determiner.py` states the refusals once for both gates: below 6.3.36, without `case:
        positional`, not a boolean, or on any list but a domain type's stoplist.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{zero_determiner_mod.KEY}", problem)
                for problem in zero_determiner_mod.problems(data)]

    def _master_ref(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.32's master reference by snapshot hash, checked against the document.

        `scripts/v63/master_ref.py` states the refusals once for both gates; it is silent below 6.3.32, so
        every earlier dictionary (and lorem's 6.3.31 `@v1` tags) is judged exactly as before.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{master_ref_mod.SLOT}", problem)
                for problem in master_ref_mod.problems(data)]

    def _null_prior(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.33's null-hypothesis prior, checked against the document.

        `scripts/v63/null_prior.py` states the refusals once for both gates; it is silent below 6.3.33 (where
        `later_slots` refuses the keys by name), so every earlier dictionary is judged exactly as before.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{null_prior_mod.CONTAINER}.{null_prior_mod.SLOT}", problem)
                for problem in null_prior_mod.problems(data)]

    def _per_type_maps(self, data: dict, name: str) -> list[Finding]:
        """Every per-type map on a relation keyed only by the relation's declared seat types (BUG-529/530).

        DOCUMENT-LEVEL because a cell's KEY is checked against the SAME predicate's `subject_types` /
        `object_types`, which `_walk` (one block at a time) cannot see; `scripts/v63/per_type_maps.py` states the
        rule once for both gates. Runs only on a dictionary whose relationship template declares `seats` or
        `formation` (the maps' parents).
        """
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or not ({"seats", "formation"} & set(rel.children)):
            return []
        return [Finding(ERROR, f"{name}/per_type_map", problem)
                for problem in per_type_maps_mod.problems(data)]

    def _direction(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.27's predicate `direction`, its `symmetric` alias, and `protagonist_role` on an
        undirected predicate — DOCUMENT-LEVEL because the alias, the direction and the role are three
        keys of one predicate judged together. `scripts/v63/direction.py` states the rules once for
        both gates. Runs only on a dictionary that declares the slot."""
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or direction_mod.SLOT not in rel.children:
            return []
        return [Finding(ERROR, f"{name}/{direction_mod.SLOT}", problem)
                for problem in direction_mod.problems(data)]

    def _hierarchy(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.44's `relationships.<REL>.hierarchy` (rule 7): shape, and never on an undirected predicate.
        `scripts/v63/hierarchy.py` states the rules once for both gates. Runs only on a dictionary that declares it."""
        rels = self.root.children.get("relationships")
        rel = rels.children.get("<REL_NAME>") if rels is not None else None
        if not isinstance(data, dict) or rel is None or hierarchy_mod.SLOT not in rel.children:
            return []
        return [Finding(ERROR, f"{name}/{hierarchy_mod.SLOT}", problem) for problem in hierarchy_mod.problems(data)]

    def _subtype_prior(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.27's spaCy subtype priors — a CELL MEMBER the skeleton does not model (as
        `normalization` is not), so checked here against the document: shape, range, lineage, family
        and the row-sum invariant. `scripts/v63/subtype_prior.py` reads the declaring family from the
        instance's own archived version, so a prior below 6.3.27 is refused by name."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{subtype_prior_mod.MEMBER}", problem)
                for problem in subtype_prior_mod.problems(data)]

    def _subject_coreference(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.11's `subject_coreference` TYPE SET, checked against the document.

        DOCUMENT-LEVEL for the reason `_cues` is: a parent resolves through
        `ontology:` and the result is judged against the predicate's own
        `subject_types`, and `_walk` sees one block at a time. The shape half (a word,
        a string, a list of strings) is the dictionary's `value:`; this is the half a
        shape cannot express — the names exist, and the resolved set fits the seat.
        Below 6.3.11 the enum is the whole rule, so nothing runs here.
        """
        if cues_mod._schema_version(data or {}) < cues_mod.V6311:
            return []
        return [Finding(ERROR, f"{name}:relationships", problem.message)
                for problem in cues_mod.subject_coreference_problems(data)]

    def _ingest_chain(self, data: dict, name: str) -> list[Finding]:
        """The declared ingest chain on a GENRE (CEO ruling 2026-09-11).

        WARN and never ERROR, by the ruling: every genre in the fleet predates
        the slot, so refusing would take the fleet down to land a declaration.
        The warning names the gap, and it reaches a reader through the gate
        report, which runs over every genre.

        KEYED ON THE ARTIFACT KIND, not on "does this document have an `ingest`
        key". A domain bundle has no ingest chain and never will — warning that
        it has not declared one would be a gate reporting on a question it should
        not be asking, and it is the fastest way to teach readers to skip
        warnings.
        """
        if not isinstance(data, dict):
            return []
        identity = data.get("identity") if isinstance(data.get("identity"), dict) else {}
        is_genre = ("genre_schema_version" in data
                    or "genre_schema_version" in (identity or {}))
        if not is_genre:
            return []
        out = [Finding(WARN, f"{name}:ingest", message)
               for message in ingest_mod.notices(data, where=name)]
        # every `@UNREGISTERED` already on disk is grandfathered by exact entry, so
        # this refuses only a NEW one, an unpinned version, or a name the registry
        # does not list — each by its code.
        path = getattr(self, "_instance_path", None)
        if path is not None and path.is_file():
            out.extend(Finding(ERROR, f"{name}:{r.field}", str(r))
                       for r in normalizer_registry_mod.refusals(
                           data, path=self._record_path, data=path.read_bytes()))
        return out

    def _ner_models(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.29's declared NER models and reserved parent, through the reader
        `compile_v63` uses (`scripts/v63/ner_models.py`), so both gates refuse with one text.
        A GENRE's `ner_models_override` is judged without a domain (the dangling-parent check
        is each domain compile's); a BUNDLE's `ner_models` and OTHER rules from 6.3.29 on.
        The version is the dictionary's — the one this gate was handed — so a scratch copy
        judged against 6.3.29 is held to 6.3.29."""
        if not isinstance(data, dict):
            return []
        identity = data.get("identity") if isinstance(data.get("identity"), dict) else {}
        if "genre_schema_version" in data or "genre_schema_version" in (identity or {}):
            return [Finding(ERROR, f"{name}:{ner_models_mod.GENRE_SLOT}", p)
                    for p in ner_models_mod.genre_problems(data)]
        doc = {**data, "identity": {**(identity or {}),
                                    "bundle_schema_version": str(self.root.schema_version or "")}}
        return [Finding(ERROR, f"{name}:{ner_models_mod.SLOT}", p)
                for p in ner_models_mod.bundle_problems(doc)]

    def _section_classes(self, data: dict, name: str) -> list[Finding]:
        """A GENRE's structural classes and routes (sprint-adr108-phase2-20261102 row A0), through the one
        reader (`scripts/v63/section_classes.py`), each refusal by its key. Genres only, and only when the
        dictionary this gate was handed declares the slot: a domain bundle has no section classes."""
        if not isinstance(data, dict):
            return []
        identity = data.get("identity") if isinstance(data.get("identity"), dict) else {}
        if "genre_schema_version" not in data and "genre_schema_version" not in (identity or {}):
            return []
        if section_classes_mod.SLOT not in self.root.children:
            return []
        return [Finding(ERROR, f"{name}:{where}", message)
                for where, _key, message in section_classes_mod.problems(data, schema_path=self.dict_path)]

    def _declared_provenance_stamps(self, data: dict, name: str) -> list[Finding]:
        """The ADR-015 Amendment 2 stamps, where the DICTIONARY declares them (schema v6.3.29
        on). The walk shape-checks the declared slot only as a map/list, so the stamp's own
        shape check runs here — the same check `_walk`'s code exemption runs for 6.3.25-6.3.28,
        which do not declare the slot (backlog TD-adr015-am2-session-stamp-dictionary-declaration)."""
        if not isinstance(data, dict):
            return []
        identity_spec = self.root.children.get("identity")
        prov_spec = identity_spec.children.get("provenance") if identity_spec is not None else None
        if prov_spec is None:
            return []
        prov = ((data.get("identity") or {}).get("provenance") or {}) \
            if isinstance(data.get("identity"), dict) else {}
        out: list[Finding] = []
        where = f"{name}/identity/provenance"
        if AM2_SESSION_KEY in prov_spec.children and AM2_SESSION_KEY in prov:
            from . import surface as surface_mod
            value = prov[AM2_SESSION_KEY]
            out.extend(Finding(ERROR, f"{where}/{AM2_SESSION_KEY}", d) for d in (
                surface_mod._session_defects(value) if isinstance(value, dict)
                else [f"{surface_mod.SESSION_STAMP} is {type(value).__name__}, not a mapping"]))
        if AM2_PORTED_KEY in prov_spec.children and AM2_PORTED_KEY in prov:
            out.extend(Finding(ERROR, f"{where}/{AM2_PORTED_KEY}", d)
                       for d in ported_leaves_defects(prov[AM2_PORTED_KEY]))
        return out

    def _skeleton(self, data: dict, name: str) -> list[Finding]:
        """A genre that says `identity.status: skeleton` carries semantics only.

        ADDED 2026-09-28 (sprint-genre-skeletons-all-corpora-20260928; CEO "if not
        as just skeletons"). A skeleton exists so a corpus can be BOUND to a genre
        before anyone has read that corpus for its layout. Structure in it would be
        a region nobody measured, and a domain's `sections:` toggles would point at
        it; a pipeline in it would be a routing nobody chose. Keyed on the DECLARED
        status, so a `designed` genre — and every genre that predates the slot — is
        untouched.
        """
        if not isinstance(data, dict):
            return []
        identity = data.get("identity") if isinstance(data.get("identity"), dict) else {}
        if identity.get("status") != "skeleton":
            return []
        out = [Finding(ERROR, f"{name}/{slot}",
                       f"`identity.status: skeleton` carries semantics only, and `{slot}` "
                       "is structure. Design the genre (`status: designed`) or remove it.")
               for slot in SKELETON_FORBIDDEN if slot in data]
        if data.get("processed_by"):
            out.append(Finding(
                ERROR, f"{name}/processed_by",
                "`identity.status: skeleton` routes no pipeline: `processed_by` stays "
                "`[]` until the genre is designed."))
        return out

    def _bind_token_conflicts(self, data: dict, name: str) -> list[Finding]:
        """One token claimed by two anchor entries of one rel with different binds.

        A DOCUMENT-LEVEL check for the same reason the shape rule is one: it is a
        fact about two entries, and `_entries` is handed one at a time. Refused at
        load by kgspin-core (`NativeBundle.relationship_bind`); refused here so a
        record core cannot load never reaches version control.
        """
        return [Finding(ERROR, f"{name}:relationships", p.message)
                for p in bind_mod.duplicate_token_conflicts(data)
                if self.bind_contract.declares()]

    def _self_reference_shape(self, data: dict, name: str) -> list[Finding]:
        """The CEO's 2026-09-10 shape rule on `protagonist.self_reference`.

        A DOCUMENT-LEVEL check and not an entry-level one, and the reason is the
        contract's ratchet: what a token is allowed to be depends on WHICH RECORD
        it sits in (`identity.name` + `identity.domain_version`), and `_entries`
        is handed an entry and a path with the identity nowhere in sight.

        The roster class, when no roster is declared, arrives here as a WARN so
        that a reader is told the class went unchecked rather than shown a clean
        gate. `land_instance.py` refuses on ANY finding including warnings, which
        would make that notice a refusal — so it is dropped on the way out and
        surfaced by the COMPILER instead, where a warning is a warning. Recorded
        rather than quietly filtered: the notice is real and it has one home.
        """
        # From schema 6.3.47 the compiler leaves this check to core's list layer (`compile_v63`, `if not _lists`),
        # and this repo's word lists are included files, not the pack it binds the contract to; the checker follows.
        version = str(((data or {}).get("identity") or {}).get("bundle_schema_version") or "")
        if migration._version_tuple(version) >= migration.INCLUDE_VERSION:
            return []
        problems = selfref_mod.check_document(data, self.selfref_contract)
        return [Finding(ERROR, f"{name}:protagonist/{selfref_mod.SUGAR}", p.message)
                for p in problems if p.level == selfref_mod.ERROR]

    #: The sugars the SINGLE-AUTHORITY LINT does not apply to, and the reason it
    #: cannot: its advice is "reference the list instead", and for these sugars
    #: that advice is not merely unhelpful — it is wrong.
    #:
    #: `protagonist.self_reference` is the one, added 2026-09-12 when
    #: `word_classes.definite_determiners` landed. A self-reference token is a
    #: DESIGNATION the domain chose for its own filer (`company`, `our`,
    #: `registrant`), and `our` is also, unavoidably, a definite determiner. The
    #: lint fired on it and `land_instance.py` — which refuses on any finding,
    #: warnings included — then refused to land two perfectly good instances.
    #:
    #: TAKING THE LINT'S ADVICE WOULD BE A DEFECT, not a fix: replacing the
    #: literal with `{ref: linguistic/word_classes/definite_determiners}` would
    #: declare all thirteen determiners as designations of the filer, so the bare
    #: surfaces `the`, `this`, `my` and `whose` would each resolve to the
    #: protagonist. The two lists answer different questions about the same word.
    LINT_EXEMPT_SUGARS = frozenset({"self_reference"})

    #: The FIELD-LEVEL exemptions of the single-authority lint: `(field pattern,
    #: pack block)` pairs where a literal in that field may coincide with a token
    #: of that block, and ONLY that block. Same disposition as the sugar exemption
    #: above: the lint's advice would be a defect, so the rule is narrowed and the
    #: narrowing says why.
    #: the whole surface "products" is never an offering. `category_heads` says
    #: "products" HEADS a category noun phrase ("U.S. rebates"). Referencing the
    #: block instead would add all fourteen heads to a tuned stoplist, a value
    #: change nobody measured for. A WHOLE-SURFACE NEGATIVE IS NOT A HEAD-NOUN
    #: CLASS.
    #:
    #: The exemption is per block, not per field: a stoplist literal that ALSO
    #: duplicates any other pack block is still reported, naming that block.
    LINT_EXEMPT_FIELDS: tuple[tuple[re.Pattern[str], str], ...] = (
        (re.compile(r"/ontology/[^/]+/[^/]+/stoplist\[\d+\]$"), "linguistic/vocabulary/category_heads"),
    )

    #: The PORTED field-level exemptions: `(field pattern, pack block)` pairs that apply ONLY to a leaf the instance
    #: lists in a well-formed `identity.provenance.ported_leaves` record (`ported_leaves_defects`), on an instance that
    #: also carries a `bootstrap_edit` or `session` stamp: tokens a guarded session MEASURED and a port CARRIED, not
    #: every stamped instance (a stamped instance without the record keeps the lint, and the 2026-09-25 MUST_FAIL arm
    #: stands unchanged).
    #: `tests/test_lint_exempt_stamped_keywords_anchors.py` holds the arms.
    LINT_EXEMPT_STAMPED_FIELDS: tuple[tuple[re.Pattern[str], str], ...] = (
        (re.compile(r"/ontology/[^/]+/[^/]+/keywords\[\d+\]$"), "linguistic/vocabulary/category_heads"),
        (re.compile(r"/anchors\[\d+\](/tokens\[\d+\])?$"), "linguistic/vocabulary/list_delimiters"),
    )

    #: Set by `check_instance`: the leaves the instance's well-formed `ported_leaves` record lists, when it also carries
    #: a `bootstrap_edit` or `session` stamp (the condition of `LINT_EXEMPT_STAMPED_FIELDS`); empty otherwise.
    _ported_leaves: frozenset = frozenset()

    _bed_instance = False

    def _tokens(self, tokens: object, where: str, *,
                sugar: str | None = None) -> list[Finding]:
        out: list[Finding] = []
        if isinstance(tokens, dict):
            ref = tokens.get("ref")
            if ref is None:
                return [Finding(ERROR, where, "a token map must carry `ref:`")]
            # Schema 6.3.47 on, an entry reference is `<file>@<X.Y.Z>#<list>`, which the compiler resolves through
            # core's include layer; read it that way, not with the older `linguistic/<section>/<list>` grammar.
            is_include, problem = uri_mod.resolve_include_ref(ref)
            if is_include:
                return [Finding(ERROR, where, problem.reason)] if problem else out
            values, problem = uri_mod.resolve(ref, self.pack_index)
            if problem:
                out.append(Finding(ERROR, where, problem.reason))
            elif values is None:
                out.append(Finding(
                    DEFER, where,
                    f"{ref} addresses another artifact; cross-artifact key validation "
                    "happens at compile, where the compiler holds the full set (A13)",
                ))
            return out
        literals = [tokens] if isinstance(tokens, str) else (
            tokens if isinstance(tokens, list) else []
        )
        if sugar in self.LINT_EXEMPT_SUGARS or self._bed_instance:
            return out
        for literal in literals:
            if isinstance(literal, str) and literal in self.pack_tokens:
                paths = [
                    "linguistic/" + "/".join(p)
                    for p, vals in self.pack_index.by_path.items() if literal in vals
                ]
                exempt = self.LINT_EXEMPT_FIELDS + (self.LINT_EXEMPT_STAMPED_FIELDS
                                                    if _leaf_of(where) in self._ported_leaves else ())
                paths = [path for path in paths
                         if not any(field.search(where) and path == block for field, block in exempt)]
                if not paths:
                    continue
                out.append(Finding(
                    WARN, where,
                    f"literal {literal!r} duplicates a resolvable pack token "
                    f"({', '.join(paths)}) — single-authority lint (anchor spec 9): "
                    "reference the list instead",
                ))
        return out

    def _two_tier(self, data: dict, name: str) -> list[Finding]:
        """TWO TIERS is the entire hierarchy: spaCy parent -> domain type."""
        out: list[Finding] = []
        ontology = _find_ontology(data)
        if not isinstance(ontology, dict):
            return out
        for parent, body in ontology.items():
            # The parent-label check is the key-domain check in _walk; repeating
            # it here would report every bad parent twice. This pass exists for
            # the one thing a key-domain rule cannot see: DEPTH.
            where = f"{name}:ontology/{parent}"
            if not isinstance(body, dict):
                continue
            for key, child in body.items():
                if not key.isupper() or not isinstance(child, dict):
                    continue
                for grandchild, sub in child.items():
                    if grandchild.isupper() and isinstance(sub, dict):
                        out.append(Finding(
                            ERROR, f"{where}/{key}/{grandchild}",
                            "a THIRD tier. Two tiers are the entire hierarchy; "
                            "within-family re-typing is typing arithmetic, never schema.",
                        ))
        return out

    # -- effective sets ----------------------------------------------------
    def effective_set(self, data: dict, spacy_type: str, domain_type: str,
                      sugar: str) -> tuple[list, list[Finding]]:
        """The compiled effective list for one (parent, type, sugar), with the
        duplicate lint the schema calls for ("vetoes OR idempotently")."""
        ontology = data.get("ontology", {})
        parent = ontology.get(spacy_type, {}) or {}
        child = parent.get(domain_type, {}) or {}
        merged = list(parent.get(sugar, []) or []) + list(child.get(sugar, []) or [])
        seen: dict[str, int] = {}
        findings: list[Finding] = []
        for entry in merged:
            key = repr(adornments.normalise_entry(entry)[0])
            seen[key] = seen.get(key, 0) + 1
        for key, count in seen.items():
            if count > 1:
                findings.append(Finding(
                    WARN, f"{spacy_type}/{domain_type}/{sugar}",
                    f"{key} appears {count}x across parent and type — duplicate lint",
                ))
        return merged, findings


def main(argv: list[str] | None = None) -> int:
    """Lint a bundle instance against the schema it declares.

        python -m scripts.v63.conformance <instance.yaml> [--schema references/schemas/v<version>.yaml]

    Prints every finding, one per line (ERROR, LEGACY, WARN, DEFER), and exits 1 when any is an ERROR."""
    import argparse

    import yaml as _yaml

    ap = argparse.ArgumentParser(description=main.__doc__.splitlines()[0])
    ap.add_argument("instance", type=Path)
    ap.add_argument("--schema", type=Path, default=None,
                    help="the schema dictionary to lint against (default: the version the instance declares)")
    a = ap.parse_args(argv)
    schema = a.schema
    if schema is None:
        doc = _yaml.safe_load(a.instance.read_text(encoding="utf-8")) or {}
        version = ((doc.get("identity") or {}).get("bundle_schema_version") if isinstance(doc, dict) else None)
        if not version:
            print(f"{a.instance}: no identity.bundle_schema_version; pass --schema")
            return 2
        schema = Path(__file__).resolve().parents[2] / "references" / "schemas" / f"v{version}.yaml"
    if not schema.is_file():
        print(f"no schema at {schema}")
        return 2
    findings = Conformance(schema).check_instance(a.instance)
    for f in findings:
        print(f)
    errors = sum(1 for f in findings if f.level == ERROR)
    print(f"{a.instance}: {errors} error(s), {len(findings)} finding(s) against {schema.name}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
