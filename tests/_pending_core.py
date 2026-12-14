"""The declarations this repo has made ahead of core, in one place.

Schema v6.3.2's feature parity adds SPEC F4's `clean_candidates`
step and SPEC F8's fan-out `policy:` blocks to the six flows of record and,
by the cell contract ("a cell IS its parent plus its named levers"), to every
experimental cell that descends from them. Core's companion sprint registers
both in the SAME window; until its commit lands, core's capability-registry
EXPORT does not carry them.

WHY THIS IS ALLOWED AT ALL. The flow files are the declaration and the engine
aligns to them — "Target-first: code aligns to this", in every flow's own
header — and the three repositories were split precisely so blueprint
would not wait. For the length of the window the declaration legitimately leads.

WHY IT IS ONE MODULE. Two test files need the same allowance, and two copies of
an exception list drift: one gets shortened when core lands and the other keeps
excusing a finding nobody is looking at any more. One authority, and every
consumer ratchets against it.

THIS IS NOT A SUPPRESSION:
  * every pair below is owned by one tracked item, which carries the exit criterion;
  * the flow-AST MATRIX still reports each of them as a failure, because they
    are failures — `docs/architecture/flowast/MATRIX.md`;
  * `scripts/flowast/gate.sh` carries the one that reaches it as a named
    baseline entry citing the same bug;
  * `assert_still_needed` fails the day a pair stops occurring, so the list
    shrinks when core lands — or when a ruling withdraws the declaration — instead
    of quietly outliving its reason. It fired once, on 2026-09-07; see the note on
    `PENDING_FINDINGS`.
"""

from __future__ import annotations

BUG = "The pending-core allowance"

#: Steps the flows declare that the COMPARATOR'S CODE-GRAPH FIXTURE does not
#: implement.
#:
#: What is still true, and is what this constant has always actually governed, is
#: that `tests/fixtures/flowast/`'s static v6.3 CODE GRAPH has no node for the
#: step. The comparator tests below run against that fixture, not against core,
#: and `test_the_pending_step_is_a_real_difference_not_a_hidden_one` asserts the
#: gap is REAL there rather than excused. Two graphs, two states, and one
#: constant was describing both — which is how the shrink nearly took five
#: passing fixture tests with it.
PENDING_STEPS: frozenset[str] = frozenset({"clean_candidates", "claim_spans"})

PENDING_FINDINGS: frozenset[tuple[str, str]] = frozenset({
    ("CONTRACT_MISPLACED", "birth_slugs"),
    ("CONTRACT_MISPLACED", "bind_relationships"),
    ("CONTRACT_MISPLACED", "clean_candidates"),
    #
})



#: The knob whose declaration is pending. Named so a finding about a DIFFERENT
#: knob on the same step is never excused by this list — `birth_slugs.top_k`
#: appearing as an undeclared knob would be a real finding, and the pair
#: ("UNDECLARED_KNOB", "birth_slugs") alone cannot tell the two apart.
PENDING_KNOB = "policy"


def is_pending(kind: str, step: str, detail: str = "") -> bool:
    """Is this finding one of the pending pairs?

    `detail` is checked when it is available: an UNDECLARED_KNOB finding names
    the knob, and only `policy` is pending. Callers that have no detail to hand
    (the compiled-clean comparison works on a (kind, step, knob) triple already
    reduced from it) pass the knob as `detail`.
    """
    if (kind, step) not in PENDING_FINDINGS:
        return False
    if kind == "UNDECLARED_KNOB" and detail:
        return PENDING_KNOB in detail
    return True


def assert_still_needed(seen: set[tuple[str, str]]) -> None:
    """THE RATCHET. `seen` is every (kind, step) the caller actually observed."""
    unneeded = sorted(PENDING_FINDINGS - seen)
    assert not unneeded, (
        f"{BUG} excuses {unneeded}, which nothing produces any more. Two ways that "
        "happens, and they are not the same: core LANDED the capability or the knob "
        "(delete these entries here AND the baseline entry in "
        "scripts/flowast/baselines/declared-vs-code.json — the ratchet shrinks), or a "
        "ruling WITHDREW the declaration from the flows (delete the entry and say so, "
        "because nothing was wired). Say which in the change description."
    )
