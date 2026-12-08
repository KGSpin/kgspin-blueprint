"""Promotion receipts and the CURRENT pointer, format 2 (FLEET-ADR-108 sections 5, 7; CTO R56, R83, R95 D8, R97).

    python3 -m scripts.masterdata.promotion bound <k> <n> <m> [--alpha 0.05]   the exact one-sided upper bound
    python3 -m scripts.masterdata.promotion min-n <m> [--alpha 0.05] [--threshold 0.10]

A receipt (`<domain>/receipts/<receipt_id>.json`) is the interface's PromotionReceipt copied verbatim by the adapter's
`masterdata promote`. CURRENT (`<domain>/CURRENT`, masterdata-current/2) names its receipt, and every value in it is
derived from that receipt (see `render_current`). Both are written by `promote` only (R56).

RECEIPT CHECKS (every file under receipts/; keys masterdata.receipt.*):

  schema              the file does not validate against masterdata-promotion-receipt.schema.json
  name                the file name is not `<receipt_id>.json`
  domain              the receipt names another domain than its directory
  id_mismatch         receipt_id is not the id its fields hash to (recomputed as a CHECK; the interface's
                      `promotion_receipt_id` is the rule)
  floor_inconsistent  a floor row's confidence is not 1 - alpha/m, or its verdict disagrees with bound <= threshold
  bound_mismatch      a floor row's upper_bound is not the Clopper-Pearson one-sided bound of (k, n) at its
                      confidence — the checker computes it itself and never reads a fixed n (Design note D)

CURRENT CHECKS (keys masterdata.current.*, mirrored at compile as compile.master_data.current_*):

  schema_retired      CURRENT is format /1 (retired: no /1 instance ever existed)
  schema              CURRENT does not validate against masterdata-current-v2.schema.json
  dangling            CURRENT names a manifest that is absent or is another snapshot
  no_receipt          the receipt file is absent, or set_by/receipt_id names none
  receipt_mismatch    the receipt names another snapshot or domain, its sha differs, it is a refused receipt, or
                      its rule_version / round_master_version disagree with the manifest
  not_from_receipt    CURRENT's bytes are not the canonical rendering from its receipt (R56: no hand-seeding)
  parent_mismatch     the receipt's parent is not the previous CURRENT's snapshot (null for the first promotion,
                      and then no other promoted receipt may exist)
  discovery_overlap   the receipt's measurement documents intersect an included edit-log entry's discovery set
  floor_unmet         an included curated entry has no floor row with an exact bound <= 0.10 at 1 - 0.05/m and
                      m recorded
  approval_missing    a promoted receipt without approver words and session id
  promotion_blocked / unknown_stoplist   (format 1's checks, unchanged)

WHAT THESE CHECKS ESTABLISH: internal consistency, not authenticity. A receipt that hashes, binds and bounds
correctly could still have been typed by hand. Authenticity rests on two facts outside this code: `promote` is
the only writer, and the CTO commits the bytes it wrote.

DOMAIN-GENERIC (CTO R57): no domain, source, alias or seat type is named here.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
import sys
from pathlib import Path

from . import _common, edit_log

CURRENT_SCHEMA_V1 = "kgspin.blueprint.masterdata-current/1"
CURRENT_SCHEMA_V2 = "kgspin.blueprint.masterdata-current/2"
#: ADR section 5: the per-entry fire-rate bound, the familywise level, the method.
THRESHOLD = 0.10
FAMILYWISE_ALPHA = 0.05
METHOD = "clopper_pearson_one_sided"
#: A recorded bound may be rounded; a disagreement beyond this is a misstatement.
BOUND_TOLERANCE = 5e-4
_RECEIPT_NAME = re.compile(r"^(?P<id>[0-9a-f]{64})\.json$")
_RECEIPT_DEFAULTS = {"format_version": 1}


# -- the exact interval ---------------------------------------------------------------------------------------------

def _binom_cdf(k: int, n: int, p: float) -> float:
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 1.0 if k >= n else 0.0
    lq, lp = math.log1p(-p), math.log(p)
    return min(1.0, sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                                 + i * lp + (n - i) * lq) for i in range(0, k + 1)))


def clopper_pearson_upper(k: int, n: int, confidence: float) -> float:
    """The exact one-sided upper bound on a binomial rate: the p at which P(X <= k | n, p) = 1 - confidence.
    k = n (or n = 0) gives 1. For k = 0 it is 1 - (1 - confidence)^(1/n)."""
    if not (0 <= k <= n):
        raise ValueError(f"need 0 <= k <= n, got k={k}, n={n}")
    if n == 0 or k == n:
        return 1.0
    target = 1.0 - confidence
    if k == 0:
        return 1.0 - target ** (1.0 / n)
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if _binom_cdf(k, n, mid) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def confidence_for(m: int, alpha: float = FAMILYWISE_ALPHA) -> float:
    """The per-candidate confidence under Bonferroni over a queue of m: 1 - alpha/m."""
    return 1.0 - alpha / m


def min_firing_documents(m: int, alpha: float = FAMILYWISE_ALPHA, threshold: float = THRESHOLD) -> int:
    """The least n at which zero confirmed contexts clears the floor: the smallest n with
    (1 - threshold)^n <= alpha/m. m = 1 gives 29; m = 3 gives 39 (CTO R83). Computed, never typed."""
    n = math.ceil(math.log(alpha / m) / math.log(1.0 - threshold))
    while (1.0 - threshold) ** n > alpha / m:
        n += 1
    while n > 1 and (1.0 - threshold) ** (n - 1) <= alpha / m:
        n -= 1
    return n


def row_bound(row: dict) -> float:
    return clopper_pearson_upper(int(row["confirmed_contexts"]), int(row["fired_documents"]),
                                 float(row["per_candidate_confidence"]))


def floor_eligibility(row: dict) -> str:
    """`ub=<x> <= 0.10 at m=<m>, n=<n>` when a row clears the floor on the checker's own bound, else `ineligible …`."""
    try:
        ub = clopper_pearson_upper(int(row["confirmed_contexts"]), int(row["fired_documents"]),
                                   confidence_for(int(row["m"]), float(row.get("familywise_alpha", FAMILYWISE_ALPHA))))
    except (KeyError, TypeError, ValueError) as exc:
        return f"ineligible (unreadable floor row: {exc})"
    head = "eligible" if ub <= THRESHOLD else "ineligible"
    rel = "≤" if ub <= THRESHOLD else ">"
    return (f"{head} ub={ub:.4f} {rel} {THRESHOLD:.2f} at m={row['m']}, n={row['fired_documents']}, "
            f"k={row['confirmed_contexts']}")


