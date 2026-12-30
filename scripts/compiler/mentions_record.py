"""Schema v6.3.49's mentions record switch (EXPERIMENTAL) — the refusals both gates share.

  mentions_record          {enabled, labels}; ABSENT = off
      enabled              boolean (absent = false)
      labels               list of detector labels the record keeps; required, non-empty, when `enabled` is true

A kept label must be one the bundle's `ner_models.label_map` names. The list is data; no label is named here.

ONE READER FOR BOTH GATES: `Conformance` (validate) and `compile` (compile) ask `problems()`. The walk of the schema
already refuses an unknown key and a value of the wrong type.
"""

from __future__ import annotations

SLOT = "mentions_record"
RULING = "the mentions record switch and its kept labels (experimental, off by default)"

LABELS = "validator.mentions_record.labels"
REPEATED = "validator.mentions_record.repeated"
LABEL_UNKNOWN = "validator.mentions_record.label_unknown"


def mapped_labels(doc: dict) -> frozenset[str]:
    """The detector labels the bundle's `ner_models.label_map` names."""
    label_map = ((doc or {}).get("ner_models") or {}).get("label_map") or {}
    return frozenset(str(label) for label in label_map) if isinstance(label_map, dict) else frozenset()


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for the mentions record. Empty when the instance does not write it."""
    block = (doc or {}).get(SLOT)
    if not isinstance(block, dict):
        return []
    labels = block.get("labels")
    out: list[str] = []
    if block.get("enabled") is True and not labels:
        out.append(f"{LABELS} {SLOT}.labels is absent or empty and `enabled` is true; a record that is on names the "
                   "detector labels it keeps")
    if not isinstance(labels, list):
        return out
    seen: set[str] = set()
    for label in labels:
        if label in seen:
            out.append(f"{REPEATED} {SLOT}.labels names {label!r} twice")
        seen.add(label)
    named = mapped_labels(doc)
    unknown = sorted(str(label) for label in seen if label not in named)
    if unknown:
        out.append(f"{LABEL_UNKNOWN} {SLOT}.labels {unknown}: `ner_models.label_map` does not name them "
                   f"(it names {sorted(named)})")
    return out
