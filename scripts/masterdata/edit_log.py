"""The master-data edit log: append-only, hash-chained master DML (FLEET-ADR-108 section 3.1; CTO R97).

    python3 -m scripts.masterdata.edit_log check  <domain dir> [--masterset <f>]... [--drafts <drafts.jsonl>]
    python3 -m scripts.masterdata.edit_log append <domain dir> <entry.json|-> [--masterset <f>]...
    python3 -m scripts.masterdata.edit_log head   <domain dir> --position <p>  the chain head at p (64 hex)
    python3 -m scripts.masterdata.edit_log status <domain dir> [--receipt <receipt.json>] [--discovery]

The log lives at `<domain dir>/edits/edit-log.jsonl` (format: references/contracts/masterdata-edit-log.schema.json).
Each line is one entry in CANONICAL form — `json.dumps(entry, sort_keys=True, separators=(",", ":"),
ensure_ascii=False)` plus one newline — and carries `position` (1-based, contiguous) and `prev_sha256` (the sha256
of the previous line's canonical bytes; 64 zeros for the first). The HEAD at position p is the sha256 of line p's
canonical bytes; through the chain it commits to the whole prefix. A snapshot pointer records it as
`edit_log_head` (R97 D6), and `head --position p` prints it for the adapter's manifest.

REFUSED by `check`, each with its own key:

  masterdata.edit.non_canonical      a line is not the canonical rendering of its own JSON (or is not JSON)
  masterdata.edit.schema             a line does not validate against the edit-log contract
  masterdata.edit.unknown_op         a line names an op the format does not declare
  masterdata.edit.gap                positions are not 1, 2, 3, ... in file order
  masterdata.edit.chain_broken       a line's prev_sha256 is not the sha256 of the line before it
  masterdata.edit.prefix_rewritten   a snapshot pointer under snapshots/ names (edit_log_position p, edit_log_head
                                     h) and the log's head at p is not h, or the log is shorter than p: the prefix a
                                     snapshot was sealed over has been edited or truncated
  masterdata.edit.person_refused     an entry carries seat_type PERSON (CEO 2026-10-22: no person masters)
  masterdata.edit.actual_name        a stoplist.add whose surface is the master's actual name, not a sole-basis
                                     alias (ADR section 4.3)
  masterdata.edit.domain             an entry's scope names another domain than its directory
  masterdata.edit.bad_reference      a withdraw names a position that is not an earlier, still-standing add

ENTRY FORMAT 2 (sprint-adr108-phase2-20261102; CTO RR-B1). A line carrying `derivation` or `review` is format 2;
every other line is format 1 and keeps its bytes. The append tool picks the format. Refused, each by its own key:

  masterdata.edit.derivation_basis   basis generic_token without a derivation, a derivation on another basis, a
                                     derived entry that also carries a discovery_set, or one naming a master_id (a
                                     derived entry is scoped by alias kind: target.master_id null)
  masterdata.edit.derivation_arith   share is not masters_with_token / masters_total exactly, k > n, or a
                                     share_cutoff entry whose share is below its threshold
  masterdata.edit.derivation_family  family_size or selection_method missing, family_size < 1, top_k missing under
                                     top_k (or present under share_cutoff), or top_k > family_size (VP DS #3)
  masterdata.edit.derivation_snapshot  snapshot_id names no manifest under the domain's snapshots/
  masterdata.edit.derivation_script  the script resolves on this host and its sha256 is not script_sha256 (a script
                                     that does not resolve here is reported `script=unverified` by `status`)
  masterdata.edit.review_method      a reviewed alias.add whose audit.method is missing or does not start with
                                     `direct_source_text` (CTO r2 ruling 2026-11-02)
  masterdata.edit.review_underpowered  a reviewed alias.add with audit.correct < REVIEW_MIN_CORRECT (CTO r2 ruling)
  masterdata.edit.review_arith       audit.correct > audit.audited, or ci95_wilson is not the Wilson 95% interval of
                                     correct/audited at three decimals
  masterdata.edit.review_pending     reviewer or reviewed_on is null: a DRAFT, appendable only once the human review
                                     is recorded (the drafting lane never fills these)
  masterdata.edit.alias_collision    an alias.add whose surface this or an earlier entry's review lists as a
                                     counter-example, or (with --masterset) a surface that is already an alias of
                                     ANOTHER master in the supplied master set(s)

`check --drafts <file>` checks each line of a drafts file (content fields only, no format/position/prev_sha256; or a
wrapper object carrying them under "draft") as if it were appended, in order, after the log; it writes nothing. `--masterset` reads the adapter's
`<source>.masterset.json` exports (entities[].entity_id + alias_entries[].surface) off-repo.
`status --discovery` prints each entry's discovery_set.doc_ids: the documents its evaluation must exclude.

STATUS IS DERIVED, NEVER STORED. An add is `withdrawn` once a later withdraw names it; otherwise it is `of-record`
when it sits at or below the edit_log_position of the snapshot CURRENT names, else `candidate`.

DOMAIN-GENERIC (CTO R57): a domain is a directory; no domain, source, alias or seat type of record is named here.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import _common

EDITS_DIR = "edits"
LOG_NAME = "edit-log.jsonl"
GENESIS = "0" * 64
FORMAT = 1           # a line with neither `derivation` nor `review`
FORMAT_EXTENDED = 2  # a line carrying `derivation` or `review` (RR-B1)
DERIVATION_METHOD = "master_list_token_frequency/1"
GENERIC_TOKEN = "generic_token"
SELECTION_METHODS = ("share_cutoff", "top_k")
#: Ruling r2, 2026-11-02 (Phase-1 DS #1/#2): a reviewed alias.add rests on a
#: DIRECT audit of model output against source text, with at least this many audited correct rows.
REVIEW_MIN_CORRECT = 10
REVIEW_METHOD_PREFIX = "direct_source_text"
#: the two-sided 95% normal quantile of the Wilson score interval; recorded intervals are compared at 3 decimals
WILSON_Z = 1.959963984540054
WILSON_TOLERANCE = 0.0005
OPS = ("stoplist.add", "stoplist.withdraw", "alias.add", "alias.drop", "alias.kind_change", "master.merge",
       "master.retire")
#: 2026-10-22: a person is never a master. The seat type is a fleet-wide vocabulary word, not domain content.
REFUSED_SEAT_TYPE = "PERSON"


def canonical(entry: dict) -> str:
    """The canonical text of one entry, without the newline."""
    return json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def line_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def log_path(domain_dir: Path | str) -> Path:
    return Path(domain_dir) / EDITS_DIR / LOG_NAME


@dataclass(frozen=True)
class Line:
    number: int          # 1-based line number in the file
    text: str            # the line as written, without its newline
    entry: dict | None   # parsed JSON object, or None when the line is not one


def read_lines(path: Path) -> list[Line]:
    if not path.is_file():
        return []
    raw = path.read_bytes().decode("utf-8")
    out: list[Line] = []
    for i, text in enumerate(raw.split("\n")[:-1] if raw.endswith("\n") else raw.split("\n"), start=1):
        if text == "" and i == 1 and raw == "":
            continue
        try:
            doc = json.loads(text)
        except ValueError:
            doc = None
        out.append(Line(i, text, doc if isinstance(doc, dict) else None))
    return out


def entries(domain_dir: Path | str) -> list[dict]:
    """The parsed entries of a domain's log (unparseable lines skipped; `check` reports them)."""
    return [ln.entry for ln in read_lines(log_path(domain_dir)) if ln.entry is not None]


