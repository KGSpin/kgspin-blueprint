"""The TUNABLE SURFACE: who may change a slot, read from the dictionary.

WHAT PROBLEM THIS SOLVES. Three times in two days a tuning round discovered BY
TRIAL that a slot in the domain dictionary is not a lever — `hub_eligible`, then
`fingerprint_disposition`, then `examples`, `extraction_hints`, the type
`definition`s and the `master_data` URI. Each discovery cost a measured grid cell
that measured nothing, and each was rediscovered by the next consumer, because
the dictionary said what a field IS and never said WHO MAY CHANGE IT. Every
consumer therefore re-derived the tunable set for itself and each got it wrong in
its own way.

From schema v6.3.5 the dictionary is the single authority. Every slot carries
`surface:`; this module is the one reader, exactly as `scripts/v63/deprecations.py`
is the one reader of `legacy_key_index:` — and for the same reason. Three
consumers owe an author the same answer about the same slot (the validator at
land, the compiler at compile, a workflow's registry at sweep-planning), and a
surface that one honours and another does not is worse than no declaration at
all: it makes "is this a lever" depend on which command you happened to run.

NOTHING IN THIS FILE NAMES A SLOT. If a slot name appears here, the SSOT has
moved into the code and the dictionary has become documentation.

THE FIVE SURFACES are declared in the dictionary's own `surface_contract:` block,
which is where a reader should go for what they mean. `SURFACES` below is the
closed vocabulary the reader ENFORCES; a sixth value is a ruling and an edit to
that header, not an edit here.

WHAT THE GATE ACTUALLY CHECKS, and what it deliberately does not:

  IT CHECKS a DIFF, not a document. "This instance has a `definition`" is not a
  finding — every instance does. The finding is "this emission CHANGED a
  `definition` against the record it replaces, and nothing authorised that".
  A surface is a claim about who may MOVE a value, so a gate that judged one
  document in isolation would be judging the wrong thing.

  THE PREDECESSOR IS THE LANDED RECORD. For an emission being landed, it is the
  bytes already at the destination — `scripts/land_instance.py` holds those
  anyway. For an instance already on disk it is the file's content at git HEAD,
  because "landed" in this repo means "committed" (CTO ruling 2026-08-31: the
  generator is the author, the landed copy is the record). NO PREDECESSOR IS
  REPORTED, never assumed clean: a first landing has nothing to diff, and
  silence there would read exactly like a clean diff.

  `identity.provenance.*` IS EXEMPT, and it has to be. Every emission rewrites
  the provenance block — the migration step writes its own note there, a workflow
  writes its run id — so a gate that judged provenance would refuse every
  legitimate re-landing, and a gate that refuses everything is a gate somebody
  turns off. The block carries no engine content, which is why exempting it costs
  nothing: there is nothing to smuggle through it.

  THE STAMP IS `identity.provenance.bootstrap_edit`, a v6.3.5 field carrying the
  ruling or the author. It is not a boolean. "Somebody said it was fine" being
  unwritten is the thing the stamp exists to stop.

  A STAMP IS SPENT WHEN IT LANDS. It authorises the emission it ARRIVES with, and
  an emission whose stamp is byte-equal to its predecessor's is carrying the
  PREVIOUS authorisation forward, not presenting a new one. Found by the sprint's
  own demo and it is not a corner case: a bundle instance is emitted by copying
  the record and editing it, so the stamp the migration step writes is inherited
  by every emission after it — which would have made the first stamped landing a
  permanent licence to move any non-TUNABLE slot in that instance, for ever, with
  the gate reporting each one as authorised. The rule is therefore: a stamp is
  effective only when it DIFFERS from the predecessor's. A new authorisation is a
  new sentence; copying the last one forward is exactly the move that is not
  authorisation. (First landings are unaffected — there is no predecessor and
  nothing to diff.)

THE TUNING MODE (schema v6.3.23, sprint-schema-tuning-mode-20261002). `surface:` says WHO
may move a slot; from 6.3.23 every TUNABLE slot also says BY WHICH MECHANISM, in
`tuning_mode:` — and this module enforces it on the same diff, with the same spent-stamp
rule and the same refusal shape:

  calibrated  set by the CALIBRATION STEP from the full decision matrix. A moved leaf needs
              a fresh, well-formed `identity.provenance.calibration` (matrix_sha256, n,
              split_id, lineage: measured) or a fresh `bootstrap_edit`.
  policy      swept by the SENSITIVITY BED, or measured by a CTO-ruled probe. A moved leaf needs a
              fresh, well-formed `identity.provenance.sensitivity` (bed_id, arm_id) or a fresh
              `bootstrap_edit`. From schema 6.3.48 the stamp must also RESOLVE: it names an arm
              registered in `references/beds/sensitivity-arms.yaml` (CTO-20261201-b238 (1)).
  local       the EDITOR's lists. A moved leaf needs nothing — and an emission that moves one
              while presenting a fresh calibration or sensitivity stamp is REFUSED: the
              calibration step and the bed do not edit lists, and an editor emission that
              wears a calibration stamp is a per-case nudge claiming to be a measurement,
              which is the exact error the mode exists to stop.

Active only on a dictionary that declares `tuning_mode_contract:`, so every earlier
version's verdict is byte-for-byte what it was (the regression baseline the CTO asked for
is a test over the bundles of record). A mode is resolved with LIST INDICES TRANSPARENT
(`anchors.2.trigger.weight` is the calibrated `trigger/weight`, not the local `anchors`
list) — unlike `resolve()`, whose surface answer stops at the first index and is left
exactly as it was, because nothing under a list has a different surface but one thing
under a list has a different mode.

THE CTO'S CLOSE RULINGS (2026-10-02, sprint-schema-tuning-mode-20261002; ADR-015), each
active only where the dictionary declares `tuning_mode_contract:`:

  1. NO VACUOUS "FIRST LANDING". A new version of an existing domain line is judged against
     its LINEAGE predecessor, resolved here (`lineage_predecessor`): the record the
     instance's `bootstrap_edit` header names (`<domain> X -> Y`, Y = its own version), else
     the nearest earlier landed version of the same domain. A true first landing is a NEW
     domain with no landed instance and no declared lineage, and the verdict says so.
     `--against` stays as an override.
  2. `bootstrap_edit` NO LONGER COVERS calibrated OR policy SLOTS. A calibrated change
     needs a calibration stamp and a policy change a sensitivity stamp even under a fresh
     `bootstrap_edit`, which keeps covering non-TUNABLE slots (definitions, identity) and
     local lists. The one exception is a new domain's v0 — it has no predecessor, so there
     is no diff, and every value is the bootstrap default.
  NARROWED (CTO ruling on ADR-015's open question, 2026-10-02). Only a leaf that MOVES to
  a NON-DEFAULT value on a calibrated or policy slot needs its mechanism stamp:
    (i)  a leaf that APPEARS at its declared bootstrap default, or returns TO it (a reset),
         is a bootstrap act — `bootstrap_edit` covers it. A leaf on a slot that declares NO
         default is born at bootstrap when it APPEARS (a new predicate's endpoint types, a
         block a schema hop introduces) or VANISHES; it still needs its stamp to MOVE.
    (ii) a leaf a registered migration `VersionStep` writes — replayed here on the
         predecessor, never taken on the emission's word — needs no stamp.
  3. A CALIBRATED CELL LANDS MEASURED. A moved value in a cell that carries a `lineage`
     (an `evidence_weights` cell) must land with that lineage `measured`; a calibrated value
     still marked `bootstrap` is refused even under a well-formed calibration stamp.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import dictionary, loader

REPO = Path(__file__).resolve().parents[2]

#: The closed vocabulary. Declared in the dictionary's `surface_contract:` header;
#: enforced here so a typo (`TUNEABLE`) is a refusal and not a slot that silently
#: matches no surface and is therefore, in effect, whatever the reader assumed.
SURFACES = ("TUNABLE", "BOOTSTRAP_ONLY", "AGENTIC", "DEPLOYMENT", "STRUCTURAL")

REFERENCE = "REFERENCE"

#: The one surface an ordinary tuning emission may move without authorisation.
AMENDABLE = "TUNABLE"

#: The stamp that authorises everything else, as a dotted instance path.
STAMP = "identity.provenance.bootstrap_edit"

#: Exempt from the amendment diff, with the reason in the module docstring.
EXEMPT_PREFIX = "identity.provenance."

#: The closed tuning-mode vocabulary (v6.3.23), declared in the dictionary's
#: `tuning_mode_contract:` header comment; enforced here so a typo is a refusal.
MODES = ("calibrated", "policy", "local")
CALIBRATED, POLICY, LOCAL = MODES

#: The two mode stamps, as dotted instance paths, and the fields each must carry.
CALIBRATION_STAMP = "identity.provenance.calibration"
SENSITIVITY_STAMP = "identity.provenance.sensitivity"
CALIBRATION_FIELDS = ("matrix_sha256", "n", "split_id", "lineage")
SENSITIVITY_FIELDS = ("bed_id", "arm_id")
SENSITIVITY_RECORD = "references/beds/sensitivity-arms.yaml"
SENSITIVITY_RESOLVES_SINCE = (6, 3, 48)
#: What a calibration makes of the values it sets — and the one value a
#: BOOTSTRAP_ONLY `.lineage` under a calibrated slot may move to on its stamp.
MEASURED = "measured"
SESSION_STAMP = "identity.provenance.session"
SESSION_FIELDS = ("session_id", "readout_sha256", "receipt_sha256", "n_docs", "candidates_tested", "round_count",
                  "guards", "holdout_outcome", "validation_status", "lineage", "leaves", "provisional",
                  "expires_on_calibration", "disclaimer")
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


def _session_defects(now: dict) -> list[str]:
    """The shape and the guard reading a `session` stamp must carry (Amendment 2 §1–2)."""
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


class SurfaceDefect(ValueError):
    """A dictionary whose surface declaration cannot be enforced. Named, with what."""


@dataclass(frozen=True)
class Slot:
    """One declared slot and the surface it carries."""
    path: str                       # the DICTIONARY path, wildcards intact
    surface: str
    why: str = ""
    overrides: tuple = ()           # ((suffix, surface), ...)
    tuning_mode: str = ""           # v6.3.23: calibrated | policy | local, TUNABLE only
    tuning_why: str = ""
    #: For a `surface_overrides` promotion: the mode of the slot it sits under.
    parent_mode: str = ""
    #: The dictionary's `failure_modes` (as declared) and `read_events`, on every surface.
    failure_modes: tuple = ()       # ((direction, (ids...)), ...) — hashable for the frozen dataclass
    read_events: tuple = ()

    @property
    def amendable(self) -> bool:
        return self.surface == AMENDABLE


def declares_surfaces(root: dictionary.Node) -> bool:
    """Does this dictionary version declare a surface for its slots?

    Keyed on the `surface_contract:` HEADER rather than on "some slot has one",
    so a version that annotated half its slots is INCOMPLETE (a finding) rather
    than partially governed (silence over the other half).
    """
    return bool(root.surface_contract)


def slots(root: dictionary.Node) -> dict[str, Slot]:
    """Every slot this dictionary declares, keyed by its dictionary path.

    REFUSES a surface outside the closed vocabulary, for the same reason
    `deprecations.from_index` refuses a malformed entry rather than skipping it:
    a skipped slot is one no consumer governs, and it presents as a clean run.
    """
    out: dict[str, Slot] = {}
    for node in root.walk():
        if not node.path:
            continue
        path = "/".join(node.path)
        if not node.surface:
            continue
        if node.surface not in SURFACES:
            raise SurfaceDefect(
                f"{path} declares surface {node.surface!r}, which is not one of "
                f"{', '.join(SURFACES)}. A surface outside the vocabulary governs "
                "nothing and reads as if it did.")
        overrides = []
        for suffix, surface in (node.surface_overrides or {}).items():
            if surface not in SURFACES:
                raise SurfaceDefect(
                    f"{path} declares surface_overrides[{suffix!r}] = {surface!r}, "
                    f"which is not one of {', '.join(SURFACES)}.")
            overrides.append((str(suffix), str(surface)))
        if node.tuning_mode and node.tuning_mode not in MODES:
            raise SurfaceDefect(
                f"{path} declares tuning_mode {node.tuning_mode!r}, which is not one of "
                f"{', '.join(MODES)}. A mode outside the vocabulary governs nothing.")
        if node.tuning_mode and node.surface != AMENDABLE:
            raise SurfaceDefect(
                f"{path} declares tuning_mode {node.tuning_mode!r} on surface "
                f"{node.surface}. Only a {AMENDABLE} slot is a lever, so only a "
                f"{AMENDABLE} slot has a mechanism.")
        out[path] = Slot(path=path, surface=node.surface, why=node.surface_why,
                         overrides=tuple(sorted(overrides)),
                         tuning_mode=node.tuning_mode, tuning_why=node.tuning_mode_why,
                         failure_modes=_failure_modes(node.failure_modes), read_events=node.read_events)
    return out


def _failure_modes(raw: dict) -> tuple:
    """`failure_modes` frozen as ((key, value), ...) with lists as tuples, nested maps (a map field's per-cell
    modes) recursively; `thaw` gives the declared shape back for the export."""
    def freeze(v):
        if isinstance(v, dict):
            return tuple((str(k), freeze(x)) for k, x in v.items())
        if isinstance(v, list):
            return ("__list__", tuple(freeze(x) for x in v))
        return v
    return freeze(raw) if raw else ()


def thaw(v):
    """Inverse of `_failure_modes`."""
    if isinstance(v, tuple) and len(v) == 2 and v[0] == "__list__":
        return [thaw(x) for x in v[1]]
    if isinstance(v, tuple):
        return {k: thaw(x) for k, x in v}
    return v


def declares_tuning_modes(root: dictionary.Node) -> bool:
    """Does this dictionary version declare a tuning mode on its TUNABLE slots? (v6.3.23)"""
    return bool(root.tuning_mode_contract)


def unmoded(root: dictionary.Node) -> list[str]:
    """TUNABLE slots with no `tuning_mode:` in a dictionary that claims the contract.

    The completeness check, the twin of `unannotated()`. Empty for a dictionary
    that does not declare `tuning_mode_contract:` — earlier, not incomplete.
    """
    if not declares_tuning_modes(root):
        return []
    return sorted(p for p, s in slots(root).items() if s.amendable and not s.tuning_mode)


def unannotated(root: dictionary.Node) -> list[str]:
    """Slots with no `surface:` in a dictionary that claims the contract.

    The completeness check. Empty for a dictionary that does not declare
    `surface_contract:` at all — v6.3.1 through v6.3.4 annotate nothing and are
    not incomplete, they are earlier.
    """
    if not declares_surfaces(root):
        return []
    return sorted("/".join(n.path) for n in root.walk() if n.path and not n.surface)


# -- resolving an INSTANCE leaf to its declared slot -------------------------

def resolve(leaf_path: str, root: dictionary.Node) -> tuple[Slot | None, str]:
    """The slot governing an instance leaf, and the reason when there is none.

    `leaf_path` is dotted, as `migration.changed_leaves` produces it
    (`relationships.acquired.precision.licensing_cue.cue_window_tokens`), and it
    may run PAST the declared slot: the dictionary models `evidence_weights` as
    one leaf and an instance writes `evidence_weights.spacy.lineage` inside it.
    So the walk descends as far as the skeleton goes and the REMAINDER is matched
    against that slot's `surface_overrides` — which is what those are for.

    List indices are skipped. A stoplist entry's third token is governed by the
    stoplist, and there is no world in which the skeleton declares a slot per
    index.

    SEE ALSO `resolve_mode()` (v6.3.23), which answers the MODE question and does
    NOT stop at the first index: nothing under a list has a different SURFACE, but
    `anchors[].trigger.weight` has a different MODE from `anchors`. The two answers
    are kept apart on purpose, so that no surface verdict moved when modes arrived.
    """
    declared = slots(root)
    if not declared:
        return None, "this dictionary declares no surfaces"
    node = root
    walked: list[str] = []
    remainder: list[str] = []
    for segment in leaf_path.split("."):
        if remainder or segment.isdigit():
            remainder.append(segment)
            continue
        child = node.child_for(segment)
        if child is None:
            remainder.append(segment)
            continue
        node = child
        walked.append(child.name)
    if not walked:
        return None, f"{leaf_path!r} resolves to no slot in the dictionary"
    slot = declared.get("/".join(walked))
    if slot is None:
        return None, f"{'/'.join(walked)} carries no surface declaration"
    if remainder:
        deeper = _override(slot, remainder)
        if deeper is not None:
            return deeper, ""
    return slot, ""


def _override(slot: Slot, remainder: list[str]) -> Slot | None:
    """The slot a `surface_overrides:` suffix promotes this leaf to, if any.

    `*` matches exactly ONE segment, so `*.lineage` governs
    `evidence_weights.<family>.lineage` and does not reach into a deeper shape
    nobody declared.
    """
    for suffix, surface in slot.overrides:
        parts = suffix.split(".")
        if len(parts) != len(remainder):
            continue
        if all(p == "*" or p == r for p, r in zip(parts, remainder)):
            # A suffix promoted to TUNABLE inherits its slot's mode; one demoted
            # off TUNABLE has none (it is not a lever) but remembers its parent's,
            # which is how a calibrated cell's `.lineage` is recognised.
            return Slot(path=f"{slot.path}[{suffix}]", surface=surface,
                        why=f"declared by `surface_overrides` on {slot.path}",
                        tuning_mode=slot.tuning_mode if surface == AMENDABLE else "",
                        tuning_why=slot.tuning_why if surface == AMENDABLE else "",
                        parent_mode=slot.tuning_mode)
    return None


def resolve_mode(leaf_path: str, root: dictionary.Node) -> Slot | None:
    """The TUNABLE slot whose `tuning_mode` governs an instance leaf, or None.

    Like `resolve()`, but LIST INDICES ARE TRANSPARENT: the walk steps over an
    index and keeps descending, so `anchors.2.trigger.weight` reaches the
    calibrated `trigger/weight` rather than stopping at the local `anchors`
    list. The remainder past the skeleton is matched against
    `surface_overrides` exactly as `resolve()` does. If the deepest slot reached
    is not TUNABLE, the nearest TUNABLE ancestor on the walked path answers.
    """
    declared = slots(root)
    node = root
    walked: list[str] = []
    chain: list[str] = []
    remainder: list[str] = []
    for segment in leaf_path.split("."):
        if remainder:
            remainder.append(segment)
            continue
        if segment.isdigit():
            continue
        child = node.child_for(segment)
        if child is None:
            remainder.append(segment)
            continue
        node = child
        walked.append(child.name)
        chain.append("/".join(walked))
    for depth, path in enumerate(reversed(chain)):
        slot = declared.get(path)
        if slot is None:
            continue
        if depth == 0 and remainder:
            deeper = _override(slot, [r for r in remainder if not r.isdigit()])
            if deeper is not None:
                return deeper if deeper.tuning_mode else None
        if slot.tuning_mode:
            return slot
    return None


# -- the amendment gate ------------------------------------------------------

@dataclass
class Amendment:
    """One leaf an emission moved, and the surface that governs it."""
    leaf: str
    slot: str
    surface: str
    why: str

    def __str__(self) -> str:
        return (f"{self.leaf}: governed by `{self.slot}`, surface {self.surface} "
                f"(not {AMENDABLE}). {self.why}")


@dataclass
class ModeFinding:
    """One TUNABLE leaf an emission moved by the wrong mechanism (v6.3.23)."""
    leaf: str
    slot: str
    mode: str
    why: str

    def __str__(self) -> str:
        return f"{self.leaf}: governed by `{self.slot}`, tuning_mode {self.mode}. {self.why}"


@dataclass
class Verdict:
    """What the gate found, and everything a reader needs to check it."""
    findings: list[Amendment]
    stamp: str
    changed: int
    predecessor: str
    unresolved: list[str]
    #: Leaves that moved under `identity.provenance.` and were therefore not
    #: judged. Counted rather than folded into `changed`, because "1 leaf changed,
    #: 0 on a non-TUNABLE surface" reads as if a governed leaf had been cleared
    #: when in fact nothing governed was touched at all.
    exempt: int = 0
    #: The predecessor's stamp. A stamp equal to it is SPENT — see the module
    #: docstring. Kept on the verdict rather than resolved to a bool so the
    #: refusal can show the author the sentence they accidentally re-used.
    inherited_stamp: str = ""
    #: v6.3.23 — TUNABLE leaves moved by the wrong mechanism, by mode. Empty on
    #: every dictionary that declares no `tuning_mode_contract:`.
    needs_calibration: list = field(default_factory=list)
    needs_sensitivity: list = field(default_factory=list)
    local_under_stamp: list = field(default_factory=list)
    #: The fresh mode stamps this emission presents ("" = none in effect), and
    #: what is wrong with a fresh one that is malformed.
    calibration: str = ""
    sensitivity: str = ""
    stamp_defects: list = field(default_factory=list)
    #: BOOTSTRAP_ONLY `.lineage` leaves under a calibrated slot that moved to
    #: `measured` on a fresh calibration stamp — authorised, and counted.
    measured_lineage: list = field(default_factory=list)
    unmeasured: list = field(default_factory=list)
    #: Narrowing (i): calibrated/policy leaves that APPEARED at (or returned to) their
    #: declared bootstrap default, or appeared/vanished on a slot with no default. A
    #: bootstrap act: covered by a fresh `bootstrap_edit`, refused without one.
    bootstrap_born: list = field(default_factory=list)
    #: Narrowing (ii): calibrated/policy leaves a registered migration step writes.
    migrated: list = field(default_factory=list)
    modes_declared: bool = False
    session: str = ""
    session_authorised: list = field(default_factory=list)

    @property
    def fresh_stamp(self) -> str:
        """The stamp that authorises THIS emission, if there is one."""
        return "" if self.stamp == self.inherited_stamp else self.stamp

    @property
    def mode_findings(self) -> list:
        return self.needs_calibration + self.needs_sensitivity + self.local_under_stamp

    @property
    def ok(self) -> bool:
        surface_ok = (not self.findings and not self.bootstrap_born) or bool(self.fresh_stamp)
        return surface_ok and not self.mode_findings and not self.unmeasured

    def report(self) -> str:
        lines = [f"    predecessor      {self.predecessor}",
                 f"    leaves changed   {self.changed}"
                 + (f"  ({self.exempt} under identity.provenance, not judged)"
                    if self.exempt else ""),
                 f"    non-TUNABLE      {len(self.findings)}",
                 f"    bootstrap_edit   {self.fresh_stamp or '(none in effect)'}"]
        if self.stamp and not self.fresh_stamp:
            lines.append("    (the stamp present is byte-equal to the "
                         "predecessor's — SPENT, it authorised that edit)")
        for finding in self.findings:
            lines.append(f"      {finding}")
        if self.modes_declared:
            lines.append(f"    tuning_mode      calibrated-needs-stamp {len(self.needs_calibration)} · "
                         f"policy-needs-stamp {len(self.needs_sensitivity)} · "
                         f"local-under-stamp {len(self.local_under_stamp)}")
            lines.append(f"    calibration      {self.calibration or '(none in effect)'}")
            lines.append(f"    sensitivity      {self.sensitivity or '(none in effect)'}")
            for finding in self.mode_findings:
                lines.append(f"      {finding}")
            for defect in self.stamp_defects:
                lines.append(f"      STAMP {defect}")
            if self.bootstrap_born or self.migrated:
                lines.append(f"    bootstrap acts   {len(self.bootstrap_born)} (at/to a default, or "
                             f"born/removed with no default) · migration-written "
                             f"{len(self.migrated)}")
            for leaf, lineage in self.unmeasured:
                lines.append(f"      UNMEASURED {leaf}: its cell's lineage is {lineage!r}")
            if self.measured_lineage:
                lines.append(f"    lineage->measured on the calibration stamp: "
                             f"{len(self.measured_lineage)}")
        for problem in self.unresolved:
            lines.append(f"      UNRESOLVED {problem}")
        return "\n".join(lines)

    def refusal(self) -> str:
        parts = []
        # Only the findings that are NOT covered: a fresh `bootstrap_edit` covers every
        # non-TUNABLE finding, and saying otherwise beside a mode refusal is false.
        if self.findings and not self.fresh_stamp:
            parts.append(self._surface_refusal())
        if self.bootstrap_born and not self.fresh_stamp:
            detail = "\n  ".join(str(f) for f in self.bootstrap_born)
            parts.append(
                f"this emission makes {len(self.bootstrap_born)} BOOTSTRAP move(s) on "
                f"calibrated/policy slots against {self.predecessor} — a leaf appearing at "
                f"or returning to its declared default, or born/removed on a slot with no "
                f"default — and carries no effective `{STAMP}`:\n  {detail}\n"
                f"  A bootstrap act needs no mechanism stamp, but it is still an act: stamp "
                f"it — `{STAMP}: <the ruling or the author>`.")
        defects = "".join(f"\n  The emission's stamp authorises nothing: {d}" for d in self.stamp_defects)
        if self.needs_calibration:
            detail = "\n  ".join(str(f) for f in self.needs_calibration)
            parts.append(
                f"this emission changes {len(self.needs_calibration)} leaf/leaves on a "
                f"`tuning_mode: {CALIBRATED}` slot against {self.predecessor}, and carries "
                f"no effective `{CALIBRATION_STAMP}` stamp:\n  {detail}{defects}\n"
                f"  A calibrated slot is set by the CALIBRATION STEP from the full "
                f"decision matrix with counts, never nudged per case. If this change is "
                f"a calibration, stamp it — `{CALIBRATION_STAMP}: {{matrix_sha256, n, "
                f"split_id, lineage: {MEASURED}}}`. `{STAMP}` does not cover it "
                f"(only a new domain's v0, which has no predecessor, is exempt).")
        if self.needs_sensitivity:
            detail = "\n  ".join(str(f) for f in self.needs_sensitivity)
            parts.append(
                f"this emission changes {len(self.needs_sensitivity)} leaf/leaves on a "
                f"`tuning_mode: {POLICY}` slot against {self.predecessor}, and carries "
                f"no effective `{SENSITIVITY_STAMP}` stamp:\n  {detail}{defects}\n"
                f"  A policy slot is a structural constant swept by the SENSITIVITY BED "
                f"over the full matrix, or measured by a CTO-ruled probe; it has no "
                f"probability to calibrate and no case to nudge it from. If this change is "
                f"a sensitivity-bed arm or a CTO-ruled measured probe registered in "
                f"`{SENSITIVITY_RECORD}`, stamp it — `{SENSITIVITY_STAMP}: {{bed_id, "
                f"arm_id}}`; from schema 6.3.48 the stamp must name an arm registered "
                f"there. `{STAMP}` does not cover it "
                f"(only a new domain's v0, which has no predecessor, is exempt).")
        if self.unmeasured:
            detail = "\n  ".join(f"{leaf}: the cell's lineage is {lineage!r}, not "
                                 f"{MEASURED!r}" for leaf, lineage in self.unmeasured)
            parts.append(
                f"this emission changes {len(self.unmeasured)} calibrated value(s) "
                f"against {self.predecessor} in a cell whose `lineage` does not say "
                f"{MEASURED!r}:\n  {detail}\n"
                f"  A calibrated value lands with its provenance: the cell's `lineage: "
                f"{MEASURED}` and `{CALIBRATION_STAMP}`. A moved value still marked "
                f"bootstrap is a per-case number dressed as a default.")
        if self.local_under_stamp:
            detail = "\n  ".join(str(f) for f in self.local_under_stamp)
            stamps = " and ".join(f"`{s}`" for s, v in ((CALIBRATION_STAMP, self.calibration),
                                                        (SENSITIVITY_STAMP, self.sensitivity)) if v)
            parts.append(
                f"this emission changes {len(self.local_under_stamp)} leaf/leaves on a "
                f"`tuning_mode: {LOCAL}` slot against {self.predecessor}, and carries "
                f"{stamps}:\n  {detail}\n"
                f"  A local slot is the EDITOR's: one token per FP/FN. The calibration "
                f"step and the sensitivity bed do not edit lists, and an editor's change "
                f"under a calibration or sensitivity stamp is a per-case edit claiming to "
                f"be a measurement. Land the list edit and the stamped change as separate "
                f"emissions.")
        return "\n".join(parts)

    def _surface_refusal(self) -> str:
        detail = "\n  ".join(str(f) for f in self.findings)
        spent = ""
        if self.stamp and not self.fresh_stamp:
            spent = (f"\n  The emission DOES carry a `{STAMP}`, and it is byte-equal "
                     f"to the one already in {self.predecessor} — so it is the "
                     f"authorisation for THAT edit, carried forward by copying the "
                     f"record. A stamp authorises the change it arrives with. Write "
                     f"the ruling for THIS one.")
        return (
            f"this emission changes {len(self.findings)} leaf/leaves on a "
            f"NON-TUNABLE surface against {self.predecessor}, and carries no "
            f"effective `{STAMP}` stamp:\n  {detail}{spent}\n"
            f"  A non-TUNABLE slot is not a lever: no workflow proposes it "
            f"and a sweep that moves it is measuring something nobody declared. "
            f"If this change is intended, stamp it — `{STAMP}: <the ruling or the "
            f"author>` — and the emission is accepted with the authorisation on "
            f"the record.")


def check_amendment(before: dict | None, after: dict, root: dictionary.Node, *,
                    predecessor: str = "the landed predecessor") -> Verdict:
    """Every leaf `after` moved against `before` that a non-TUNABLE slot governs —
    and, on a dictionary declaring `tuning_mode_contract:` (v6.3.23), every
    TUNABLE leaf moved by the wrong mechanism (see the module docstring).

    `before is None` means there is no landed predecessor — a first landing. The
    verdict is clean and SAYS SO in `predecessor`, rather than being clean in a
    way indistinguishable from a diff that found nothing.
    """
    from . import migration

    stamp = _stamp(after)
    modes = declares_tuning_modes(root)
    if before is None:
        return Verdict([], stamp, 0, "(none — first landing, nothing to diff)", [],
                       modes_declared=modes)
    inherited = _stamp(before)
    calibration, cal_defects = _mode_stamp(after, before, "calibration", CALIBRATION_FIELDS)
    sensitivity, sens_defects = _mode_stamp(after, before, "sensitivity", SENSITIVITY_FIELDS)
    if sensitivity.ok and _sensitivity_resolves(root):
        unresolved_stamp = _unregistered_sensitivity(after)
        if unresolved_stamp:
            sens_defects = sens_defects + [unresolved_stamp]
            sensitivity = ModeStamp(text=sensitivity.text, fresh=True, ok=False)
    session, sess_defects = _mode_stamp(after, before, "session", SESSION_FIELDS)
    if calibration.ok:                        # Amendment 2: session yields unconditionally to calibration
        session, sess_defects = ModeStamp(), []
    sess_leaves = ((((after.get("identity") or {}).get("provenance") or {}).get("session") or {}).get("leaves")
                   or {}) if session.ok else {}
    session_authorised: list[str] = []
    needs_cal: list[ModeFinding] = []
    needs_sens: list[ModeFinding] = []
    local_hit: list[ModeFinding] = []
    measured: list[str] = []
    unmeasured: list[tuple[str, str]] = []
    born: list[ModeFinding] = []
    migrated_leaves: list[str] = []
    conversions = _migration_writes(before, after) if modes else {}
    before_leaves = migration.changed_leaves({}, before) if modes else []
    before_set = set(before_leaves)
    after_set = set(migration.changed_leaves({}, after)) if modes else set()

    findings: list[Amendment] = []
    unresolved: list[str] = []
    exempt = 0
    changed = migration.changed_leaves(before, after)
    for leaf in changed:
        if leaf.startswith(EXEMPT_PREFIX):
            exempt += 1
            continue
        slot, problem = resolve(leaf, root)
        if slot is None:
            unresolved.append(f"{leaf}: {problem}")
            continue
        if not slot.amendable:
            if (modes and slot.parent_mode == CALIBRATED and calibration.ok
                    and leaf.rsplit(".", 1)[-1] == "lineage"
                    and _leaf_value(after, leaf) == MEASURED):
                measured.append(leaf)
                continue
            findings.append(Amendment(leaf=leaf, slot=slot.path,
                                      surface=slot.surface, why=slot.why))
            continue
        if not modes:
            continue
        governing = resolve_mode(leaf, root)
        if governing is None:
            unresolved.append(f"{leaf}: no tuning_mode governs it")
            continue
        finding = ModeFinding(leaf=leaf, slot=governing.path, mode=governing.tuning_mode,
                              why=governing.tuning_why)
        if governing.tuning_mode in (CALIBRATED, POLICY):
            # Narrowing (ii): the registered migration wrote exactly this.
            if leaf in conversions and _leaf_value(after, leaf) == conversions[leaf]:
                migrated_leaves.append(leaf)
                continue
            # Narrowing (i): a bootstrap act, not a move.
            default = bootstrap_default(leaf, governing, root, document=after)
            appeared, vanished = leaf not in before_set, leaf not in after_set
            if vanished or (default is NO_DEFAULT and appeared) or (
                    default is not NO_DEFAULT and _leaf_value(after, leaf) == default):
                born.append(finding)
                continue
        by_session = (governing.tuning_mode == CALIBRATED and not calibration.ok and leaf in sess_leaves
                      and _leaf_value(after, leaf) == sess_leaves[leaf])
        if governing.tuning_mode == CALIBRATED:
            lineage = _cell_lineage(after, leaf, slot)
            if lineage is not None and lineage != MEASURED and not by_session:
                unmeasured.append((leaf, lineage))
        if by_session:
            session_authorised.append(leaf)    # Amendment 2: listed in the session stamp, at that value
        elif governing.tuning_mode == CALIBRATED and not calibration.ok:
            needs_cal.append(finding)
        elif governing.tuning_mode == POLICY and not sensitivity.ok:
            needs_sens.append(finding)
        elif governing.tuning_mode == LOCAL and (calibration.fresh or sensitivity.fresh):
            local_hit.append(finding)
    return Verdict(findings, stamp, len(changed), predecessor, unresolved,
                   exempt=exempt, inherited_stamp=inherited,
                   needs_calibration=needs_cal, needs_sensitivity=needs_sens,
                   local_under_stamp=local_hit,
                   calibration=calibration.text if calibration.fresh else "",
                   sensitivity=sensitivity.text if sensitivity.fresh else "",
                   stamp_defects=cal_defects + sens_defects + sess_defects,
                   session=session.text if session.fresh else "", session_authorised=session_authorised,
                   measured_lineage=measured, unmeasured=unmeasured,
                   bootstrap_born=born, migrated=migrated_leaves, modes_declared=modes)


def _stamp(document: dict) -> str:
    return str(((document.get("identity") or {}).get("provenance") or {})
               .get("bootstrap_edit") or "").strip()


@dataclass(frozen=True)
class ModeStamp:
    """A calibration or sensitivity stamp as this emission presents it."""
    text: str = ""          # a one-line rendering, "" when absent
    fresh: bool = False     # present and NOT byte-equal to the predecessor's
    ok: bool = False        # fresh AND carries every required field


def _mode_stamp(after: dict, before: dict, key: str,
                fields_: tuple[str, ...]) -> tuple[ModeStamp, list[str]]:
    """The emission's `identity.provenance.<key>` stamp, freshness and shape.

    SPENT exactly as `bootstrap_edit` is: byte-equal to the predecessor's
    authorises nothing new. A fresh stamp missing a required field, or a
    calibration whose `n` is not a positive integer or whose `lineage` is not
    `measured`, authorises nothing and the defect is named in the refusal.
    """
    def block(doc: dict) -> object:
        return ((doc.get("identity") or {}).get("provenance") or {}).get(key)

    now, then = block(after), block(before)
    if now in (None, "", {}):
        return ModeStamp(), []
    text = (", ".join(f"{k}={now.get(k)!r}" for k in fields_)
            if isinstance(now, dict) else repr(now))
    if now == then:
        return ModeStamp(text=text), []
    where = f"identity.provenance.{key}"
    defects: list[str] = []
    if not isinstance(now, dict):
        defects.append(f"{where} is {type(now).__name__}, not a mapping of {', '.join(fields_)}")
    else:
        missing = [k for k in fields_ if now.get(k) in (None, "")]
        if missing:
            defects.append(f"{where} lacks {', '.join(missing)}")
        if key == "session":
            defects += _session_defects(now)
        if key == "calibration":
            n = now.get("n")
            if n is not None and (isinstance(n, bool) or not isinstance(n, int) or n < 1):
                defects.append(f"{where}.n is {n!r}, not a positive integer count")
            if now.get("lineage") not in (None, "", MEASURED):
                defects.append(f"{where}.lineage is {now.get('lineage')!r}, not {MEASURED!r}")
    return ModeStamp(text=text, fresh=True, ok=not defects), defects


def _sensitivity_resolves(root: dictionary.Node) -> bool:
    """Must a fresh sensitivity stamp resolve against the record on this dictionary? (6.3.48 on; CTO b238 (1))"""
    key = version_key(root.schema_version)
    return key is not None and key >= SENSITIVITY_RESOLVES_SINCE


def _unregistered_sensitivity(document: dict) -> str:
    """'' when the document's sensitivity stamp names a registered arm, else the defect that says it does not."""
    try:
        from ..beds import sensitivity_arms  # the arm registry, beside v63/ where a tree carries one
    except ImportError:
        # This distribution carries no arm registry, so no stamp can be shown to name a registered arm: refused,
        # never passed unchecked.
        return (f"{SENSITIVITY_STAMP} cannot be resolved: the sensitivity-arm registry (`{SENSITIVITY_RECORD}`) is "
                "not part of this distribution")
    stamp = ((document.get("identity") or {}).get("provenance") or {}).get("sensitivity") or {}
    if sensitivity_arms.resolve(stamp) is not None:
        return ""
    return (f"{SENSITIVITY_STAMP} names bed_id={stamp.get('bed_id')!r}, arm_id={stamp.get('arm_id')!r}, which is "
            f"not an arm registered in `{SENSITIVITY_RECORD}`")


