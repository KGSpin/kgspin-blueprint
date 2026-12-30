"""Conformance: walk an instance against its dictionary, and the dictionary itself.

This is the gate that "artifacts compile through registry+gates" means. It walks
the two trees side by side, because the v6.3 dictionaries were written to make
exactly that possible: "a dictionary reads as a skeleton of a valid file".

WHAT IT REFUSES TO DO. It never guesses. A reference it
cannot resolve because the artifact is not in hand (master/, calib/) is DEFERRED
to compile, where the compiler holds the full set — not passed, not failed.

ONE CHECK FOR BOTH COMMANDS. `lint` (`lint()`) runs this walk (`Conformance.check_instance`) and, when it finds
no ERROR, the compile's own later stages without writing anything (`compile.stage_refusals`); `compile` runs the same
walk first and refuses on any ERROR with the finding's text, then the same stages. So an instance one command refuses
the other refuses too, and a WARN is a warning in both.

ONE RULE FOR KEYS. A key the schema does not declare, at any depth, is an ERROR
(`key.undeclared`). The schema says which keys are the author's to
choose: a `<WILDCARD>` child (an entity type, a relationship name, a list name)
admits any key in its key domain, and a slot whose `value:` is `map <KEY> -> ...`
admits any key; every other mapping is closed to the keys the schema lists,
including a `map {a?, b?}` record. A key the schema once had is refused like any
other undeclared key. A slot the schema still lists but marks retired (its
`legacy_key_index:`) is refused the same way (`Conformance.retired`).

FINDING LEVELS
  error    the instance is not conformant.
  warn     conformant, and something a reviewer should see (a migrated entry relying
           on a default; a literal duplicating a pack token).
  defer    checkable, but not by this gate alone. Named, never silent.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from . import adornments, bind as bind_mod, dictionary, loader
from . import cues as cues_mod, roles as roles_mod
from . import load_rules as load_rules_mod
from . import schema_floor
from . import required as required_mod
from . import shapes
from . import model_labels as model_labels_mod
from . import co_member as co_member_mod
from . import seeding_floor as seeding_floor_mod
from . import cue_fold as cue_fold_mod
from . import cue_reach as cue_reach_mod
from . import embedded_master as embedded_master_mod
from . import list_vote as list_vote_mod
from . import rel_mass as rel_mass_mod
from . import every_entry as every_entry_mod
from . import anchor_birth as anchor_birth_mod
from . import master_ref as master_ref_mod
from . import null_prior as null_prior_mod
from . import document_name_matching as document_name_matching_mod
from . import master_growth as master_growth_mod
from . import mentions_record as mentions_record_mod
from . import direction as direction_mod
from . import hierarchy as hierarchy_mod
from . import timeline as timeline_mod
from . import subtype_prior as subtype_prior_mod
from . import per_type_maps as per_type_maps_mod
from . import ner_models as ner_models_mod
from . import tuned_with as tuned_with_mod
from . import surface_policy as surface_policy_mod
from . import uri as uri_mod

ERROR, WARN, DEFER = "error", "warn", "defer"

#: The code every undeclared-key finding and compile refusal carries (`Conformance._undeclared`).
UNDECLARED = "key.undeclared"
#: A key `experimental` an instance writes where the schema declares none (schema v6.3.49): the schema marks a field
#: experimental on its own definition, and a bundle carries no experimental flag of its own.
EXPERIMENTAL_IN_BUNDLE = "key.experimental"

#: The code a value of the wrong structural kind carries (`Conformance._shape`): a string or a number where the
#: schema declares keys, a list where it declares one value, a mapping where it declares a list.
SHAPE = "shape.mismatch"

#: The code of a value the schema's declared type refuses inside a record or a map (`Conformance._invalid`): a
#: required key missing, a number outside its range, a word outside its enum.
VALUE_INVALID = "value.invalid"

#: The code of the last-resort refusal: an exception the gate did not expect, turned into one line naming the stage
#: (`InternalError`), so a user never reads a traceback.
INTERNAL = "internal.error"

#: The entry construct's own key; every other key of a list entry is declared per kind of list in the schema's
#: `entry_adornments:` header.
ENTRY_CONSTRUCT = ("tokens",)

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
# The parent tier is the vocabulary in references/ner_models.yaml, read by
# `ner_models.parent_vocabulary` — these 18 plus the reserved OTHER — and any
# parent the bundle's label map derives (`ner_models.declared_model_parents`).
# This constant stays the base set, which must equal the registry's base.
SPACY_LABELS = frozenset({
    "PERSON", "NORP", "FAC", "ORG", "GPE", "LOC", "PRODUCT", "EVENT",
    "WORK_OF_ART", "LAW", "LANGUAGE", "DATE", "TIME", "PERCENT", "MONEY",
    "QUANTITY", "ORDINAL", "CARDINAL",
})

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
                "references/ner_models.yaml). A new parent is a change to that registry, never an author's edit.")
    if rule == "upper" and not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
        return f"{key!r} is not uppercase; the key domain is uppercase, unique."
    if rule == LOWER_SNAKE and not re.fullmatch(r"[a-z][a-z0-9_]*", key):
        return f"{key!r} is not lower_snake; the key domain is lower_snake, unique."
    return ""


class InternalError(RuntimeError):
    """An exception a gate did not expect, with the stage it came from (`stage`). Both commands answer it with one
    refusal line naming the stage and a non-zero exit, never a traceback: the input that caused it is still refused,
    and the message says the fault is the gate's, not the bundle's."""

    def __init__(self, stage_name: str, exc: BaseException):
        self.stage, self.exc = stage_name, exc
        super().__init__(f"{INTERNAL}: the {stage_name} stage stopped on an unexpected {type(exc).__name__} "
                         f"({str(exc)[:300]}). This is a defect in kgspin-blueprint, not a finding about the bundle; "
                         "please report it with the bundle that caused it.")


@contextmanager
def stage(name: str, *passthrough: type[BaseException]):
    """Run a block as the stage `name`: an exception that is not one of `passthrough` (a gate's own refusal) becomes
    an `InternalError` naming the stage."""
    try:
        yield
    except (InternalError, *passthrough):
        raise
    except Exception as exc:
        raise InternalError(name, exc) from exc


@dataclass
class Finding:
    level: str
    where: str
    message: str
    #: A shape finding (`SHAPE`, or a value the schema's declared type contradicts): the stages after the walk do not
    #: run on a document that has one at ERROR level.
    shape: bool = field(default=False, compare=False, repr=False)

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


SESSION_STAMP = "identity.provenance.session"
SESSION_MEASURED = "session-measured"
VALIDATION_STATUSES = ("validated", "unvalidated")


def g3_passed(ev: dict) -> bool:
    """G3 from its evidence by the registered rule: under `n_below` judged edges at most `abs_cap` false, else the false
    rate within `cap_rate` (the round-1 Clopper-Pearson upper bound)."""
    j, f = int(ev.get("judged_edges") or 0), int(ev.get("false_count") or 0)
    if j < int(ev.get("n_below") or 0):
        return f <= int(ev.get("abs_cap") or 0)
    return j > 0 and f / j <= float(ev.get("cap_rate") or 0)


PROVISIONAL_RECORD = "provisional"
G3_GATE = "G3_new_edge_falsity"


def _provisional_g3_defect(rec: object, round_count: object) -> str:
    """"" when `rec` is the search's provisional record for a failed G3 in this stamp's round; else why not."""
    if not isinstance(rec, dict):
        return f"guards.{PROVISIONAL_RECORD} is {rec!r}, not the search's provisional record"
    r = rec.get("round")
    if isinstance(r, bool) or not isinstance(r, int) or r < 1:
        return f"guards.{PROVISIONAL_RECORD}.round is {r!r}, not a positive integer round"
    if r != round_count:
        return f"guards.{PROVISIONAL_RECORD}.round is {r!r}, not the stamp's round_count {round_count!r}"
    failed = rec.get("failed")
    if not isinstance(failed, list) or G3_GATE not in failed:
        return f"guards.{PROVISIONAL_RECORD}.failed is {failed!r}: it does not name {G3_GATE!r}"
    label = rec.get("label")
    if not isinstance(label, str) or not label.strip():
        return f"guards.{PROVISIONAL_RECORD}.label is {label!r}, not the live candidate id"
    return ""


def session_defects(now: dict) -> list[str]:
    """The shape and the guard reading an `identity.provenance.session` stamp must carry."""
    w, d = SESSION_STAMP, []
    n = now.get("n_docs")
    if isinstance(n, bool) or not isinstance(n, int) or n < 1:
        d.append(f"{w}.n_docs is {n!r}, not a positive integer count")
    for k in ("candidates_tested", "round_count"):
        v = now.get(k)
        if isinstance(v, bool) or not isinstance(v, int) or v < 1:
            d.append(f"{w}.{k} is {v!r}, not a positive integer count")
    if now.get("lineage") != SESSION_MEASURED:
        d.append(f"{w}.lineage is {now.get('lineage')!r}, not {SESSION_MEASURED!r}")
    if now.get("provisional") is not True or now.get("expires_on_calibration") is not True:
        d.append(f"{w} must carry provisional: true and expires_on_calibration: true (subordinate to calibration)")
    if now.get("validation_status") not in VALIDATION_STATUSES:
        d.append(f"{w}.validation_status is {now.get('validation_status')!r}, not one of {VALIDATION_STATUSES}")
    if not isinstance(now.get("leaves"), dict) or not now.get("leaves"):
        d.append(f"{w}.leaves is not a non-empty mapping of calibrated leaf -> value")
    g = now.get("guards") if isinstance(now.get("guards"), dict) else {}
    if (g.get("G1") or {}).get("status") != "passed":
        d.append(f"{w}.guards.G1.status is {(g.get('G1') or {}).get('status')!r}, not 'passed'")
    if g.get("G2") != "passed":
        d.append(f"{w}.guards.G2 is {g.get('G2')!r}: only an ENFORCED G2 that passed counts (reported_unenforced "
                 "never does)")
    ev = g.get("g3_evidence") if isinstance(g.get("g3_evidence"), dict) else None
    if ev is None:
        d.append(f"{w}.guards.g3_evidence does not pass the registered G3 rule: {ev!r}")
    elif not g3_passed(ev):
        why = _provisional_g3_defect(g.get(PROVISIONAL_RECORD), now.get("round_count"))
        if why:
            d.append(f"{w}.guards.g3_evidence does not pass the registered G3 rule: {ev!r}; and it is not the "
                     f"search's PROVISIONAL candidate: {why}")
    ho = now.get("holdout_outcome")
    if not isinstance(ho, dict) or not all(k in ho for k in ("holdout_set_id", "n_docs", "baseline_count",
                                                             "candidate_count", "verdict")):
        d.append(f"{w}.holdout_outcome lacks holdout_set_id / n_docs / baseline_count / candidate_count / verdict")
    elif ho.get("verdict") != "lift" and now.get("validation_status") != "unvalidated":
        d.append(f"{w}.validation_status must be 'unvalidated' when the holdout verdict is {ho.get('verdict')!r}")
    return d


class Conformance:
    def __init__(self, dict_path: str | Path):
        self.root = dictionary.load(dict_path)
        self.dict_path = Path(dict_path)
        self.findings: list[Finding] = []
        # This version's own `bind_contract:` (the closed kind vocabularies for `anchors[].bind`). `bind.contract`
        # refuses a malformed header rather than returning an empty one.
        self.bind_contract = bind_mod.contract(self.root)
        # This version's own `role_contract:` (the closed role vocabulary of a multi-role `use:`).
        self.role_contract = roles_mod.contract(self.root)
        # The parent tier's key domain at this schema version; per instance, `_prepare` adds the parents its declared
        # models derive.
        self.parent_vocabulary = ner_models_mod.parent_vocabulary()
        self._doc_parent_vocabulary = self.parent_vocabulary
        # The slots this schema still lists but marks retired in its `legacy_key_index:` (`deprecated:` and
        # `renamed_from:`), by schema path: refused like an undeclared key.
        self.retired = dictionary.retired_paths(self.root)

    # -- entry points ------------------------------------------------------
    def check_instance(self, instance_path: str | Path) -> list[Finding]:
        result = loader.load_repaired(instance_path)
        name = Path(instance_path).name
        out: list[Finding] = []
        for repair in result.repairs:
            out.append(Finding(ERROR, name, repair.describe()))
        if result.data is None:
            out.append(Finding(ERROR, name, f"will not load — {result.error}"))
            self.findings.extend(out)
            return out
        refused = schema_floor.problem(result.data)
        if refused:
            out.append(Finding(ERROR, name, f"lint.{refused[0]}: {refused[1]}"))
            self.findings.extend(out)
            return out
        result.data = self.absent_nulls(result.data)
        self._prepare(result.data, name)
        out.extend(self._head_field(result.data, name))
        walked = self._walk(result.data, self.root, (name,))
        out.extend(walked)
        if any(f.shape and f.level == ERROR for f in walked):
            # THE SHAPE GATE. Every check below reads the document by the shape the schema declares (a mapping of
            # types, a list of entries, a word in a vocabulary), so on a document with a value of the wrong kind it
            # would answer about a document that does not exist, or fail outright. The walk has named the first wrong
            # node at each place; the rest waits until the shape is right. `lint` stops here and `compile` refuses
            # with these findings, so both refuse with the same text.
            self.findings.extend(out)
            return out
        out.extend(self._every_entry(result.data, name))
        if any(f.level == ERROR for f in out[len(walked):] if f.where.endswith("/every_entry")):
            self.findings.extend(out)
            return out                                       # which of two values an entry has is not known
        result.data = every_entry_mod.expanded(result.data)
        out.extend(self._required(result.data, name))
        out.extend(self._kv_templates(result.data, name))
        out.extend(self._two_tier(result.data, name))
        out.extend(self._bind_token_conflicts(result.data, name))
        out.extend(self._precision_refs(result.data, name))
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
        out.extend(self._token_entries(result.data, name))
        out.extend(self._anchor_birth(result.data, name))
        out.extend(self._master_ref(result.data, name))
        out.extend(self._null_prior(result.data, name))
        out.extend(self._master_growth(result.data, name))
        out.extend(self._document_name_matching(result.data, name))
        out.extend(self._mentions_record(result.data, name))
        out.extend(self._direction(result.data, name))
        out.extend(self._hierarchy(result.data, name))
        out.extend(self._timeline(result.data, name))
        out.extend(self._subtype_prior(result.data, name))
        out.extend(self._per_type_maps(result.data, name))
        out.extend(self._ner_models(result.data, name))
        out.extend(self._declared_provenance_stamps(result.data, name))
        self.findings.extend(out)
        return out

    def _prepare(self, data: object, name: str) -> None:
        """Per-document state the walk reads: the parent vocabulary."""
        # a parent beyond the static vocabulary is legal when this instance's label map derives it (a registered
        # model's label that the map names and targets), the compile's rule.
        derived = ner_models_mod.declared_model_parents(data) if isinstance(data, dict) else frozenset()
        self._doc_parent_vocabulary = self.parent_vocabulary | derived

    # -- checks ------------------------------------------------------------
    def _head_field(self, data: dict, name: str) -> list[Finding]:
        """The schema-version field must be the head of the file."""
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

    # -- a null under an optional key ------------------------------------------------------------------------------
    def absent_nulls(self, doc: object) -> object:
        """THE NULL RULE: a null under an OPTIONAL key is that key being absent, so the document every check and the
        compile read has no such key (and neither has the compiled bundle). Optional: a key the schema declares by
        name under a mapping, a record field written with `?`, and an entry of a map whose keys the author chooses
        (`map <KEY> -> <VALUE>`, or a `<WILDCARD>` slot whose entry is a single value, such as
        `model_label_drop.<LABEL>`; a map entry is never required). A null stays where a value is required, and is
        refused there by the walk: a record field written without `?`, the body of a name the author declares in a
        `<WILDCARD>` slot that declares keys under it (a relationship, an entity type, a section: the name is the
        declaration, its body is a required mapping), and an element of a list (the engine skips such an entry, so it
        would govern nothing)."""
        return self._without_nulls(doc, self.root) if isinstance(doc, dict) else doc

    def _without_nulls(self, node: dict, spec: dictionary.Node) -> dict:
        out: dict = {}
        for raw_key, value in node.items():
            key = str(raw_key)
            child = spec.children.get(key)
            if child is not None:
                if value is None:
                    if child.null_is_a_value:
                        out[raw_key] = None
                    continue                                    # a key the schema declares by name: no value
            else:
                child = spec.wildcard_child()
                if child is None:
                    if spec.children and shapes.is_open_map(spec.value):
                        if value is not None:                   # an open-map entry: optional
                            out[raw_key] = self._record_without_nulls(spec.value, value, entry=True)
                        continue
                    out[raw_key] = value                        # an undeclared key: the walk's to refuse
                    continue
                if value is None and not child.children:
                    continue                                    # a single-value entry the author names: optional
            if isinstance(value, dict) and child.children:
                out[raw_key] = self._without_nulls(value, child)
            elif not child.children and child.value:
                out[raw_key] = self._record_without_nulls(child.value, value)
            else:
                out[raw_key] = value
        return out

    def _record_without_nulls(self, declared: str, value: object, *, entry: bool = False) -> object:
        """`value` with the null fields of the records its type lists dropped where they are optional (`?`), and the
        null entries of an open map dropped. `entry`: `value` is one cell of an open map typed `declared`."""
        if entry:
            sides = shapes.map_values(declared, "")
            admitted = sides[1] if sides else ()
            return self._record_cell_without_nulls(admitted, value)
        if isinstance(value, dict) and shapes.is_open_map(declared) and shapes.record_keys(declared) is None:
            return {k: self._record_without_nulls(declared, v, entry=True) for k, v in value.items() if v is not None}
        admitted = shapes.records(declared) or shapes.value_records(declared)
        if not admitted:
            placeholder = shapes.open_record(declared)          # named fields, and optional keys a placeholder admits
            if placeholder is not None and isinstance(value, list):
                return [{k: v for k, v in e.items() if v is not None or str(k) in placeholder.required}
                        if isinstance(e, dict) else e for e in value]
            return value
        if isinstance(value, list):
            return [self._record_cell_without_nulls(admitted, v) for v in value]
        return self._record_cell_without_nulls(admitted, value)

    def _record_cell_without_nulls(self, admitted: tuple, cell: object) -> object:
        if not isinstance(cell, dict) or not admitted:
            return cell
        keys = {str(k) for k in cell}
        best = max(admitted, key=lambda r: len(keys & set(r.fields)))
        out = {}
        for k, v in cell.items():
            if v is None and str(k) in best.fields and str(k) not in best.required:
                continue                                        # an optional field written null: absent
            field_type = best.fields.get(str(k), "")
            out[k] = self._record_without_nulls(field_type, v) if "{" in field_type else v
        return out

    def _walk(self, node: object, spec: dictionary.Node, path: tuple[str, ...]) -> list[Finding]:
        """Walk an instance mapping against its dictionary node.

        Every key resolves the same way: a child the node declares by name, else the node's `<WILDCARD>` child
        (the key must be in that slot's key domain), else, when the node's `value:` is an open map
        (`shapes.is_open_map`), any key; anything else is an undeclared key. A record whose keys a type lists is
        closed wherever it sits (`_unlisted_record_keys`). The walk also checks every value."""
        out: list[Finding] = []
        if not isinstance(node, dict):
            return out
        for raw_key, value in node.items():
            key = str(raw_key)
            where = "/".join(path + (key,))
            child = spec.children.get(key)
            if child is None:
                slot = spec.wildcard_child()
                if slot is not None:
                    problem = _key_domain_problem(slot.name, key, self._doc_parent_vocabulary)
                    if problem:
                        out.append(self._undeclared(where, problem))
                    child = slot
            if child is None:
                if spec.children and shapes.is_open_map(spec.value):
                    # The schema leaves this map's keys to the author (`map <KEY> -> <VALUE>`), or to a list it
                    # names (`map <KEY> in key_lists.<list> -> <VALUE>`).
                    out.extend(self._map_entry(spec.value, key, value, where))
                    verdict = shapes.check(spec.value, {key: value})
                    if verdict.status == shapes.MISMATCH:
                        out.append(Finding(ERROR, where, verdict.detail, shape=True))
                    continue
                out.append(self._undeclared(where))
                continue
            if child.path in self.retired:
                out.append(self._undeclared(where, self.retired[child.path]))
                continue
            if child.children and not child.value and not isinstance(value, dict):
                # A slot the schema declares keys under holds a mapping; to declare nothing, leave the key out (a null
                # is not an empty mapping: a relationship or a type written `name: null` is a name with no body).
                # Nothing below this node can be checked, so the walk reports it here and does not descend.
                out.append(self._shape(where, f"{shapes.MAP_KIND} (the schema declares the keys under it)", value))
                continue
            if not child.children:
                out.extend(self._unlisted_record_keys(child.value, value, where))
                if not shapes.is_open_map(child.value):            # an open map's cells: `_map_entry`
                    out.extend(self._record_shapes(child.value, value, where))
                if shapes.untyped_record_list(child.value) and isinstance(value, list):
                    out.extend(self._example_shapes(child.example, value, where))
            kind = adornments.kind_of(path[1:] + (key,)) if isinstance(value, list) else None
            if kind:
                out.extend(self._undeclared_entry_keys(value, kind, where))
            if child.issued_only:
                out.append(Finding(
                    ERROR, where,
                    "issued-only: this field is compiler-stamped. Hand-writing one "
                    "is a gate error.",
                ))
                continue
            if child.schema_default:
                out.append(Finding(
                    ERROR, where,
                    f"schema-default: the schema fixes this behaviour for every predicate "
                    f"(`{child.schema_default}`); there is no per-bundle switch, so an "
                    "instance may not write it (schema v6.3.15).",
                ))
                continue
            if kind:
                out.extend(self._entries(value, where))
            elif key == "contradictors" and isinstance(value, list):
                for i, entry in enumerate(value):
                    if (problem := adornments.token_problem(entry)) is not None:
                        out.append(Finding(ERROR, f"{where}[{i}]", problem))
                    out.extend(self._tokens(adornments.normalise_entry(entry)[0], f"{where}[{i}]"))
                continue
            if child.children and isinstance(value, dict):
                out.extend(self._walk(value, child, path + (key,)))
                continue
            if child.value:
                verdict = shapes.check(child.value, value)
                if verdict.status == shapes.MISMATCH:
                    # A value of the wrong KIND (a mapping or a list where one value belongs) stops the later checks
                    # (the shape gate); a single value of the wrong type (a boolean where a number belongs) is also
                    # an ERROR, and the document-level rules still run and say what they require of it.
                    allowed = shapes.kinds(child.value)
                    wrong_kind = allowed is not None and shapes.kind_of(value) not in allowed
                    out.append(Finding(ERROR, where, verdict.detail, shape=wrong_kind))
                elif verdict.status == shapes.DEFERRED:
                    out.append(Finding(DEFER, where, verdict.detail))
        return out

    def _unlisted_record_keys(self, declared: str, value: object, where: str) -> list[Finding]:
        """THE CLOSED-RECORD RULE: a record whose keys the leaf's type lists holds only those keys, wherever the
        record sits — the leaf itself (`map {a?, b}`), each record of a list (`list of {a, b?} records`; an exact
        `{ref}` / `{not}` record is the list layer's), or each mapping value of an open map whose value side lists
        records (`map <KEY> -> {a?, b}`, `map <KEY> -> float | {value}`; `_map_entry`, which also holds the keys of a
        `map <KEY> in key_lists.<list> -> ...` to that list)."""
        if isinstance(value, dict):
            listed = shapes.record_keys(declared)
            if listed is not None:
                return [self._undeclared(f"{where}/{k}") for k in value if str(k) not in listed]
            if not shapes.is_open_map(declared):
                return []
            return [f for key, cell in value.items() for f in self._map_entry(declared, str(key), cell,
                                                                                f"{where}/{key}")]
        listed = shapes.element_record_keys(declared) if isinstance(value, list) else None
        if listed is None:
            return []
        layer = "`{ref}` and `{not}` records" in " ".join(declared.split())
        return [self._undeclared(f"{where}[{i}]/{k}") for i, entry in enumerate(value)
                if isinstance(entry, dict) and not (layer and set(entry) in ({"ref"}, {"not"}))
                for k in entry if str(k) not in listed]

    def _map_entry(self, declared: str, key: str, cell: object, where: str) -> list[Finding]:
        """One entry of a map whose keys the schema does not list one by one (`map <KEY> -> <VALUE>`): the key must be
        a member of the list the type names, when it names one (`map <KEY> in key_lists.<list> -> <VALUE>`, the list
        in the schema's `key_lists:`), and a mapping cell holds the keys of one record the value side lists
        (`shapes.record_fit`)."""
        out: list[Finding] = []
        name = shapes.map_key_list(declared)
        if name is not None:
            if name not in self.root.key_lists:
                raise schema_floor.SchemaDefect(f"{self.dict_path.name}: a type names `key_lists.{name}`, which the "
                                                "schema's `key_lists:` does not declare")
            members = self.root.key_lists[name]
            if key not in members:
                out.append(self._undeclared(where, f"the keys here are the members of `key_lists.{name}` in the "
                                                   f"schema: {', '.join(members)}"))
        records = shapes.map_value_records(declared)
        if records is not None and isinstance(cell, dict):
            out.extend(self._undeclared(f"{where}/{k}") for k in shapes.record_fit(records, cell))
        out.extend(self._map_cell(declared, key, cell, where))
        return out

    def _shape(self, where: str, expected: str, value: object) -> Finding:
        """THE ONE SHAPE REFUSAL: the value at `where` is of the wrong structural kind. Names the dotted path, what the
        schema declares there and what the document holds."""
        dotted = where.split("/", 1)[1].replace("/", ".") if "/" in where else where
        found = shapes.describe(value)
        return Finding(ERROR, where, f"{SHAPE}: `{dotted}` must be {expected}; found {found}", shape=True)

    def _record_shapes(self, declared: str, value: object, where: str) -> list[Finding]:
        """Each record of a type that lists its records (`map {a: T, b?: T}`, a `list of {a: T} records`): the kind of
        each field, then the record itself (`_record_values`). An open map's cells are `_map_cell`'s."""
        admitted = shapes.records(declared)
        if not admitted:
            return []
        if shapes.record_keys(declared) is not None:
            cells = [(where, value)] if isinstance(value, dict) else []
        elif isinstance(value, list):
            cells = [(f"{where}[{i}]", e) for i, e in enumerate(value) if isinstance(e, dict)]
        else:
            cells = []
        return [f for spot, cell in cells for f in self._record_values(admitted, cell, spot)]

    def _map_cell(self, declared: str, key: str, cell: object, where: str) -> list[Finding]:
        """One cell of a `map <KEY> -> <VALUE>`: a mapping must be one of the records the value side lists, and a single
        value must fit one of its single-value types, read as `shapes.check_value` reads them."""
        sides = shapes.map_values(declared, key)
        if sides is None:
            return []
        singles, admitted = sides
        if isinstance(cell, dict) and admitted:
            return self._record_values(admitted, cell, where)
        single_kinds = [shapes.kinds(t) for t in singles]
        if any(k is None or shapes.kind_of(cell) in k for k in single_kinds):
            pass                                            # a single-value type admits this kind, or is unreadable
        elif isinstance(cell, (dict, list)) or not singles:
            expected = " or ".join(([shapes.SCALAR_KIND] if singles else []) + ([shapes.MAP_KIND] if admitted else []))
            return [self._shape(where, expected or "absent", cell)]
        verdicts = [shapes.check_value(t, cell) for t in singles]
        if any(v.ok for v in verdicts):
            return []
        detail = "; ".join(v.detail for v in verdicts if v.detail)
        return [self._invalid(where, f"must be {' or '.join(singles)}"
                                     + (f" or a record {' or '.join(r.describe() for r in admitted)}" if admitted
                                        else "") + f"; found {shapes.describe(cell)} ({detail})")]

    def _record_values(self, admitted: tuple, cell: dict, where: str) -> list[Finding]:
        """One record: the KIND of each field it declares with a type (a field of the wrong kind stops here), then the
        record's required keys and each field's declared type (`shapes.check_record`)."""
        keys = set(map(str, cell))
        best = max(admitted, key=lambda r: len(keys & set(r.fields)))   # the record `record_fit` judges the keys by
        out: list[Finding] = []
        for key, sub in cell.items():
            declared_field = best.fields.get(str(key))
            if not declared_field:
                continue                                    # an undeclared key (`_undeclared`) or an untyped one
            allowed = shapes.kinds(declared_field)
            if allowed is None or sub is None:
                continue
            if shapes.kind_of(sub) not in allowed:
                out.append(self._shape(f"{where}/{key}", " or ".join(sorted(allowed)), sub))
        if out:
            return out
        return [self._invalid(where, problem) for problem in shapes.check_record(admitted, cell)]

    def _invalid(self, where: str, problem: str) -> Finding:
        """A record or a map value the schema's declared type refuses: a required key missing, a value of the right
        kind outside its type (a number out of range, a word outside its enum, a string that is not a URI)."""
        dotted = where.split("/", 1)[1].replace("/", ".") if "/" in where else where
        return Finding(ERROR, where, f"{VALUE_INVALID}: `{dotted}` {problem}", shape=True)

    def _example_shapes(self, example: object, value: object, where: str) -> list[Finding]:
        """A `list of <name> records` whose fields only the schema's example states (`list of model records`): a
        field the example writes as one value, or as a list of single values, may not hold a list or a mapping there.
        The example is part of the dictionary ("a dictionary reads as a skeleton of a valid file"); only the kind is
        judged, never a value, and a field the example does not show is not judged."""
        out: list[Finding] = []
        if isinstance(example, dict) and isinstance(value, dict):
            for key, sub in value.items():
                if key in example:
                    out.extend(self._example_shapes(example[key], sub, f"{where}/{key}"))
        elif isinstance(example, list) and isinstance(value, list) and example:
            kinds = {shapes.kind_of(e) for e in example}
            if kinds == {shapes.SCALAR_KIND}:
                out.extend(self._shape(f"{where}[{i}]", shapes.SCALAR_KIND, e)
                           for i, e in enumerate(value) if isinstance(e, (dict, list)))
            elif kinds == {shapes.MAP_KIND}:
                merged: dict = {}
                for record in example:
                    for key, sub in record.items():
                        merged.setdefault(key, sub)
                for i, e in enumerate(value):
                    out.extend(self._example_shapes(merged, e, f"{where}[{i}]"))
        elif shapes.kind_of(example) == shapes.SCALAR_KIND and isinstance(value, (dict, list)):
            out.append(self._shape(where, shapes.SCALAR_KIND, value))
        return out

    def _required(self, data: object, name: str) -> list[Finding]:
        """Every setting the schema marks `required:` and the bundle leaves out (`scripts/compiler/required.py`)."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/required", problem) for problem in required_mod.problems(data)]

    def _kv_templates(self, data: object, name: str) -> list[Finding]:
        """`sections.<name>.key_value_templates` (v6.3.14): the rules `compile` refuses on, so both gates agree."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/sections", problem) for problem in load_rules_mod.kv_template_problems(data)]

    def _undeclared(self, where: str, hint: str = "") -> Finding:
        """THE ONE REFUSAL for a key the schema does not declare, lint and compile alike.

        Names the full key path (dotted, from the document root) and the schema version; `hint` adds what is
        known about the key (where it went, what it was renamed to, the key domain it misses). The outcome never
        depends on the hint: it is always an ERROR."""
        dotted = where.split("/", 1)[1].replace("/", ".") if "/" in where else where
        version = self.root.schema_version or self.dict_path.name
        if where.rsplit("/", 1)[-1] == dictionary.EXPERIMENTAL and not hint:
            # THE BUNDLE FLAG, refused by name where the schema declares no key `experimental`: whether a field is
            # experimental is a fact of the schema (the marker on the field's definition), never something a bundle
            # states. A key the schema reads from a key domain carries that domain's hint and gets its message.
            return Finding(ERROR, where, f"{EXPERIMENTAL_IN_BUNDLE}: `{dotted}`: a bundle carries no experimental "
                           f"flag; schema {version} marks a field experimental on the field's own definition, and a "
                           "bundle uses that field or leaves it out")
        message = f"{UNDECLARED}: `{dotted}` is not declared in schema {version}"
        return Finding(ERROR, where, f"{message} — {hint}" if hint else message)

    def _undeclared_entry_keys(self, entries: list, sugar: str, where: str) -> list[Finding]:
        """The keys of each entry of a list of this kind: `tokens`, and what the schema's
        `entry_adornments.sugars.<kind>` header declares for it."""
        declared = (self.root.entry_adornments.get("sugars") or {}).get(sugar)
        if not isinstance(declared, dict):
            return []
        admitted = set(ENTRY_CONSTRUCT) | set(declared)
        return [self._undeclared(f"{where}[{i}]/{k}")
                for i, entry in enumerate(entries) if isinstance(entry, dict)
                for k in entry if str(k) not in admitted]

    def _entries(self, entries: list, where: str) -> list[Finding]:
        out: list[Finding] = []
        for i, entry in enumerate(entries):
            spot = f"{where}[{i}]"
            if (problem := adornments.token_problem(entry)) is not None:
                out.append(Finding(ERROR, spot, problem))
            out.extend(self._tokens(adornments.normalise_entry(entry)[0], spot))
            # The `bind` adornment (schema v6.3.6). `adornments.py` ADMITS it on
            # a relationship's anchors and declares no legal values, deliberately: the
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
        return out

    def _bind(self, entry: object, where: str) -> list[Finding]:
        """Findings for the `bind` on ONE anchor entry, if it carries one."""
        problems = bind_mod.check_entry_at(where, entry, self.bind_contract)
        return [Finding(ERROR if p.level == bind_mod.ERROR else WARN, where,
                        p.message)
                for p in problems]

    def _roles(self, entry: object, where: str) -> list[Finding]:
        """Findings for the multi-role `use:` on ONE anchor entry, if it has one."""
        problems = roles_mod.check_entry_at(where, entry, self.role_contract)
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
        out: list[Finding] = []
        for rel, block in cues_mod.blocks(data):
            for problem in cues_mod.check_block(block):
                out.append(Finding(
                    ERROR if problem.level == cues_mod.ERROR else WARN,
                    f"{name}:relationships/{rel}/cues", problem.message))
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
        `value:` lines, which the walk already checks.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{surface_policy_mod.FORMATION_SLOT}", problem)
                for problem in surface_policy_mod.formation_problems(data)]

    def _model_labels(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.25's model labels, checked against the document.

        DOCUMENT-LEVEL for the reason `_compound_formation` is: a label is unique across
        `ontology:`, and the predicate labels are all-or-nothing across `relationships:` —
        `_walk` sees one block at a time.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/model_label", problem)
                for problem in model_labels_mod.problems(data)]

    def _co_member(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.26's `co_member_pairs` cells, checked against the document.

        DOCUMENT-LEVEL because a cell's KEY must be one of the instance's own declared domain
        types, which `_walk` (one block at a time) cannot see; the value shape is also the
        `value:` line's, and `scripts/compiler/co_member.py` states it once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{co_member_mod.SLOT}", problem)
                for problem in co_member_mod.problems(data)]

    def _seeding_floor(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.28's three relationship levers, checked against the document.

        The value shapes are the `value:` lines', and `scripts/compiler/seeding_floor.py` states them once
        for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{seeding_floor_mod.FLOOR}", problem)
                for problem in seeding_floor_mod.problems(data)]

    def _cue_fold(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.30's per-predicate cue fold, checked against the document.

        The value shape is the `value:` line's, and `scripts/compiler/cue_fold.py` states the refusals once
        for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{cue_fold_mod.SLOT}", problem)
                for problem in cue_fold_mod.problems(data)]

    def _embedded_master(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.31's embedded-master claim, checked against the document.

        `scripts/compiler/embedded_master.py` states the refusals once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{embedded_master_mod.SLOT}", problem)
                for problem in embedded_master_mod.problems(data)]

    def _list_vote(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.42's `list_vote`, checked against the document.

        `scripts/compiler/list_vote.py` states the refusals once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{list_vote_mod.SLOT}", problem) for problem in list_vote_mod.problems(data)]

    def _rel_mass(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.35's relationship collapse, checked against the document.

        `scripts/compiler/rel_mass.py` states the refusals once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{rel_mass_mod.SLOT}", problem) for problem in rel_mass_mod.problems(data)]

    def _anchor_birth(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.37's anchor birth (`birth`, `birth_max_tokens`), checked by `scripts/compiler/anchor_birth.py`, the
        reader compile also calls."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{anchor_birth_mod.KEY}", problem) for problem in anchor_birth_mod.problems(data)]

    def _every_entry(self, data: dict, name: str) -> list[Finding]:
        """What a type writes once for every entry of a list (`scripts/compiler/every_entry.py`)."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/every_entry", problem) for problem in every_entry_mod.problems(data)]

    def _token_entries(self, data: dict, name: str) -> list[Finding]:
        """The entries of the token lists and the `entry_matching` block, read with core's own rule
        (`scripts/compiler/adornments.py`, which compile also calls)."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/entries", problem) for problem in adornments.problems(data)]

    def _master_ref(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.32's master reference by snapshot hash, checked against the document.

        `scripts/compiler/master_ref.py` states the refusals once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{master_ref_mod.SLOT}", problem)
                for problem in master_ref_mod.problems(data)]

    def _null_prior(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.33's null-hypothesis prior, checked against the document.

        `scripts/compiler/null_prior.py` states the refusals once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{null_prior_mod.CONTAINER}.{null_prior_mod.SLOT}", problem)
                for problem in null_prior_mod.problems(data)]

    def _master_growth(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.49's master growth settings (experimental); `scripts/compiler/master_growth.py` states the
        refusals once for both gates."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/ontology", problem) for problem in master_growth_mod.problems(data)]

    def _document_name_matching(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.55's in-document name matching; `scripts/compiler/document_name_matching.py` states the refusals
        once for both gates."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/ontology", problem) for problem in document_name_matching_mod.problems(data)]

    def _mentions_record(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.49's mentions record switch (experimental); `scripts/compiler/mentions_record.py` states the
        refusals once for both gates."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{mentions_record_mod.SLOT}", problem)
                for problem in mentions_record_mod.problems(data)]

    def _per_type_maps(self, data: dict, name: str) -> list[Finding]:
        """Every per-type map on a relation keyed only by the relation's declared seat types.

        DOCUMENT-LEVEL because a cell's KEY is checked against the SAME predicate's `subject_types` /
        `object_types`, which `_walk` (one block at a time) cannot see; `scripts/compiler/per_type_maps.py` states the
        rule once for both gates.
        """
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/per_type_map", problem)
                for problem in per_type_maps_mod.problems(data)]

    def _direction(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.27's predicate `direction`, its `symmetric` alias, and `protagonist_role` on an
        undirected predicate — DOCUMENT-LEVEL because the alias, the direction and the role are three
        keys of one predicate judged together. `scripts/compiler/direction.py` states the rules once for
        both gates."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{direction_mod.SLOT}", problem)
                for problem in direction_mod.problems(data)]

    def _hierarchy(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.44's `relationships.<REL>.hierarchy` (rule 7): shape, and never on an undirected predicate.
        `scripts/compiler/hierarchy.py` states the rules once for both gates."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}/{hierarchy_mod.SLOT}", problem) for problem in hierarchy_mod.problems(data)]

    def _timeline(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.53's `relationships.<REL>.timeline`: DOCUMENT-LEVEL because a family is judged over every
        relationship in it. `scripts/compiler/timeline.py` states the rules once for both gates."""
        if not isinstance(data, dict):
            return []
        return ([Finding(ERROR, f"{name}/{timeline_mod.SLOT}", problem) for problem in timeline_mod.problems(data)]
                + [Finding(WARN, f"{name}/{timeline_mod.SLOT}", note) for note in timeline_mod.notes(data)])

    def _subtype_prior(self, data: dict, name: str) -> list[Finding]:
        """Schema v6.3.27's spaCy subtype priors — a CELL MEMBER the skeleton does not model (as
        `normalization` is not), so checked here against the document: shape, range, lineage, family
        and the row-sum invariant. `scripts/compiler/subtype_prior.py` reads the declaring family from the
        instance's own schema file."""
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
        """
        return [Finding(ERROR, f"{name}:relationships", problem.message)
                for problem in cues_mod.subject_coreference_problems(data)]

    def _ner_models(self, data: dict, name: str) -> list[Finding]:
        """The bundle's `ner_models`, the reserved parent and the tuning tool's record, through the readers
        `compile` uses, so both gates refuse with one text."""
        if not isinstance(data, dict):
            return []
        return [Finding(ERROR, f"{name}:{ner_models_mod.SLOT}", p)
                for p in ner_models_mod.bundle_problems(data) + tuned_with_mod.problems(data)]

    def _declared_provenance_stamps(self, data: dict, name: str) -> list[Finding]:
        """The `session` and `ported_leaves` provenance stamps. The walk shape-checks the declared slots only as a
        map/list, so each stamp's own shape check runs here (`session_defects`, `ported_leaves_defects`)."""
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
            value = prov[AM2_SESSION_KEY]
            out.extend(Finding(ERROR, f"{where}/{AM2_SESSION_KEY}", d) for d in (
                session_defects(value) if isinstance(value, dict)
                else [f"{SESSION_STAMP} is {type(value).__name__}, not a mapping"]))
        if AM2_PORTED_KEY in prov_spec.children and AM2_PORTED_KEY in prov:
            out.extend(Finding(ERROR, f"{where}/{AM2_PORTED_KEY}", d)
                       for d in ported_leaves_defects(prov[AM2_PORTED_KEY]))
        return out

    def _bind_token_conflicts(self, data: dict, name: str) -> list[Finding]:
        """One token claimed by two anchor entries of one rel with different binds.

        A DOCUMENT-LEVEL check for the same reason the shape rule is one: it is a
        fact about two entries, and `_entries` is handed one at a time. Refused at
        load by kgspin-core (`NativeBundle.relationship_bind`); refused here so a
        record core cannot load never reaches version control.
        """
        return [Finding(ERROR, f"{name}:relationships", p.message)
                for p in bind_mod.duplicate_token_conflicts(data)]

    def _precision_refs(self, data: dict, name: str) -> list[Finding]:
        """The `{ref: ...}` entries of the lists a precision lever reads, at either level it is written."""
        if not isinstance(data, dict):
            return []
        spots = {"relationship_defaults": data.get("relationship_defaults")}
        rels = data.get("relationships")
        spots |= {f"relationships/{rel}": body for rel, body in rels.items()} if isinstance(rels, dict) else {}
        out: list[Finding] = []
        for at, body in spots.items():
            block = body.get("precision") if isinstance(body, dict) else None
            for lever, says in block.items() if isinstance(block, dict) else ():
                for key, value in says.items() if isinstance(says, dict) else ():
                    for i, entry in enumerate(value if isinstance(value, list) else ()):
                        if isinstance(entry, dict) and "ref" in entry:
                            out.extend(self._tokens(entry, f"{name}:{at}/precision/{lever}/{key}[{i}]"))
        return out

    def _tokens(self, tokens: object, where: str) -> list[Finding]:
        """An entry's `{ref: ...}`: from schema 6.3.47 a reference is `<file>@<X.Y.Z>#<list>`, which the compiler
        resolves through core's include layer. A literal token is the shape walk's."""
        if not isinstance(tokens, dict):
            return []
        ref = tokens.get("ref")
        if ref is None:
            return [Finding(ERROR, where, "a token map must carry `ref:`")]
        is_include, problem = uri_mod.resolve_include_ref(ref)
        if is_include:
            return [Finding(ERROR, where, problem.reason)] if problem else []
        values, problem = uri_mod.resolve(ref, uri_mod.PackIndex())
        if problem:
            return [Finding(ERROR, where, problem.reason)]
        if values is None:
            return [Finding(DEFER, where, f"{ref} addresses another artifact; cross-artifact key validation "
                                          "happens at compile, where the compiler holds the full set")]
        return []

    def _two_tier(self, data: dict, name: str) -> list[Finding]:
        """TWO TIERS is the entire hierarchy: spaCy parent -> domain type."""
        out: list[Finding] = []
        ontology = data.get("ontology") if isinstance(data, dict) else None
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