def heads(lines: list[Line]) -> dict[int, str]:
    """position -> head (sha256 of that line's bytes as written), for every parsed line with an int position."""
    return {ln.entry["position"]: line_sha(ln.text) for ln in lines
            if ln.entry is not None and isinstance(ln.entry.get("position"), int)}


def head(domain_dir: Path | str, position: int) -> str | None:
    """The chain head at `position`; None at position 0 (the empty log has no head)."""
    if position == 0:
        return None
    return heads(read_lines(log_path(domain_dir))).get(position)


def snapshot_pins(domain_dir: Path) -> list[tuple[str, int, str | None]]:
    """(pointer file name, edit_log_position, edit_log_head) for every snapshot pointer naming a position > 0."""
    base = domain_dir / _common.SNAPSHOTS_DIR
    out = []
    for path in sorted(base.glob(f"*{_common.MANIFEST_SUFFIX}")) if base.is_dir() else ():
        try:
            doc = _common.load(path)
        except ValueError:
            continue
        pos = doc.get("edit_log_position") if isinstance(doc, dict) else None
        if isinstance(pos, int) and pos > 0:
            out.append((path.name, pos, doc.get("edit_log_head")))
    return out


def _seat_types(value) -> list[str]:
    found = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "seat_type" and isinstance(v, str):
                found.append(v)
            found += _seat_types(v)
    elif isinstance(value, list):
        for v in value:
            found += _seat_types(v)
    return found