def _cell_lineage(document: dict, leaf: str, slot: Slot) -> str | None:
    """The `lineage` of the CELL a calibrated leaf sits in, or None if it has none.

    A cell carries a lineage exactly where its slot declares a `*.lineage` override
    (`evidence_weights`); the cell is the leaf's parent mapping. A scalar cell — the
    one-bin form — has no lineage to state, and a floor or a threshold is not a cell.
    """
    if not any(suffix.endswith("lineage") for suffix, _ in slot.overrides):
        return None
    parent, _, name = leaf.rpartition(".")
    if name == "lineage":
        return None
    cell = _leaf_value(document, parent)
    if not isinstance(cell, dict) or "lineage" not in cell:
        return None
    return str(cell.get("lineage"))


# -- narrowing (i): the DECLARED bootstrap default of a calibrated/policy leaf --

#: No default is declared for the slot (most policy slots; several calibrated ones).
NO_DEFAULT = object()


def bootstrap_default(leaf: str, slot: Slot, root: dictionary.Node, *,
                      document: dict | None = None) -> object:
    """The value the dictionary DECLARES a generator writes into this leaf, or NO_DEFAULT.

    Three declarations exist, each read from the dictionary and never restated here:
    a slot's own `bootstrap:` (identity-resolution weights, ratio, window);
    `evidence_family_defaults:` for an `evidence_weights` cell's `value` /
    `normalization` (and the one-bin scalar form); `relationship_floor_defaults:`
    for a per-source `relationships.<P>.confidence_floor.<source>`, read through
    `scripts/v63/rel_floors.py` — and, given the `document` the leaf lives in, the
    `bound_unreachable` rule's `required_cell` on a predicate that rule reaches (v6.3.15:
    the ONLY legal value there, so the only value a generator writes; found when lorem
    hopped 6.3.14 -> 6.3.25, sprint-schema-v6325-model-labels-lorem-20261003). Anything
    else has no declared default.
    """
    base = slot.path.split("[", 1)[0]
    node = root
    for name in base.split("/"):
        node = node.children.get(name) if node is not None else None
    if node is not None and node.bootstrap is not None and "[" not in slot.path:
        if base == "relationships/<REL_NAME>/evidence_weights" and isinstance(node.bootstrap, dict):
            # SCHEMA v6.3.35: the relationship collapse's
            # bootstrap is a MAP producer -> {value, lineage}, and the leaf a generator writes is one cell's field
            # (`relationships.<P>.evidence_weights.<producer>.value`), so the default is read at that depth.
            # Scoped to this one slot: every other slot's `bootstrap:` is answered whole, as before.
            parts = leaf.split(".")
            rest = parts[parts.index("evidence_weights") + 1:] if "evidence_weights" in parts else []
            value: object = node.bootstrap
            for key in rest:
                if not isinstance(value, dict) or key not in value:
                    return NO_DEFAULT
                value = value[key]
            return value
        return node.bootstrap
    parts = [p for p in leaf.split(".")]
    if base.endswith("/evidence_weights") and "evidence_weights" in parts:
        rest = parts[parts.index("evidence_weights") + 1:]
        row = (root.evidence_family_defaults or {}).get(rest[0]) if rest else None
        if isinstance(row, dict):
            field_ = rest[1] if len(rest) > 1 else "value"
            if field_ in ("value", "normalization") and field_ in row:
                return row[field_]
        return NO_DEFAULT
    if base == "relationships/<REL_NAME>/confidence_floor" and len(parts) == 4:
        from . import rel_floors
        declared = rel_floors.defaults(root)
        if document is not None:
            # The rule is read for the DOCUMENT'S OWN schema version, as the compile reads it
            # (`rel_floors.defaults_for`): a 6.3.9 instance judged against a later dictionary
            # never answered to a 6.3.15 rule, so its per-predicate default stands.
            own = rel_floors.defaults_for(str((document.get("identity") or {}).get("bundle_schema_version") or ""))
            spec = ((document.get("relationships") or {}).get(parts[1]))
            required = rel_floors.required_on_bound(own, spec, parts[3])
            if required is not None:
                return required
        if declared.declares():
            return rel_floors.bootstrap_for(declared, parts[1]).get(parts[3], NO_DEFAULT)
    return NO_DEFAULT


