"""Linguistic-phenomena tags of the lorem bed's passages (FLEET-ADR-109 decision 4; CTO-20261109-lc-b150 (3)).

    python3 -m scripts.v63.phenomena_tags build      # writes references/beds/lorem/phenomena-tags.json
    python3 -m scripts.v63.phenomena_tags check      # reproduces it (non-zero on a difference)
    python3 -m scripts.v63.phenomena_tags report     # the coverage table (markdown, stdout)

THE RULE (the ADR's one tagging rule): a passage is tagged with the phenomena its TEXT contains - every one - from
`references/common/linguistic-phenomena-v1.yaml`, and never with an expected outcome. The tags live in the bed's metadata,
never in passage text: this file, which `bed_manifest build` carries into `manifest.json` under `phenomena` (what the
harness reads).

INPUTS (both committed; the output is GENERATED from them and nothing else):
  * `references/beds/lorem/receipts/phenomena-draft-v1.json`   the DRAFT: one detector per phenomenon over each
    passage's text (spaCy en_core_web_sm + the pack's generic lists + WordNet lemmas), frozen as a receipt with its
    versions; written by docs/sprints/sprint-lorem-phenomena-20261109/artifacts/draft_phenomena.py;
  * `references/beds/lorem/phenomena-review.yaml`              the hand REVIEW: per phenomenon what the sample review
    found, and per passage `add` / `remove` overrides, each with its reason.
A phenomenon id the dictionary does not declare, an override on a passage the draft does not hold, or a removal of a tag
the draft does not carry is REFUSED, so the review cannot drift from the draft it reviews.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
BED = REPO / "references/beds/lorem"
DICT = REPO / "references/common/linguistic-phenomena-v1.yaml"
DRAFT = BED / "receipts/phenomena-draft-v1.json"
REVIEW = BED / "phenomena-review.yaml"
OUT = BED / "phenomena-tags.json"


class PhenomenaError(ValueError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rel(path: Path) -> str:
    return str(path.relative_to(REPO))


def known() -> list[str]:
    return [p["id"] for p in yaml.safe_load(DICT.read_text(encoding="utf-8"))["phenomena"]]


def roster_without_text(tagged: set[str] = frozenset()) -> list[str]:
    """Roster passages with no text in this repo (the receipt roster's), so no tags: listed, never guessed."""
    tags = yaml.safe_load((BED / "scenario-tags.yaml").read_text(encoding="utf-8"))
    out: set[str] = set()
    for roster in tags.get("adopted_passages") or ():
        corpus = (REPO / roster).parent / "corpus"
        for p in json.loads((REPO / roster).read_text(encoding="utf-8"))["passages"]:
            if not (corpus / f"{p['passage']}.txt").is_file():
                out.add(p["passage"])
    receipt = BED / "receipts/passage-manifest-lorem-v1.json"
    if receipt.is_file():
        out |= {p["passage"] for p in json.loads(receipt.read_text(encoding="utf-8"))["passages"]}
    return sorted(out - set(tagged))


def build() -> dict:
    ids = known()
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    review = yaml.safe_load(REVIEW.read_text(encoding="utf-8")) or {}
    if draft.get("dictionary", {}).get("sha256") != _sha(DICT):
        raise PhenomenaError("the draft was taken against another dictionary; re-take it (draft_phenomena.py)")
    passages = {pid: sorted(tags, key=ids.index) for pid, tags in draft["passages"].items()}
    for pid, tags in passages.items():
        bad = set(tags) - set(ids)
        if bad:
            raise PhenomenaError(f"draft: {pid} carries undeclared phenomena {sorted(bad)}")
    for ph in (review.get("reviewed") or {}):
        if ph not in ids:
            raise PhenomenaError(f"review: `reviewed` names {ph!r}, not a declared phenomenon")
    for pid, o in sorted((review.get("overrides") or {}).items()):
        if pid not in passages:
            raise PhenomenaError(f"review: override on {pid}, which the draft does not hold")
        if not (o or {}).get("why"):
            raise PhenomenaError(f"review: override on {pid} gives no `why`")
        for ph in (o.get("remove") or ()):
            if ph not in passages[pid]:
                raise PhenomenaError(f"review: {pid} removes {ph!r}, which the draft does not carry")
        for ph in (o.get("add") or ()):
            if ph not in ids:
                raise PhenomenaError(f"review: {pid} adds {ph!r}, not a declared phenomenon")
        tags = (set(passages[pid]) - set(o.get("remove") or ())) | set(o.get("add") or ())
        passages[pid] = sorted(tags, key=ids.index)
    coverage = {ph: sum(1 for t in passages.values() if ph in t) for ph in ids}
    return {
        "artifact": "lorem_phenomena_tags", "format": 1, "generator": "python3 -m scripts.v63.phenomena_tags build",
        "rule": "a passage lists every phenomenon its TEXT contains; a tag describes the text, never an expected outcome "
                "(FLEET-ADR-109 decision 4)",
        "dictionary": {"path": _rel(DICT), "sha256": _sha(DICT)},
        "draft": {"path": _rel(DRAFT), "sha256": _sha(DRAFT), "spacy": draft.get("spacy"), "model": draft.get("model")},
        "review": {"path": _rel(REVIEW), "sha256": _sha(REVIEW),
                   "overrides": len(review.get("overrides") or {})},
        "passages": dict(sorted(passages.items())),
        "untagged_no_text": roster_without_text(set(passages)),
        "coverage": coverage,
        "phenomena_without_passage": [ph for ph in ids if not coverage[ph]],
    }


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def load(path: Path = OUT) -> dict | None:
    """The tags file as `bed_manifest` carries it, or None when the bed has none."""
    if not path.is_file():
        return None
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {"path": _rel(path), "sha256": _sha(path), "dictionary": doc["dictionary"], "passages": doc["passages"],
            "untagged_no_text": doc["untagged_no_text"], "coverage": doc["coverage"],
            "phenomena_without_passage": doc["phenomena_without_passage"]}


def report(doc: dict) -> str:
    review = (yaml.safe_load(REVIEW.read_text(encoding="utf-8")) or {}).get("reviewed") or {}
    groups = {p["id"]: p["group"] for p in yaml.safe_load(DICT.read_text(encoding="utf-8"))["phenomena"]}
    n = len(doc["passages"])
    lines = [f"Passages tagged: {n} (with text). Roster passages with no text here, untagged: "
             f"{len(doc['untagged_no_text'])}.", "",
             "| Phenomenon | Group | Passages | Share | Review |", "|---|---|---|---|---|"]
    for ph, c in doc["coverage"].items():
        r = review.get(ph) or {}
        lines.append(f"| `{ph}` | {groups[ph]} | {c} | {100 * c / n:.1f}% | {r.get('verdict', '')} |")
    lines += ["", "Phenomena with no passage: " + (", ".join(f"`{p}`" for p in doc["phenomena_without_passage"])
                                                  or "none") + "."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("build", "check", "report"))
    a = ap.parse_args(argv)
    doc = build()
    if a.cmd == "build":
        OUT.write_text(dumps(doc), encoding="utf-8")
        print(f"wrote {_rel(OUT)}: {len(doc['passages'])} passages, "
              f"{sum(1 for c in doc['coverage'].values() if c)}/{len(doc['coverage'])} phenomena with a passage")
        return 0
    if a.cmd == "check":
        ok = OUT.is_file() and OUT.read_text(encoding="utf-8") == dumps(doc)
        print("OK" if ok else f"STALE {_rel(OUT)}")
        return 0 if ok else 1
    sys.stdout.write(report(doc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