def _fold(s: str) -> str:
    """Case and punctuation fold used only to compare a surface with a master's name."""
    return "".join(c for c in s.casefold() if c.isalnum())


def entry_format(entry: dict) -> int:
    return FORMAT_EXTENDED if ("derivation" in entry or "review" in entry) else FORMAT


def wilson95(correct: int, n: int) -> tuple[float, float]:
    """The Wilson score interval (95%) on correct/n."""
    if n <= 0:
        return 0.0, 1.0
    z2 = WILSON_Z * WILSON_Z
    p = correct / n
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = WILSON_Z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    # rounded at 12 places so that k = n gives an upper bound of exactly 1.0, not 0.9999999999999999
    return max(0.0, round(centre - half, 12)), min(1.0, round(centre + half, 12))


def resolve_script(path: str) -> Path | None:
    """A derivation's script on this host: `~` expanded, relative paths read from the repo root; None if absent."""
    p = Path(os.path.expanduser(path))
    if not p.is_absolute():
        p = _common.REPO / p
    return p if p.is_file() else None


def script_state(derivation: dict) -> str:
    """verified | mismatch | unverified (the script does not resolve on this host)."""
    found = resolve_script(str(derivation.get("script") or ""))
    if found is None:
        return "unverified"
    return "verified" if _common.sha256_file(found) == derivation.get("script_sha256") else "mismatch"


def snapshot_ids(domain_dir: Path) -> set[str]:
    base = domain_dir / _common.SNAPSHOTS_DIR
    return {p.name[:-len(_common.MANIFEST_SUFFIX)] for p in base.glob(f"*{_common.MANIFEST_SUFFIX}")} \
        if base.is_dir() else set()


def load_masterset(paths, wanted: set[str] | None = None) -> dict[str, set[str]]:
    """folded surface -> the entity ids carrying it as an alias, over the adapter's masterset exports.
    `wanted` (folded surfaces) keeps the index small when the export is large."""
    index: dict[str, set[str]] = {}
    for path in paths:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        for ent in doc.get("entities") or ():
            eid = ent.get("entity_id")
            for a in ent.get("alias_entries") or ():
                key = _fold(str(a.get("surface") or ""))
                if key and (wanted is None or key in wanted):
                    index.setdefault(key, set()).add(eid)
    return index


def _derivation_problems(e: dict, at: str, snaps: set[str] | None) -> list[str]:
    out = []
    d = e.get("derivation")
    target = e.get("target") if isinstance(e.get("target"), dict) else {}
    generic = e.get("basis") == GENERIC_TOKEN
    if generic and not isinstance(d, dict):
        out.append(f"masterdata.edit.derivation_basis {at}: basis {GENERIC_TOKEN} with no derivation block (a generic "
                   "token is derived from the master list; its evidence is the derivation)")
    if isinstance(d, dict) and not generic:
        out.append(f"masterdata.edit.derivation_basis {at}: a derivation on basis {e.get('basis')!r}; only "
                   f"{GENERIC_TOKEN} entries are derived")
    if not isinstance(d, dict):
        return out
    if "discovery_set" in e:
        out.append(f"masterdata.edit.derivation_basis {at}: a derived entry carries a discovery_set; its evidence is "
                   "the derivation over the master list, not documents")
    if target.get("master_id") is not None:
        out.append(f"masterdata.edit.derivation_basis {at}: a derived entry names master_id "
                   f"{target.get('master_id')!r}; it is scoped by alias kind (target.master_id null)")
    k, n, share = d.get("masters_with_token"), d.get("masters_total"), d.get("share")
    if isinstance(k, int) and isinstance(n, int) and n >= 1 and isinstance(share, (int, float)):
        if k > n:
            out.append(f"masterdata.edit.derivation_arith {at}: masters_with_token {k} > masters_total {n}")
        elif share != k / n:
            out.append(f"masterdata.edit.derivation_arith {at}: share {share!r} is not {k}/{n} = {k / n!r}")
        thr = d.get("threshold")
        if d.get("selection_method") == "share_cutoff" and isinstance(thr, (int, float)) and share < thr:
            out.append(f"masterdata.edit.derivation_arith {at}: selected by share_cutoff with share {share!r} below "
                       f"its threshold {thr!r}")
    fam, sel, top = d.get("family_size"), d.get("selection_method"), d.get("top_k")
    if not isinstance(fam, int) or isinstance(fam, bool):
        out.append(f"masterdata.edit.derivation_family {at}: family_size is missing (the number of candidate tokens "
                   "the derivation scored; the measuring lane rebuilds the multiple-testing family from it)")
    elif fam < 1:
        out.append(f"masterdata.edit.derivation_family {at}: family_size {fam} < 1")
    if sel not in SELECTION_METHODS:
        out.append(f"masterdata.edit.derivation_family {at}: selection_method {sel!r} is not one of "
                   f"{list(SELECTION_METHODS)}")
    elif sel == "top_k" and not isinstance(top, int):
        out.append(f"masterdata.edit.derivation_family {at}: selection_method top_k with no top_k")
    elif sel == "share_cutoff" and top is not None:
        out.append(f"masterdata.edit.derivation_family {at}: top_k {top!r} under selection_method share_cutoff")
    if isinstance(top, int) and isinstance(fam, int) and top > fam:
        out.append(f"masterdata.edit.derivation_family {at}: top_k {top} > family_size {fam} (cannot select more "
                   "tokens than were scored)")
    if snaps is not None and d.get("snapshot_id") not in snaps:
        out.append(f"masterdata.edit.derivation_snapshot {at}: snapshot_id {d.get('snapshot_id')!r} names no "
                   f"manifest under {_common.SNAPSHOTS_DIR}/")
    if script_state(d) == "mismatch":
        out.append(f"masterdata.edit.derivation_script {at}: {d.get('script')} hashes to "
                   f"{_common.sha256_file(resolve_script(d['script']))}, not script_sha256 {d.get('script_sha256')}")
    return out