# -- narrowing (ii): what a registered migration step WRITES -------------------

def _migration_writes(before: dict, after: dict) -> dict[str, object]:
    """Leaf -> value for every leaf the registered `VersionStep` chain from the
    predecessor's schema to the emission's writes, REPLAYED on the predecessor.

    Empty when the schema did not move, or no registered chain connects the two
    versions — an emission that merely CLAIMS a migration is judged as content.
    """
    import tempfile

    import yaml

    from . import migration

    def version(doc: dict) -> str:
        return str((doc.get("identity") or {}).get("bundle_schema_version") or "")

    frm, to = version(before), version(after)
    if not frm or frm == to:
        return {}
    chain, at = [], frm
    steps = {s.frm: s for s in migration.VERSION_STEPS}
    while at != to:
        step = steps.get(at)
        if step is None:
            return {}
        chain.append(step)
        at = step.to
    doc = before
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for step in chain:
                staged = yaml.safe_load(yaml.safe_dump(doc))
                staged.setdefault("identity", {})["domain_version"] = step.frm
                path = Path(tmp) / "step.yaml"
                path.write_text(yaml.safe_dump(staged, sort_keys=False, allow_unicode=True),
                                encoding="utf-8")
                doc = migration.apply_step(path, step).document
    except Exception:        # a chain that does not apply writes nothing, and exempts nothing
        return {}
    written = migration.changed_leaves(before, doc)
    return {leaf: _leaf_value(doc, leaf) for leaf in written}



