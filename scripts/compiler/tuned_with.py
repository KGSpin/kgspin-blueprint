"""`tuned_with`: the record a tuning tool writes into a bundle, of the models that ran while it was tuned.

  tuned_with   {written_by, engine, models: [{role, model, revision, reads, flows}], digest}; ABSENT = no tuned record

The compiler checks the shape, copies the block to `compile_provenance.tuned_with` and uses it for nothing else.
kgspin-core compares it with the models a run used and reports the differences; it stops no run. An author does not
write it: a block whose `digest` is not the digest of its other keys was edited by hand, and the compile warns.
"""

from __future__ import annotations

import hashlib
import json

SLOT = "tuned_with"
DIGEST = "digest"
KEYS = ("written_by", "engine", "models", DIGEST)
#: `reads`: every model the named one loads beside itself, as `name@revision` (the text encoder of a name detector);
#: an empty list where it loads none.
MODEL_KEYS = ("role", "model", "revision", "reads", "flows")


def digest(block: dict) -> str:
    """The sha256 of the canonical JSON of every key but `digest`."""
    body = {k: v for k, v in block.items() if k != DIGEST}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def problems(doc: dict) -> list[str]:
    """Every refusal: a shape kgspin-core could not compare."""
    if SLOT not in (doc or {}):
        return []
    block = doc[SLOT]
    if not isinstance(block, dict) or set(block) != set(KEYS):
        return [f"{SLOT}: a map of exactly {list(KEYS)}, written by a tuning tool"]
    out = [f"{SLOT}.{key}: {block[key]!r} is not a non-empty string"
           for key in ("written_by", "engine", DIGEST) if not (isinstance(block[key], str) and block[key])]
    if not (isinstance(block["models"], list) and block["models"]):
        return out + [f"{SLOT}.models: a non-empty list of {{{', '.join(MODEL_KEYS)}}}"]
    for i, row in enumerate(block["models"]):
        if not (isinstance(row, dict) and set(row) == set(MODEL_KEYS)
                and all(isinstance(row[k], str) and row[k] for k in ("role", "model"))
                and (row["revision"] is None or isinstance(row["revision"], str))
                and all(isinstance(row[k], list) and all(isinstance(v, str) for v in row[k])
                        for k in ("reads", "flows"))):
            out.append(f"{SLOT}.models[{i}]: {row!r} is not {{role, model, revision, reads: [name@revision], "
                       f"flows: [flow name]}}")
    return out


def warning(doc: dict) -> str | None:
    """The one warning: the block no longer matches its own digest."""
    block = (doc or {}).get(SLOT)
    if not isinstance(block, dict) or block.get(DIGEST) == digest(block):
        return None
    return (f"{SLOT}.{DIGEST} is not the digest of the block: it was edited after a tuning tool wrote it, so it may "
            f"not be what the bundle was tuned with")