def _review_problems(e: dict, at: str) -> list[str]:
    r = e.get("review")
    if not isinstance(r, dict):
        return []
    out = []
    audit = r.get("audit") if isinstance(r.get("audit"), dict) else {}
    method = audit.get("method")
    if not isinstance(method, str) or not method.startswith(REVIEW_METHOD_PREFIX):
        out.append(f"masterdata.edit.review_method {at}: audit.method {method!r}; a reviewed alias rests on a direct "
                   f"audit of model output against source text (`{REVIEW_METHOD_PREFIX}*`, CTO r2 ruling 2026-11-02)")
    n, k = audit.get("audited"), audit.get("correct")
    if isinstance(k, int) and k < REVIEW_MIN_CORRECT:
        out.append(f"masterdata.edit.review_underpowered {at}: {k} audited correct rows < {REVIEW_MIN_CORRECT} "
                   "(CTO r2 ruling 2026-11-02); hold it as a candidate for the master round")
    if isinstance(n, int) and isinstance(k, int):
        if k > n:
            out.append(f"masterdata.edit.review_arith {at}: audit.correct {k} > audit.audited {n}")
        else:
            ci = audit.get("ci95_wilson")
            lo, hi = wilson95(k, n)
            if not (isinstance(ci, list) and len(ci) == 2
                    and abs(ci[0] - lo) <= WILSON_TOLERANCE and abs(ci[1] - hi) <= WILSON_TOLERANCE):
                out.append(f"masterdata.edit.review_arith {at}: ci95_wilson {ci!r} is not the Wilson 95% interval of "
                           f"{k}/{n} = [{lo:.3f}, {hi:.3f}]")
    if r.get("reviewer") is None or r.get("reviewed_on") is None:
        out.append(f"masterdata.edit.review_pending {at}: reviewer/reviewed_on not recorded; a draft is appended only "
                   "after the human review is recorded")
    return out