#: The landed instances of record. `_archived/` holds retired records, never lineage.
DOMAINS = REPO / "references" / "bundles" / "domains"

#: A version ON A LINE: `6.3.27`, `6.3.22-v7`. R&D relabels (`6.3.18-rd`) are not on it.
_VERSION = r"\d+(?:\.\d+)+(?:-v\d+)?"
_LINEAGE = re.compile(
    rf"\b(?P<frm_domain>[a-z][a-z0-9_]*)\s+v?(?P<frm>{_VERSION})\s*->\s*"
    rf"(?:(?P<to_domain>[a-z][a-z0-9_]*)\s+)?v?(?P<to>{_VERSION})\b")


class LineageError(ValueError):
    """An instance whose lineage predecessor cannot be resolved. Named, with what."""


def version_key(version: str) -> tuple[int, ...] | None:
    """`6.3.22-v7` -> (6, 3, 22, 7); None for a version that is not on a line."""
    if not re.fullmatch(_VERSION, version or ""):
        return None
    return tuple(int(x) for x in re.findall(r"\d+", version))


def _records(root: Path) -> list[tuple[str, str, Path]]:
    """(domain, domain_version, path) of every landed instance under `root`."""
    import yaml
    out = []
    for path in sorted(Path(root).glob("*/*.yaml")):
        try:
            data = yaml.load(path.read_text(encoding="utf-8"),
                             Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        except yaml.YAMLError:
            continue
        identity = (data or {}).get("identity") if isinstance(data, dict) else None
        if isinstance(identity, dict) and identity.get("domain"):
            out.append((str(identity["domain"]), str(identity.get("domain_version") or ""),
                        path))
    return out


def lineage_predecessor(document: dict, domains_root: Path | str = DOMAINS
                        ) -> tuple[dict | None, str]:
    """The record a new version of a domain line replaces, and how it was found.

    In order: the record the `bootstrap_edit` header DECLARES (`<domain> X -> Y` where Y
    is this instance's own version); else the nearest EARLIER landed version of the same
    domain. None only for a NEW domain — no landed instance of it anywhere — and the
    label says so in those words. A declared predecessor that is not landed, or a
    version that cannot be placed on a line that exists, is a LineageError: guessing
    either would hand the cop a baseline nobody declared.
    """
    import yaml

    identity = document.get("identity") or {}
    domain = str(identity.get("domain") or "")
    version = str(identity.get("domain_version") or "")
    records = _records(Path(domains_root))
    header = str((identity.get("provenance") or {}).get("bootstrap_edit") or "")
    for match in _LINEAGE.finditer(header):
        to_domain = match.group("to_domain") or match.group("frm_domain")
        if to_domain != domain or match.group("to") != version:
            continue
        hits = [p for d, v, p in records
                if d == match.group("frm_domain") and v == match.group("frm")]
        if not hits:
            raise LineageError(
                f"the `bootstrap_edit` header declares the lineage `{match.group(0)}`, and "
                f"no landed instance under {domains_root} is {match.group('frm_domain')} "
                f"{match.group('frm')}. Land the predecessor first, or name it with "
                f"`--against`.")
        return (yaml.safe_load(hits[0].read_text(encoding="utf-8")),
                f"{hits[0].name} (declared lineage `{match.group(0)}`)")
    line = [(version_key(v), v, p) for d, v, p in records if d == domain]
    if not line:
        return None, (f"(none — first landing of a NEW domain `{domain}`: no landed instance "
                      f"of it and no declared lineage; a v0 has nothing to diff)")
    key = version_key(version)
    earlier = [(k, v, p) for k, v, p in line if key is not None and k is not None and k < key]
    if not earlier:
        raise LineageError(
            f"{domain} {version!r} is a version of an existing domain line "
            f"({len(line)} landed instance(s)) with no declared lineage and no earlier "
            f"landed version to diff against. A new version of an existing line is never "
            f"a first landing: declare `{domain} X -> {version}` in `bootstrap_edit`, or "
            f"name the predecessor with `--against`.")
    _, found, path = max(earlier, key=lambda row: row[0])
    return (yaml.safe_load(path.read_text(encoding="utf-8")),
            f"{path.name} (nearest earlier {domain} version on the line, {found})")


def _leaf_value(document: object, dotted: str) -> object:
    node = document
    for segment in dotted.split("."):
        if isinstance(node, list) and segment.isdigit() and int(segment) < len(node):
            node = node[int(segment)]
        elif isinstance(node, dict) and segment in node:
            node = node[segment]
        else:
            return None
    return node


def landed_predecessor(path: str | Path) -> tuple[dict | None, str]:
    """The committed content of `path`, and how it was obtained.

    "Landed" means committed: the tuning lane's generator is the AUTHOR and the
    copy under version control is the RECORD (CTO 2026-08-31). A file git does not
    know about has no predecessor and the caller is TOLD which of the two it got.
    """
    path = Path(path).resolve()
    try:
        rel = path.relative_to(REPO)
    except ValueError:
        return None, f"(none — {path} is outside {REPO})"
    result = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=REPO,
                            capture_output=True, text=True)
    if result.returncode != 0:
        return None, f"(none — {rel} is not in HEAD; first landing)"
    # PLAIN parse, not the repairing one. A repairing reader would silently
    # normalise the BASELINE of a diff, and every leaf the normalisation touched
    # would then present as content this emission moved. A landed record that
    # needs a quote repair is already refused upstream — by `land_instance.py`
    # (conformance reports every repair as an ERROR) and by `migration.apply_step`
    # ("a migration that silently normalises its input is a content change wearing
    # a version bump") — so the case this declines to paper over cannot reach here
    # through a sanctioned route, and if it ever does it should be loud.
    import yaml
    try:
        data = yaml.safe_load(result.stdout)
    except yaml.YAMLError as exc:
        return None, f"(none — HEAD:{rel} will not parse as written: {exc.__class__.__name__})"
    if not isinstance(data, dict):
        return None, f"(none — HEAD:{rel} did not load as a mapping)"
    return data, f"HEAD:{rel}"


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        description="Check an emission's diff against its landed predecessor for "
                    "changes to non-TUNABLE slots.")
    ap.add_argument("--instance", required=True, type=Path)
    ap.add_argument("--dictionary", required=True, type=Path)
    ap.add_argument("--against", type=Path,
                    help="the predecessor to diff against (default: the "
                         "instance's own content at git HEAD)")
    args = ap.parse_args(argv)

    root = dictionary.load(args.dictionary)
    missing = unannotated(root)
    if missing:
        print(f"REFUSING: {args.dictionary.name} declares `surface_contract:` and "
              f"{len(missing)} slot(s) carry no `surface:`: {missing[:5]}")
        return 2
    moded = unmoded(root)
    if moded:
        print(f"REFUSING: {args.dictionary.name} declares `tuning_mode_contract:` and "
              f"{len(moded)} TUNABLE slot(s) carry no `tuning_mode:`: {moded[:5]}")
        return 2
    after = loader.load_repaired(args.instance).data or {}
    if args.against:
        before = loader.load_repaired(args.against).data
        where = str(args.against)
    else:
        before, where = landed_predecessor(args.instance)
        if before is None and declares_tuning_modes(root):
            try:
                before, where = lineage_predecessor(after)
            except LineageError as exc:
                print(f"REFUSING: {exc}")
                return 2

    verdict = check_amendment(before, after, root, predecessor=where)
    print(f"# Surface amendment check — {args.instance.name}")
    print(verdict.report())
    if not verdict.ok:
        print("\nREFUSING: " + verdict.refusal())
        return 2
    if verdict.findings:
        print(f"\nACCEPTED with authorisation: {verdict.fresh_stamp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
