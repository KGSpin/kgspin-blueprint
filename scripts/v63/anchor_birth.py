"""Schema v6.3.37's anchor birth - the refusals both gates share.

sprint-lorem-marker-birth-20261106 (CEO ruling 2026-11-06 11:27 / 11:45 EST; kgspin-core BUG-871 widened, its key approved
at CTO-20261106-lc-b134).

  ontology[.<SPACY_TYPE>[.<DOMAIN_TYPE>]].anchors[*].birth             true | false, default false
  ontology[.<SPACY_TYPE>[.<DOMAIN_TYPE>]].anchors[*].birth_max_tokens  integer 1..6, default 4

With `birth: true` the entry proposes the adjacent capitalised run as a candidate, as a detector does (from 6.3.42, CEO
anchor-is-a-detection-stage-producer-20261111; until then: the run no detector proposes), typed by the anchor's class; the
side is the entry's `position` (trailing: the run before the anchor; leading: the run after). Core holds no mark or
suffix literals: the bundle's anchor entries are the whole vocabulary. ONE READER FOR BOTH GATES (`Conformance` and
`compile_v63`). Refused:

  * `version`  either key below 6.3.37;
  * `where`    either key on a relationship's anchors (an edge anchor births no entity);
  * `value`    `birth` not a boolean; `birth_max_tokens` not an integer in 1..6 (a bool is not an integer here);
  * `adjacent` `birth` (true or false) beside `position: adjacent`, which names no side;
  * `position` `birth: true` with NO `position: leading | trailing` — kgspin-core's rule exactly, refused at load
               (capabilities/adornments.py:380 @ d097a0193, BUG-871). Added in sprint-tuner-loop-fidelity-20261111
               (CTO bp-Q5, BUG-900); narrowed to a truthy `birth` by CTO-20261111-r2 Q2 (stricter than the reader is a
               mismatch in the other direction);
  * `orphan`   `birth_max_tokens` on an entry that does not declare `birth: true`.
"""

from __future__ import annotations

KEY = "birth"
MAX_KEY = "birth_max_tokens"
V6337 = (6, 3, 37)
RULING = ("CEO ruling 2026-11-06 11:27 / 11:45 EST (anchor birth, kgspin-core BUG-871 widened); CTO-20261106-lc-b134; "
          "sprint-lorem-marker-birth-20261106")

BAD_VERSION = "validator.anchor_birth.version"
BAD_WHERE = "validator.anchor_birth.where"
BAD_VALUE = "validator.anchor_birth.value"
BAD_ADJACENT = "validator.anchor_birth.adjacent"
BAD_POSITION = "validator.anchor_birth.position"
#: the sides `birth: true` reads, and `birth_max_tokens`' legal range (core capabilities/adornments.py:380-392)
SIDES = ("leading", "trailing")
MAX_RANGE = (1, 6)
BAD_ORPHAN = "validator.anchor_birth.orphan"


def _version(doc: dict) -> tuple[int, ...]:
    raw = str((doc.get("identity") or {}).get("bundle_schema_version") or "0")
    try:
        return tuple(int(p) for p in raw.split("."))
    except ValueError:
        return (0,)


def _anchor_entries(doc: dict):
    """(where, entry, is_entity_tier) for every dict entry of every `anchors` list."""
    onto = doc.get("ontology") or {}
    for parent, body in sorted(onto.items()) if isinstance(onto, dict) else ():
        if not isinstance(body, dict):
            continue
        for i, e in enumerate(body.get("anchors") or () if isinstance(body.get("anchors"), list) else ()):
            yield f"ontology.{parent}.anchors[{i}]", e, True
        for name, spec in sorted(body.items(), key=lambda kv: str(kv[0])):
            if str(name).isupper() and isinstance(spec, dict) and isinstance(spec.get("anchors"), list):
                for i, e in enumerate(spec["anchors"]):
                    yield f"ontology.{parent}.{name}.anchors[{i}]", e, True
    rels = doc.get("relationships") or {}
    for pred, body in sorted(rels.items()) if isinstance(rels, dict) else ():
        if isinstance(body, dict) and isinstance(body.get("anchors"), list):
            for i, e in enumerate(body["anchors"]):
                yield f"relationships.{pred}.anchors[{i}]", e, False


def problems(doc: dict) -> list[str]:
    out: list[str] = []
    below = _version(doc) < V6337
    for where, e, entity_tier in _anchor_entries(doc):
        if not isinstance(e, dict) or not ({KEY, MAX_KEY} & set(e)):
            continue
        if below:
            out.append(f"{BAD_VERSION} {where}: `{KEY}` / `{MAX_KEY}` are declared from schema 6.3.37; this instance "
                       f"declares {(doc.get('identity') or {}).get('bundle_schema_version')!r}.")
            continue
        if not entity_tier:
            out.append(f"{BAD_WHERE} {where}: anchor birth is an ENTITY anchor's (an `ontology` anchors entry); a "
                       "relationship anchor forms an edge and births nothing.")
            continue
        if KEY in e and not isinstance(e[KEY], bool):
            out.append(f"{BAD_VALUE} {where}: `{KEY}` is {e[KEY]!r}; it is true or false.")
            continue
        if MAX_KEY in e and (isinstance(e[MAX_KEY], bool) or not isinstance(e[MAX_KEY], int)
                             or not MAX_RANGE[0] <= e[MAX_KEY] <= MAX_RANGE[1]):
            out.append(f"{BAD_VALUE} {where}: `{MAX_KEY}` is {e[MAX_KEY]!r}; it is an integer from 1 to 6.")
            continue
        if KEY in e and e.get("position") == "adjacent":
            out.append(f"{BAD_ADJACENT} {where}: `{KEY}` takes its side from `position` (trailing: the run before; "
                       "leading: the run after), and `adjacent` names no side.")
            continue
        if e.get(KEY) is True and e.get("position") not in SIDES:
            out.append(f"{BAD_POSITION} {where}: `{KEY}` takes its side from `position` (trailing: the run before; "
                       f"leading: the run after), and this entry declares position {e.get('position')!r}; kgspin-core "
                       "refuses it at load (capabilities/adornments.py:380).")
            continue
        if MAX_KEY in e and e.get(KEY) is not True:
            out.append(f"{BAD_ORPHAN} {where}: `{MAX_KEY}` bounds a birth, and this entry does not declare "
                       f"`{KEY}: true`.")
    return out