def problems_of_lines(lines: list[Line], domain: str, where: str,
                      pins: list[tuple[str, int, str | None]] = (), *, snaps: set[str] | None = None,
                      masterset: dict[str, set[str]] | None = None) -> list[str]:
    out: list[str] = []
    prev = GENESIS
    expected = 1
    adds: dict[int, dict] = {}
    withdrawn: set[int] = set()
    refused_surfaces: dict[str, int] = {}  # folded counter-example surface -> the position whose review lists it
    for ln in lines:
        at = f"{where}:{ln.number}"
        e = ln.entry
        if e is None:
            out.append(f"masterdata.edit.non_canonical {at}: not a JSON object")
            prev = line_sha(ln.text)
            expected += 1
            continue
        if canonical(e) != ln.text:
            out.append(f"masterdata.edit.non_canonical {at}: the line is not its canonical rendering "
                       "(sort_keys, separators (',', ':'), ensure_ascii False); write lines only with "
                       "`edit_log append`")
        if e.get("op") not in OPS:
            out.append(f"masterdata.edit.unknown_op {at}: op {e.get('op')!r} is not one of {list(OPS)}")
        else:
            out += [p.replace(f"masterdata.edit.schema {where}", f"masterdata.edit.schema {at}", 1)
                    for p in _common.schema_problems(e, "edit_log", where, "masterdata.edit.schema")]
        pos = e.get("position")
        if pos != expected:
            out.append(f"masterdata.edit.gap {at}: position {pos!r}, expected {expected} (positions are 1-based "
                       "and contiguous in file order)")
        if e.get("prev_sha256") != prev:
            out.append(f"masterdata.edit.chain_broken {at}: prev_sha256 {e.get('prev_sha256')!r} but the "
                       f"previous line hashes to {prev}" + (" (the genesis value is 64 zeros)" if expected == 1 else ""))
        if REFUSED_SEAT_TYPE in _seat_types(e):
            out.append(f"masterdata.edit.person_refused {at}: seat_type {REFUSED_SEAT_TYPE} — a person is never a "
                       "master")
        scope = e.get("scope") if isinstance(e.get("scope"), dict) else {}
        if scope.get("domain") not in (None, domain):
            out.append(f"masterdata.edit.domain {at}: scope.domain {scope.get('domain')!r} in the log of "
                       f"{domain!r}")
        target = e.get("target") if isinstance(e.get("target"), dict) else {}
        if e.get("op") == "stoplist.add":
            out += _derivation_problems(e, at, snaps)
        if e.get("op") == "alias.add":
            out += _review_problems(e, at)
            review = e.get("review") if isinstance(e.get("review"), dict) else {}
            ce = review.get("counter_examples") if isinstance(review.get("counter_examples"), dict) else {}
            for s in ce.get("surfaces") or ():
                if isinstance(s, str):
                    refused_surfaces.setdefault(_fold(s), pos if isinstance(pos, int) else -1)
            surface = target.get("surface")
            if isinstance(surface, str):
                key = _fold(surface)
                if key in refused_surfaces:
                    out.append(f"masterdata.edit.alias_collision {at}: surface {surface!r} is a counter-example "
                               f"recorded by the review at p{refused_surfaces[key]} (it folded to the wrong master)")
                others = sorted((masterset or {}).get(key, set()) - {target.get("master_id")})
                if others:
                    out.append(f"masterdata.edit.alias_collision {at}: surface {surface!r} is already an alias of "
                               f"{len(others)} other master(s) in the supplied master set: "
                               f"{', '.join(others[:5])}{' ...' if len(others) > 5 else ''}")
        if e.get("op") == "stoplist.add":
            name, surface = target.get("master_name"), target.get("surface")
            if isinstance(name, str) and isinstance(surface, str) and _fold(name) == _fold(surface):
                out.append(f"masterdata.edit.actual_name {at}: surface {surface!r} is the master's actual name "
                           f"{name!r}; a stoplist entry's sole basis is a generic term (ADR section 4.3)")
            if isinstance(pos, int):
                adds[pos] = e
        if e.get("op") == "stoplist.withdraw":
            ref = (e.get("references") or {}).get("position") if isinstance(e.get("references"), dict) else None
            if not isinstance(ref, int) or ref not in adds or ref in withdrawn or (isinstance(pos, int)
                                                                                   and ref >= pos):
                out.append(f"masterdata.edit.bad_reference {at}: withdraws position {ref!r}, which is not an "
                           "earlier stoplist.add still standing")
            else:
                withdrawn.add(ref)
        prev = line_sha(ln.text)
        expected += 1
    by_pos = heads(lines)
    for name, pos, pinned in pins:
        have = by_pos.get(pos)
        if have is None:
            out.append(f"masterdata.edit.prefix_rewritten {where}: snapshot pointer {name} names "
                       f"edit_log_position {pos}, but the log has {len(lines)} lines (truncated)")
        elif pinned is not None and have != pinned:
            out.append(f"masterdata.edit.prefix_rewritten {where}: snapshot pointer {name} was sealed over head "
                       f"{pinned} at position {pos}, and the log's head there is now {have}")
    return out


def problems(domain_dir: Path | str, root: Path | str | None = None,
             masterset: dict[str, set[str]] | None = None) -> list[str]:
    """Every edit-log problem of one domain directory (none when the log is absent or empty)."""
    domain_dir = Path(domain_dir)
    path = log_path(domain_dir)
    if not path.is_file():
        return []
    where = _common.rel(path, Path(root)) if root is not None else str(path)
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        return [f"masterdata.edit.non_canonical {where}: the file does not end with a newline (a torn append)"]
    return problems_of_lines(read_lines(path), domain_dir.name, where, snapshot_pins(domain_dir),
                             snaps=snapshot_ids(domain_dir), masterset=masterset)


