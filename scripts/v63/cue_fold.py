"""Schema v6.3.30's per-predicate cue fold — the refusals both gates share.

sprint-schema-6329-cue-fold-20261027 (CTO plan r2; CEO 2026-10-27 16:30 "ok go with v2 and split the
fold knob"; kgspin-core lane-b/fold-split-design-note.md §2b, §8).

  relationships.<REL_NAME>.cue_fold   list from enum lower | norm | lemma; absent or [] = exact only
        (exact is always matched first and is implied); scope = the predicate's `anchors` entries and
        its multi-word anchor phrases; read by kgspin-core's v2 anchor scan only (flow `surface: v2`)

ONE READER FOR BOTH GATES, in the form `seeding_floor` set: `Conformance` (validate) and `compile_v63`
(compile) ask this module, so an author is told one thing wherever they ask. Refused from 6.3.30:

  * a value that is not a list (a bare `lower` is not a one-member list: core parses a list);
  * a member outside `lower | norm | lemma` — exact words, no case coercion;
  * `exact` as a member: it is implied and always matched first, so writing it states nothing and
    reads as if leaving it out turned exact matching off;
  * a duplicate member: a set written as a list, where a repeat is a typo nothing would ever read.

NOTED, not refused (`notes`): every predicate that declares a non-empty `cue_fold`, because the field is
read only under flow `surface: v2` and a bundle cannot see which flow runs it — the author is told the
value is ignored under `v1`.

Below 6.3.30 the field does not exist: `later_slots` refuses it by name (`declared_since`), and
`problems` returns nothing there, so every landed instance compiles to the bytes it compiled to before.
"""

from __future__ import annotations

from . import model_labels as model_labels_mod

SLOT = "cue_fold"
FOLDS = ("lower", "norm", "lemma")
IMPLIED = "exact"
V6330 = (6, 3, 30)
RULING = "CEO 2026-10-27 16:30; CTO plan r2 sprint-schema-6329-cue-fold-20261027"

NOT_A_LIST = "validator.cue_fold.not_a_list"
BAD_FOLD = "validator.cue_fold.value"
EXACT_MEMBER = "validator.cue_fold.exact_member"
DUPLICATE = "validator.cue_fold.duplicate"
V1_IGNORED = "compile.cue_fold.v2_only"


def _version(doc: dict) -> tuple[int, ...]:
    return model_labels_mod._version(doc)


def _fold_problems(rel: str, value: object) -> list[str]:
    where = f"relationships.{rel}.{SLOT}"
    if not isinstance(value, list):
        return [f"{NOT_A_LIST} {where} is {value!r}; the schema declares a list from "
                f"{list(FOLDS)} (absent or [] = exact only)"]
    out: list[str] = []
    seen: set = set()
    for member in value:
        if member == IMPLIED:
            out.append(f"{EXACT_MEMBER} {where} lists {IMPLIED!r}; exact is implied and always matched "
                       f"first, so it is not a member (the members are {list(FOLDS)})")
        elif not (isinstance(member, str) and member in FOLDS):
            out.append(f"{BAD_FOLD} {where} lists {member!r}; the schema declares exactly {list(FOLDS)}")
        if isinstance(member, (str, int, float, bool)) or member is None:
            if member in seen:
                out.append(f"{DUPLICATE} {where} lists {member!r} more than once; the list is a set")
            seen.add(member)
    return out


def problems(doc: dict) -> list[str]:
    """Everything either gate refuses for `cue_fold`. Empty below 6.3.30."""
    version = _version(doc)
    if not version or version < V6330:
        return []
    out: list[str] = []
    for rel, spec in model_labels_mod.relationships(doc):
        if SLOT in spec:
            out.extend(_fold_problems(rel, spec[SLOT]))
    return out


def notes(doc: dict) -> list[str]:
    """The compile's notice for each predicate whose `cue_fold` moves nothing under flow `surface: v1`."""
    version = _version(doc)
    if not version or version < V6330:
        return []
    return [f"{V1_IGNORED} relationships.{rel}.{SLOT} = {spec[SLOT]!r} is read only under flow "
            "`surface: v2`; a `surface: v1` flow ignores it (identity merging is the flow's "
            "`surface_identity_fold`, not this field)"
            for rel, spec in model_labels_mod.relationships(doc)
            if isinstance(spec.get(SLOT), list) and spec[SLOT]]