def lint(instance_path: str | Path, schema: str | Path) -> list[Finding]:
    """Every finding `lint` reports for `instance_path` against `schema`: the walk (`Conformance.check_instance`) and,
    when it finds no ERROR, each refusal of the compile's later stages (`compile.stage_refusals`, run without
    writing), as an ERROR. `compile` refuses exactly when this holds an ERROR."""
    with stage("check"):
        findings = Conformance(schema).check_instance(instance_path)
    if not any(f.level == ERROR for f in findings):
        from . import compile as compile_mod
        name = Path(instance_path).name
        with stage("compile stages"):
            refusals = compile_mod.stage_refusals(instance_path)
        findings.extend(Finding(ERROR, name, message) for message in refusals)
    return findings


def main(argv: list[str] | None = None) -> int:
    """Lint a bundle instance against the schema it declares.

        python -m scripts.compiler.conformance <instance.yaml>

    The schema is always the one the instance declares (`identity.bundle_schema_version`), the schema `compile` reads
    too, so the two commands judge a bundle against the same file; there is no option to name another. Prints every finding (`lint()`: the walk, then the compile's later stages), one per line (ERROR, WARN, DEFER), and
    exits 1 when any is an ERROR. An exception the gate did not expect is reported the same way, as one
    `internal.error` ERROR naming the stage (`InternalError`), never as a traceback."""
    import argparse

    ap = argparse.ArgumentParser(description=main.__doc__.splitlines()[0])
    ap.add_argument("instance", type=Path)
    a = ap.parse_args(argv)
    try:
        return _lint_main(a)
    except InternalError as exc:
        print(f"{Finding(ERROR, a.instance.name, str(exc))}")
        print(f"{a.instance}: 1 error(s), 1 finding(s)")
        return 1