def chained(lines: list[Line], entry: dict) -> Line:
    """The line `append` would write for `entry` after `lines` (format, position and prev_sha256 filled)."""
    new = {**entry, "format": entry_format(entry), "position": len(lines) + 1,
           "prev_sha256": line_sha(lines[-1].text) if lines else GENESIS}
    text = canonical(new)
    return Line(len(lines) + 1, text, json.loads(text))


def draft_problems(domain_dir: Path | str, drafts: list[dict],
                   masterset: dict[str, set[str]] | None = None) -> list[tuple[dict, list[str]]]:
    """(draft, its problems) for each draft checked as if appended in order after the log. Writes nothing.
    Each draft's problems are only those its own line adds."""
    domain_dir = Path(domain_dir)
    lines = read_lines(log_path(domain_dir))
    pins, snaps = snapshot_pins(domain_dir), snapshot_ids(domain_dir)
    where = str(log_path(domain_dir))
    base = set(problems_of_lines(lines, domain_dir.name, where, pins, snaps=snaps, masterset=masterset))
    out = []
    for d in drafts:
        refused = [k for k in ("format", "position", "prev_sha256") if k in d]
        new = chained(lines, {k: v for k, v in d.items() if k not in refused})
        found = [p for p in problems_of_lines(lines + [new], domain_dir.name, where, pins, snaps=snaps,
                                              masterset=masterset) if p not in base]
        found += [f"masterdata.edit.schema draft: {k!r} is written by the append tool, never by the caller"
                  for k in refused]
        out.append((d, found))
        base |= set(found)
        lines = lines + [new]
    return out


def masterset_for(paths, surfaces) -> dict[str, set[str]] | None:
    return load_masterset(paths, {_fold(s) for s in surfaces if isinstance(s, str)}) if paths else None


def summary(domain_dir: Path | str) -> str:
    lines = read_lines(log_path(domain_dir))
    h = line_sha(lines[-1].text)[:12] if lines else "none"
    return f"{Path(domain_dir).name} {len(lines)} entries, head {h}"


# -- append --------------------------------------------------------------------------------------------------------

def append(domain_dir: Path | str, entry: dict,
           masterset: dict[str, set[str]] | None = None) -> tuple[int, str]:
    """Chain `entry` onto the log (atomically) and return (position, head). Refuses — writes nothing — when the
    log already has problems or the new line would add one. The caller supplies the content fields only;
    `format`, `position` and `prev_sha256` are this function's."""
    domain_dir = Path(domain_dir)
    path = log_path(domain_dir)
    before = problems(domain_dir, masterset=masterset)
    if before:
        raise ValueError("REFUSED: the log already has problems:\n  " + "\n  ".join(before))
    lines = read_lines(path)
    for k in ("format", "position", "prev_sha256"):
        if k in entry:
            raise ValueError(f"REFUSED: {k!r} is written by the append tool, never by the caller")
    new_line = chained(lines, entry)
    new, text = new_line.entry, new_line.text
    found = problems_of_lines(lines + [new_line], domain_dir.name, str(path), snapshot_pins(domain_dir),
                              snaps=snapshot_ids(domain_dir), masterset=masterset)
    if found:
        raise ValueError("REFUSED: the entry would add problems:\n  " + "\n  ".join(found))
    path.parent.mkdir(parents=True, exist_ok=True)
    body = (path.read_bytes() if path.is_file() else b"") + (text + "\n").encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".edit-log.", suffix=".tmp")
    with os.fdopen(fd, "wb") as fh:
        fh.write(body)
    os.replace(tmp, path)
    return new["position"], line_sha(text)


# -- derived status ------------------------------------------------------------------------------------------------

def current_position(domain_dir: Path) -> int | None:
    """The edit_log_position of the snapshot CURRENT names, or None while CURRENT is unset/unreadable."""
    cur = domain_dir / _common.CURRENT_FILE
    if not cur.is_file():
        return None
    try:
        doc = _common.load(cur)
        manifest = _common.load(domain_dir / doc["manifest"])
        return int(manifest.get("edit_log_position", 0))
    except (ValueError, KeyError, OSError, TypeError):
        return None


