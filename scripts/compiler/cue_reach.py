"""A `cues` block the engine can score, or one it refuses to load.

kgspin-core scores a relationship's `cues` block (its `threshold` and every `tokens[].weight`) only when that
relationship arms one of three formation switches:

  * `formation.type_signature: true` (the type-signature path),
  * `formation.list_unit_claim: true` (the list a cue heads), or
  * `formation.object_seat: typed_offerings_in_span` (the claimed-span seat).

A relationship that declares `cues` and arms none is refused when the engine loads the compiled bundle, with the
reason code `cue_block_unread_by_any_flow` (kgspin-core `execution/_cue_claim.py`, `unread_cue_blocks`). The switches
are per relationship and the compiler carries `formation` through unchanged, so the same answer is reached here from
the instance, before anything is compiled.

The rule follows the engine's reading word for word: a switch may be written bare or as a block with `enabled`, its
value is compared as lower-cased text, and only the three words above arm a seat. A `cues: null` is no block.
"""

from __future__ import annotations

#: The engine's reason code, verbatim.
REASON_CODE = "cue_block_unread_by_any_flow"

#: The three formation switches under which the engine scores a cue block, and the word that arms each.
SCORING_SWITCHES = (("type_signature", "true"), ("list_unit_claim", "true"),
                     ("object_seat", "typed_offerings_in_span"))


def _armed(formation: object, switch: str, word: str) -> bool:
    if not isinstance(formation, dict):
        return False
    value = formation.get(switch)
    if isinstance(value, dict):
        value = value.get("enabled")
    if value is None or isinstance(value, (list, tuple)):
        return False
    return str(value).strip().lower() == word


def unscored_cue_blocks(doc: dict) -> list[tuple[str, list[str]]]:
    """`[(relationship, its cue tokens), ...]`, sorted: every `cues` block no formation switch lets the engine score."""
    out: list[tuple[str, list[str]]] = []
    rels = (doc or {}).get("relationships") if isinstance(doc, dict) else None
    if not isinstance(rels, dict):
        return out
    for rel in sorted(rels, key=str):
        spec = rels[rel]
        if not isinstance(spec, dict) or spec.get("cues") is None:
            continue
        formation = spec.get("formation")
        if any(_armed(formation, switch, word) for switch, word in SCORING_SWITCHES):
            continue
        block = spec["cues"]
        records = block.get("tokens") if isinstance(block, dict) else None
        tokens = [str(r.get("token", r.get("ref"))) for r in (records or []) if isinstance(r, dict)]
        out.append((str(rel), tokens))
    return out


def messages(doc: dict) -> list[str]:
    """One message per unscored block, naming the relationship, its tokens and the ways to fix it."""
    return [f"reason_code={REASON_CODE}: relationships.{rel}.cues (tokens {tokens}) is a cue block the engine cannot "
            f"score: the relationship sets none of formation.type_signature: true, formation.list_unit_claim: true "
            f"and formation.object_seat: typed_offerings_in_span, and kgspin-core refuses to load a compiled bundle "
            f"with such a block. Arm one of them on relationships.{rel}.formation, or remove the `cues` block."
            for rel, tokens in unscored_cue_blocks(doc)]