# -- the receipt id -------------------------------------------------------------------------------------------------

def _drop_none(value):
    if isinstance(value, dict):
        return {k: _drop_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_drop_none(v) for v in value]
    return value


def receipt_id(receipt: dict) -> str:
    """The id a receipt's fields hash to (the interface's `promotion_receipt_id`, recomputed as a CHECK):
    defaults filled, None fields dropped, receipt_id dropped, canonical JSON."""
    data = {**_RECEIPT_DEFAULTS, **copy.deepcopy(receipt)}
    data.pop("receipt_id", None)
    return hashlib.sha256(json.dumps(_drop_none(data), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def receipt_problems(path: Path, domain: str, root: Path | None = None) -> list[str]:
    where = _common.rel(path, root) if root is not None else str(path)
    m = _RECEIPT_NAME.match(path.name)
    if not m:
        return [f"masterdata.layout {where}: receipts/ holds <receipt_id>.json"]
    try:
        doc = _common.load(path)
    except ValueError as exc:
        return [f"masterdata.receipt.schema {where}: not JSON ({exc})"]
    out = _common.schema_problems(doc, "receipt", where, "masterdata.receipt.schema")
    if out or not isinstance(doc, dict):
        return out
    if doc["receipt_id"] != m.group("id"):
        out.append(f"masterdata.receipt.name {where}: receipt_id is {doc['receipt_id']}")
    if doc["domain"] != domain:
        out.append(f"masterdata.receipt.domain {where}: names domain {doc['domain']!r}")
    if doc["receipt_id"] != receipt_id(doc):
        out.append(f"masterdata.receipt.id_mismatch {where}: receipt_id {doc['receipt_id']} but its fields hash to "
                   f"{receipt_id(doc)}")
    for row in doc["floor"]:
        cand = row["candidate"]
        want_conf = confidence_for(row["m"], row["familywise_alpha"])
        if abs(row["per_candidate_confidence"] - want_conf) > 1e-9:
            out.append(f"masterdata.receipt.floor_inconsistent {where}: candidate {cand!r} records confidence "
                       f"{row['per_candidate_confidence']} at m={row['m']}, alpha={row['familywise_alpha']}; "
                       f"Bonferroni gives 1 - alpha/m = {want_conf:.6f}")
        if row["confirmed_contexts"] > row["fired_documents"]:
            out.append(f"masterdata.receipt.floor_inconsistent {where}: candidate {cand!r} has k > n")
            continue
        ub = row_bound(row)
        if abs(ub - row["upper_bound"]) > BOUND_TOLERANCE:
            out.append(f"masterdata.receipt.bound_mismatch {where}: candidate {cand!r} records upper_bound "
                       f"{row['upper_bound']}, but the Clopper-Pearson one-sided bound of k={row['confirmed_contexts']}"
                       f", n={row['fired_documents']} at {row['per_candidate_confidence']:.6f} is {ub:.4f}")
        if (row["verdict"] == "pass") != (row["upper_bound"] <= row["threshold"]):
            out.append(f"masterdata.receipt.floor_inconsistent {where}: candidate {cand!r} verdict "
                       f"{row['verdict']!r} disagrees with upper_bound {row['upper_bound']} vs threshold "
                       f"{row['threshold']}")
    return out


def receipts(domain_dir: Path) -> dict[str, dict]:
    """receipt_id -> parsed receipt, for every readable receipt of a domain (unvalidated)."""
    base = domain_dir / _common.RECEIPTS_DIR
    out = {}
    for path in sorted(base.glob("*.json")) if base.is_dir() else ():
        try:
            doc = _common.load(path)
        except ValueError:
            continue
        if isinstance(doc, dict) and isinstance(doc.get("receipt_id"), str):
            out[path.stem] = doc
    return out



def chain_problem(receipt: dict, pointer: dict | None) -> str | None:
    """The interface's `check_promotion_chain(receipt, current)` rule, restated over plain dicts (blueprint takes no
    runtime dependency on kgspin-interface; tests/test_masterdata_interface_drift.py proves the two agree on every
    `PROMOTION_CHAIN_CASES` row). `pointer` is the CURRENT the promotion replaces ({domain, snapshot_id, receipt_id})
    or None on a domain's first promotion. Returns a refusal string or None."""
    parent, before = receipt.get("parent_snapshot"), receipt.get("current_before")
    if pointer is None:
        if parent is not None:
            return f"no current pointer exists, so a first promotion has parent null; the receipt names {parent}"
        if before is not None:
            return f"no current pointer exists, so current_before must be null; the receipt names {before}"
        return None
    if pointer.get("domain") != receipt.get("domain"):
        return f"the current pointer is domain {pointer.get('domain')!r}, the receipt {receipt.get('domain')!r}"
    if parent != pointer.get("snapshot_id"):
        return f"the receipt's parent_snapshot {parent} is not the current pointer's snapshot {pointer.get('snapshot_id')}"
    if before != pointer.get("snapshot_id"):
        return f"the receipt's current_before {before} is not the current pointer's snapshot {pointer.get('snapshot_id')}"
    return None


# -- CURRENT v2 -----------------------------------------------------------------------------------------------------

def render_current(receipt: dict, receipt_bytes: bytes) -> str:
    """The ONE rendering of a CURRENT pointer from the receipt that writes it (masterdata-current/2 `rendering`)."""
    rid = receipt["receipt_id"]
    doc = {
        "schema": CURRENT_SCHEMA_V2,
        "domain": receipt["domain"],
        "snapshot_id": receipt["snapshot_id"],
        "receipt_id": rid,
        "manifest": f"{_common.SNAPSHOTS_DIR}/{receipt['snapshot_id']}{_common.MANIFEST_SUFFIX}",
        "receipt": f"{_common.RECEIPTS_DIR}/{rid}.json",
        "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "set_by": rid,
        "date": str(((receipt.get("approval") or {}).get("recorded_at") or "0000-00-00"))[:10],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def current_problems(domain_dir: Path, blocked=None) -> list[tuple[str, str]]:
    """(key suffix, message) for every CURRENT refusal of a domain; [] when CURRENT is absent. `blocked(domain_dir,
    stoplist_hash)` is format 1's promotion-blocked check (validate.blocked_reason), passed in to avoid a cycle."""
    path = domain_dir / _common.CURRENT_FILE
    if not path.is_file():
        return []
    try:
        doc = _common.load(path)
    except ValueError as exc:
        return [("schema", f"CURRENT is not JSON ({exc})")]
    if isinstance(doc, dict) and doc.get("schema") == CURRENT_SCHEMA_V1:
        return [("schema_retired", f"CURRENT is format {CURRENT_SCHEMA_V1}, which is retired; a CURRENT is "
                                   f"{CURRENT_SCHEMA_V2} and names the receipt of the promotion that wrote it")]
    found = _common.schema_problems(doc, "current_v2", "CURRENT", "x")
    if found:
        return [("schema", "; ".join(f.split(" ", 1)[1] for f in found))]
    out: list[tuple[str, str]] = []
    if doc["domain"] != domain_dir.name:
        out.append(("domain", f"declares domain {doc['domain']!r}"))
    manifest_path = domain_dir / doc["manifest"]
    if not manifest_path.is_file():
        return out + [("dangling", f"names {doc['manifest']}, which does not exist")]
    manifest = _common.load(manifest_path)
    if manifest.get("snapshot_id") != doc["snapshot_id"]:
        out.append(("dangling", f"names snapshot {doc['snapshot_id']} but {doc['manifest']} is snapshot "
                                f"{manifest.get('snapshot_id')}"))
    receipt_path = domain_dir / doc["receipt"]
    if doc["set_by"] != doc["receipt_id"] or doc["receipt"] != f"{_common.RECEIPTS_DIR}/{doc['receipt_id']}.json":
        out.append(("no_receipt", f"set_by {doc['set_by']} / receipt {doc['receipt']} do not name receipt_id "
                                  f"{doc['receipt_id']}"))
    if not receipt_path.is_file():
        return out + [("no_receipt", f"names receipt {doc['receipt']}, which does not exist: a CURRENT without its "
                                     "receipt is a promotion without a record (R56)")]
    receipt_bytes = receipt_path.read_bytes()
    try:
        receipt = json.loads(receipt_bytes)
    except ValueError:
        return out + [("no_receipt", f"{doc['receipt']} is not JSON")]
    if hashlib.sha256(receipt_bytes).hexdigest() != doc["receipt_sha256"]:
        out.append(("receipt_mismatch", f"receipt_sha256 {doc['receipt_sha256']} but {doc['receipt']} is "
                                        f"{hashlib.sha256(receipt_bytes).hexdigest()}"))
    for field, want in (("receipt_id", doc["receipt_id"]), ("snapshot_id", doc["snapshot_id"]),
                        ("domain", domain_dir.name), ("rule_version", manifest.get("rule_version")),
                        ("round_master_version", doc["snapshot_id"])):
        if receipt.get(field) != want:
            out.append(("receipt_mismatch", f"the receipt's {field} is {receipt.get(field)!r}, expected {want!r}"))
    if receipt.get("outcome") != "promoted":
        out.append(("receipt_mismatch", f"names a receipt whose outcome is {receipt.get('outcome')!r}; only a "
                                        "promoted receipt moves CURRENT"))
    if path.read_text(encoding="utf-8") != render_current(receipt, receipt_bytes):
        out.append(("not_from_receipt", "the file is not the canonical rendering from its receipt "
                                        "(masterdata-current/2 `rendering`); CURRENT is written by `promote`, never "
                                        "by hand (R56)"))
    before = receipt.get("current_before")
    promoted = {rid: r for rid, r in receipts(domain_dir).items() if r.get("outcome") == "promoted"}
    previous = None
    if before is not None:
        backing = sorted((rid for rid, r in promoted.items() if rid != doc["receipt_id"] and r.get("snapshot_id") == before))
        if not backing:
            out.append(("parent_mismatch", f"the receipt's current_before {before} has no promoted receipt in "
                                           "receipts/: the previous CURRENT was never promoted"))
        previous = {"domain": domain_dir.name, "snapshot_id": before, "receipt_id": backing[-1] if backing else None}
    else:
        others = sorted(rid for rid in promoted if rid != doc["receipt_id"])
        if others:
            out.append(("parent_mismatch", f"the receipt records a first promotion (current_before null), but "
                                           f"promoted receipt(s) {others} already exist for this domain"))
    why = chain_problem(receipt, previous if before is not None else None)
    if why:
        out.append(("parent_mismatch", why))
    # the firewall and the floor, over the edit-log entries the snapshot includes
    position = int(manifest.get("edit_log_position") or 0)
    included = edit_log.included_adds(domain_dir, position) if position else []
    measured = set(receipt.get("measurement_doc_ids") or ())
    for e in included:
        clash = sorted(measured & set((e.get("discovery_set") or {}).get("doc_ids") or ()))
        if clash:
            out.append(("discovery_overlap", f"edit-log p{e['position']} ({(e.get('target') or {}).get('surface')}) "
                                             f"was discovered on {len(clash)} document(s) the receipt measures on "
                                             f"(first: {clash[0]}); ADR section 5 firewall"))
    rows = {r.get("candidate"): r for r in receipt.get("floor") or () if isinstance(r, dict)}
    for e in included:
        surface = (e.get("target") or {}).get("surface")
        row = rows.get(surface)
        why = None
        if row is None:
            why = "has no floor row"
        else:
            try:
                m = int(row["m"])
                alpha = float(row["familywise_alpha"])
                ub = clopper_pearson_upper(int(row["confirmed_contexts"]), int(row["fired_documents"]),
                                           confidence_for(m, FAMILYWISE_ALPHA))
            except (KeyError, TypeError, ValueError) as exc:
                why = f"has an unreadable floor row ({exc})"
            else:
                if m < len(rows):
                    why = f"records m={m} for a queue of {len(rows)} candidates"
                elif alpha > FAMILYWISE_ALPHA:
                    why = f"records familywise alpha {alpha} > {FAMILYWISE_ALPHA}"
                elif ub > THRESHOLD:
                    why = (f"has exact bound {ub:.4f} > {THRESHOLD} at 1 - {FAMILYWISE_ALPHA}/{m} "
                           f"(k={row['confirmed_contexts']}, n={row['fired_documents']}; at k=0 the floor needs "
                           f"n >= {min_firing_documents(m)})")
        if why:
            out.append(("floor_unmet", f"included entry p{e['position']} ({surface}) {why}"))
    if receipt.get("outcome") == "promoted":
        ap = receipt.get("approval") or {}
        if not str(ap.get("words") or "").strip() or not str(ap.get("session_id") or "").strip():
            out.append(("approval_missing", "the promoted receipt carries no approver words and session id "
                                            "(ADR section 7: the CEO's recorded word)"))
    if blocked is not None:
        reason = blocked(domain_dir, manifest.get("stoplist_hash"))
        if reason:
            out.append(reason)
    return out


def main(argv: list[str]) -> int:
    args = list(argv)
    alpha = FAMILYWISE_ALPHA
    if "--alpha" in args:
        i = args.index("--alpha"); alpha = float(args[i + 1]); del args[i:i + 2]
    threshold = THRESHOLD
    if "--threshold" in args:
        i = args.index("--threshold"); threshold = float(args[i + 1]); del args[i:i + 2]
    if args[:1] == ["bound"] and len(args) == 4:
        k, n, m = (int(x) for x in args[1:])
        ub = clopper_pearson_upper(k, n, confidence_for(m, alpha))
        print(f"k={k} n={n} m={m} confidence={confidence_for(m, alpha):.6f} upper_bound={ub:.4f} "
              f"{'<=' if ub <= threshold else '>'} {threshold}")
        return 0
    if args[:1] == ["min-n"] and len(args) == 2:
        m = int(args[1])
        print(f"m={m} alpha={alpha} threshold={threshold} min_distinct_firing_documents="
              f"{min_firing_documents(m, alpha, threshold)}")
        return 0
    print(__doc__.split("\n\n")[1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
