"""An anchor that proposes the capitalised run beside it (`birth: true`): the refusals lint and compile share.

  ontology.<SPACY_TYPE>[.<DOMAIN_TYPE>].anchors[*].birth             true | false
  ontology.<SPACY_TYPE>[.<DOMAIN_TYPE>].anchors[*].birth_max_tokens  integer 1..6, written with `birth`

The proposed name is typed by the anchor's class; its side is the entry's `position` (trailing: the run before the anchor;
leading: the run after). Refused:

  * `value`    `birth` not a boolean; `birth_max_tokens` not an integer in 1..6 (a bool is not an integer here);
  * `adjacent` `birth` (true or false) beside `position: adjacent`, which names no side;
  * `position` `birth: true` with no `position: leading | trailing`;
  * `orphan`   `birth_max_tokens` on an entry that does not write `birth` (beside `birth: false` it waits).

Both keys are a type anchor's; on any other list `scripts/compiler/adornments.py` refuses them.
"""

from __future__ import annotations

from . import adornments

KEY = "birth"
MAX_KEY = "birth_max_tokens"
RULING = ("anchor birth: an anchor entry may propose the capitalised run beside it, typed by the anchor's "
          "class")

BAD_VALUE = "validator.anchor_birth.value"
BAD_ADJACENT = "validator.anchor_birth.adjacent"
BAD_POSITION = "validator.anchor_birth.position"
#: the sides `birth: true` reads, and `birth_max_tokens`' legal range
SIDES = ("leading", "trailing")
MAX_RANGE = (1, 6)
BAD_ORPHAN = "validator.anchor_birth.orphan"


def problems(doc: dict) -> list[str]:
    out: list[str] = []
    for where, e in ((f"{path}[{i}]", e) for path, kind, entries in adornments.lists(doc) if kind == "type_anchors"
                     for i, e in enumerate(entries)):
        if not isinstance(e, dict) or not ({KEY, MAX_KEY} & set(e)):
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
                       f"leading: the run after), and this entry declares position {e.get('position')!r}.")
            continue
        if MAX_KEY in e and KEY not in e:
            out.append(f"{BAD_ORPHAN} {where}: `{MAX_KEY}` bounds a birth, and this entry does not write `{KEY}`.")
    return out