def _lint_main(a) -> int:
    with stage("load"):
        loaded = loader.load_repaired(a.instance)
    if loaded.data is None or loaded.repairs:
        # A file that does not parse as written is refused here, as `compile` refuses it, with the parser's line,
        # column and problem; a repair the loader verified (the repaired copy parses) follows it as the way to fix
        # it, and is never applied to what is checked.
        refusals = [Finding(ERROR, a.instance.name, f"will not load — {loaded.error}")]
        refusals.extend(Finding(ERROR, a.instance.name, r.describe()) for r in loaded.repairs)
        for f in refusals:
            print(f)
        print(f"{a.instance}: {len(refusals)} error(s), {len(refusals)} finding(s)")
        return 1
    doc = loaded.data if isinstance(loaded.data, dict) else {}
    # The version is checked before the schema file is looked up, so an older or malformed version gets the plain
    # refusal rather than a missing-file message.
    refused = schema_floor.problem(doc)
    if refused:
        print(f"{Finding(ERROR, a.instance.name, f'lint.{refused[0]}: {refused[1]}')}")
        print(f"{a.instance}: 1 error(s), 1 finding(s)")
        return 1
    version = ".".join(map(str, schema_floor.version_tuple(schema_floor.declared_version(doc))))
    schema = schema_floor.archive_for(version)
    findings = lint(a.instance, schema)
    for f in findings:
        print(f)
    errors = sum(1 for f in findings if f.level == ERROR)
    print(f"{a.instance}: {errors} error(s), {len(findings)} finding(s) against {schema.name}")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