def derived_status(domain_dir: Path | str, *, of_record_at: int | None = None) -> dict[int, tuple[str, dict | None]]:
    """position -> (status, withdrawing entry or None) for every stoplist.add and alias.add (an alias.add is never
    withdrawn by a stoplist.withdraw; it is of-record or candidate by position). `of_record_at` overrides the
    position read from CURRENT (used to show what a receipt WOULD make of record)."""
    domain_dir = Path(domain_dir)
    es = entries(domain_dir)
    cut = of_record_at if of_record_at is not None else current_position(domain_dir)
    withdrawn = {(e.get("references") or {}).get("position"): e for e in es if e.get("op") == "stoplist.withdraw"}
    out: dict[int, tuple[str, dict | None]] = {}
    for e in es:
        if e.get("op") not in ("stoplist.add", "alias.add"):
            continue
        p = e["position"]
        if p in withdrawn:
            out[p] = ("withdrawn", withdrawn[p])
        elif cut is not None and p <= cut:
            out[p] = ("of-record", None)
        else:
            out[p] = ("candidate", None)
    return out


def included_adds(domain_dir: Path | str, position: int) -> list[dict]:
    """The stoplist.add entries a snapshot at `position` includes: at or below it, not withdrawn at or below it."""
    es = [e for e in entries(domain_dir) if isinstance(e.get("position"), int) and e["position"] <= position]
    gone = {(e.get("references") or {}).get("position") for e in es if e.get("op") == "stoplist.withdraw"}
    return [e for e in es if e.get("op") == "stoplist.add" and e["position"] not in gone]


def _derivation_text(d: dict) -> str:
    sel = d.get("selection_method")
    return (f"derivation={d.get('method')} token={d.get('token')} k/n={d.get('masters_with_token')}/"
            f"{d.get('masters_total')} share={d.get('share')} threshold={d.get('threshold')} selection={sel}"
            f"{(' top_k=' + str(d.get('top_k'))) if sel == 'top_k' else ''} family_size={d.get('family_size')} "
            f"snapshot={str(d.get('snapshot_id'))[:12]} script={script_state(d)}")


def _review_text(r: dict) -> str:
    a = r.get("audit") or {}
    ci = a.get("ci95_wilson") or [None, None]
    return (f"review={r.get('reviewer') or 'PENDING'} audit={a.get('correct')}/{a.get('audited')} "
            f"method={a.get('method')} docs={a.get('documents')} ci95=[{ci[0]},{ci[1]}]"
            f"{(' stratum=' + r['stratum']) if r.get('stratum') else ''}"
            f"{' underpowered' if r.get('underpowered') else ''}")


def discovery_lines(domain_dir: Path | str) -> list[str]:
    """Each entry's discovery_set.doc_ids: the documents its evaluation excludes from the forward window and every
    holdout for the same predicate (CONSUMER-MEMO-BC, VP DS #5)."""
    out = []
    for e in entries(domain_dir):
        t, d = e.get("target") or {}, e.get("discovery_set")
        head = f"p{e.get('position')} {e.get('op')} {t.get('surface') or ''}".rstrip()
        if isinstance(d, dict):
            ids = d.get("doc_ids") or []
            out.append(f"{head} discovery={d.get('key')} ({len(ids)} docs): {','.join(ids)}")
        elif isinstance(e.get("derivation"), dict):
            out.append(f"{head} discovery=none (derived from the master list at snapshot "
                       f"{str(e['derivation'].get('snapshot_id'))[:12]}; no documents to exclude)")
        else:
            out.append(f"{head} discovery=none")
    return out


