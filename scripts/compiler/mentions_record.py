"""Schema v6.3.49's mentions record switch (EXPERIMENTAL) — the refusals both gates share.

  mentions_record          {enabled, labels}; ABSENT = off
      enabled              boolean (absent = false)
      labels               list of detector labels the record keeps; required, non-empty, when `enabled` is true

A kept label must be one a declared NER model emits: the `labels` of the bundle's `ner_models.models` entries in the
model registry (`references/ner_models.yaml`). The list is data; no label is named here.

ONE READER FOR BOTH GATES: `Conformance` (validate) and `compile` (compile) ask `problems()`. The walk of the schema
already refuses an unknown key and a value of the wrong type.
"""

from __future__ import annotations

from pathlib import Path

from . import ner_models as ner_models_mod

SLOT = "mentions_record"
RULING = "the mentions record switch and its kept labels (experimental, off by default)"

LABELS = "validator.mentions_record.labels"
REPEATED = "validator.mentions_record.repeated"
LABEL_UNKNOWN = "validator.mentions_record.label_unknown"


def declared_model_labels(doc: dict, *, registry_path: Path | str = ner_models_mod.REGISTRY) -> frozenset[str]:
    """The labels the bundle's declared NER models emit, read from the model registry."""
    registry = ner_models_mod.entries(registry_path)
    models = ((doc or {}).get("ner_models") or {}).get("models") or []
    out: set[str] = set()
    for model in models:
        if isinstance(model, dict):
            entry = registry.get((str(model.get("name")), str(model.get("version")))) or {}
            out.update(str(label) for label in entry.get("labels") or ())
    return frozenset(out)


def problems(doc: dict, *, registry_path: Path | str = ner_models_mod.REGISTRY) -> list[str]:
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
    emitted = declared_model_labels(doc, registry_path=registry_path)
    unknown = sorted(str(label) for label in seen if label not in emitted)
    if unknown:
        out.append(f"{LABEL_UNKNOWN} {SLOT}.labels {unknown}: no declared NER model emits them (the models' labels "
                   f"in references/ner_models.yaml: {sorted(emitted)})")
    return out