def status_lines(domain_dir: Path | str, receipt: dict | None = None) -> list[str]:
    domain_dir = Path(domain_dir)
    from . import promotion  # local: promotion imports this module
    floor = {}
    of_record_at = None
    if receipt is not None:
        floor = {r.get("candidate"): r for r in receipt.get("floor") or () if isinstance(r, dict)}
        snap = domain_dir / _common.SNAPSHOTS_DIR / f"{receipt.get('snapshot_id')}{_common.MANIFEST_SUFFIX}"
        if receipt.get("outcome") == "promoted" and snap.is_file():
            of_record_at = int(_common.load(snap).get("edit_log_position", 0))
    status = derived_status(domain_dir, of_record_at=of_record_at)
    out = []
    for e in entries(domain_dir):
        t, s, d = e.get("target") or {}, e.get("scope") or {}, e.get("discovery_set") or {}
        if e.get("op") == "alias.add":
            st, _ = status[e["position"]]
            line = (f"{st} {e['op']} {t.get('surface')} -> {t.get('master_id')} kind={t.get('kind')} "
                    f"scope={s.get('domain')} ruling={e.get('ruling')}")
            if isinstance(e.get("review"), dict):
                line += " " + _review_text(e["review"])
            if d:
                line += f" discovery={d.get('key')} ({len(d.get('doc_ids') or ())} docs)"
            out.append(f"p{e['position']} {line}")
            continue
        if e.get("op") == "stoplist.add":
            st, w = status[e["position"]]
            derived = isinstance(e.get("derivation"), dict)
            line = (f"{st}{' derived' if derived else ''} {e['op']} {t.get('surface')} scope={s.get('domain')}"
                    f"{('/' + ','.join(s['genres'])) if s.get('genres') else ''} ruling={e.get('ruling')} "
                    + (_derivation_text(e["derivation"]) if derived
                       else f"discovery={d.get('key')} ({len(d.get('doc_ids') or ())} docs)"))
            if w is not None:
                ref = w.get("references") or {}
                line += (f" withdrawn ({ref.get('reason')}) at p{w.get('position')} "
                         f"readout={(ref.get('readout_sha256') or 'none')[:12]}")
            if receipt is not None:
                row = floor.get(t.get("surface"))
                if row is None:
                    line += " floor=none"
                else:
                    line += " " + promotion.floor_eligibility(row)
            out.append(f"p{e['position']} {line}")
        else:
            out.append(f"p{e['position']} record {e.get('op')} {t.get('surface') or ''}".rstrip()
                       + (f" -> p{(e.get('references') or {}).get('position')}"
                          f" ({(e.get('references') or {}).get('reason')})" if e.get("op") == "stoplist.withdraw"
                          else ""))
    return out


# -- CLI -----------------------------------------------------------------------------------------------------------

def _usage() -> int:
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        return _usage()
    verb, domain_dir = argv[0], Path(argv[1])
    argv = list(argv)
    mastersets = []
    while "--masterset" in argv:
        i = argv.index("--masterset"); mastersets.append(argv[i + 1]); del argv[i:i + 2]
    drafts_path = None
    if "--drafts" in argv:
        i = argv.index("--drafts"); drafts_path = argv[i + 1]; del argv[i:i + 2]
    discovery = "--discovery" in argv
    if discovery:
        argv.remove("--discovery")
    if verb == "check" and len(argv) == 2 and drafts_path is not None:
        # a drafts line is the entry body, or a wrapper carrying it under "draft" (with its evidence beside it)
        drafts = [(lambda o: o["draft"] if isinstance(o.get("draft"), dict) else o)(json.loads(x))
                  for x in Path(drafts_path).read_text(encoding="utf-8").splitlines() if x.strip()]
        ms = masterset_for(mastersets, [(e.get("target") or {}).get("surface") for e in entries(domain_dir) + drafts])
        results = draft_problems(domain_dir, drafts, ms)
        total = 0
        for i, (d, found) in enumerate(results, start=1):
            t = d.get("target") or {}
            print(f"draft {i} {d.get('op')} {t.get('surface')}: {len(found)} problems")
            for line in found:
                print(f"  {line}")
            total += len(found)
        print(f"edit_log: {summary(domain_dir)}; {len(results)} drafts checked as appended in order, "
              f"{total} problems")
        return 1 if total else 0
    if verb == "check" and len(argv) == 2:
        ms = masterset_for(mastersets, [(e.get("target") or {}).get("surface") for e in entries(domain_dir)])
        found = problems(domain_dir, masterset=ms)
        for line in found:
            print(line)
        print(f"edit_log: {summary(domain_dir)}, {len(found)} problems")
        return 1 if found else 0
    if verb == "append" and len(argv) == 3:
        text = sys.stdin.read() if argv[2] == "-" else Path(argv[2]).read_text(encoding="utf-8")
        try:
            entry = json.loads(text)
            ms = masterset_for(mastersets, [(e.get("target") or {}).get("surface")
                                            for e in entries(domain_dir) + [entry]])
            pos, h = append(domain_dir, entry, ms)
        except ValueError as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"appended p{pos} head {h}")
        return 0
    if verb == "head" and len(argv) == 4 and argv[2] == "--position":
        h = head(domain_dir, int(argv[3]))
        if h is None:
            print(f"no head at position {argv[3]} ({summary(domain_dir)})", file=sys.stderr)
            return 1
        print(h)
        return 0
    if verb == "status" and discovery and len(argv) == 2:
        for line in discovery_lines(domain_dir):
            print(line)
        return 0
    if verb == "status" and len(argv) in (2, 4) and (len(argv) == 2 or argv[2] == "--receipt"):
        receipt = _common.load(argv[3]) if len(argv) == 4 else None
        for line in status_lines(domain_dir, receipt):
            print(line)
        return 0
    return _usage()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
