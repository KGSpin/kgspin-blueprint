"""Every landed artifact's `artifact_format`, judged against the format IT pins.

CTO AMENDMENT-5 to sprint-agreement-quorum-20260912 (2026-09-12), item 4:

    `ARTIFACT_FORMAT` 2 -> 3. The rule's letter says KEYS; its reason is consumer
    breakage, and a value that changes shape from number to map breaks a numeric
    consumer. Apply the reason: increment, and amend the rule's text to "keys, or
    the shape of a value". Frozen artifacts keep their pinned format; the gate
    judges each against the format it pins (the BUG-316 shape you already applied
    for pack releases).

WHY THIS FILE EXISTS RATHER THAN ONE MORE `== 2` IN SOME SUITE. Eight assertions
across five suites already checked `artifact_format`, and every one of them named
a LITERAL. That is fine while the constant never moves, and the moment it moves
they split into two populations that look identical in a diff:

  * assertions about a FROZEN artifact — right to keep saying 2, forever;
  * assertions coupling a frozen artifact to the LIVE constant — which go stale
    the instant the constant moves, and then report a ratified bump as a
    regression.

Two of the eight were the second kind (`test_offers_two_modes.py`,
`test_v636_bind_slot.py`, both chaining `artifact["artifact_format"] ==
compile_v63.ARTIFACT_FORMAT == 2`). That is the BUG-316 shape this repo has now
paid for three times in one sprint: a pin on a live value standing in for a claim
about frozen history. The fix there was to decouple; the fix HERE is to make the
whole population checkable in one place, from one declaration, so the next
increment is one edit instead of a hunt.

THE RULE THIS GATE ENFORCES, in both directions:

  FORWARD   an artifact compiled from a v6.3.9-or-later instance carries 3.
            A v6.3.9 artifact still carrying 2 would tell a consumer it may
            compare `confidence_floor` to a float, and the value is a map.
  BACKWARD  every artifact frozen before v6.3.9 keeps 2 and is judged against
            THAT, never against the live constant. A requirement written later
            must not be applied to a record that could not have known about it.

NOTHING HERE IS A SECOND OPINION ABOUT THE FORMAT. The forward expectation is
derived from `compile_v63.ARTIFACT_FORMAT` and the floor from
`compile_v63.V639`; the only authored fact is WHICH SCHEMA VERSION first required
the bump, which is the thing a reader needs and the thing no constant records.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import compile_v63                                     # noqa: E402


#: The schema version at which the artifact format had to move, and the reason in
#: one line. AUTHORED — it is the only fact in this file that is not derived, and
#: it is the one a reader arrives wanting.
#:
#: v6.3.9 makes `relationships.<REL>.confidence_floor` a MAP keyed by rel-evidence
#: source where it was a float. No key is added or removed; a numeric consumer
#: breaks anyway. See `compile_v63.ARTIFACT_FORMAT`'s own note.
FORMAT_BUMP_AT_SCHEMA = "6.3.9"

#: The format an artifact BELOW that schema version pins. Not derived, because
#: it is history: 2 is what every artifact on the shelf was compiled as, and it
#: does not move again whatever this constant's successor does.


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(p) for p in str(text).split(".") if p.isdigit())


BUMP_FLOOR = _version_tuple(FORMAT_BUMP_AT_SCHEMA)


def test_the_bump_floor_MATCHES_the_compilers_own_version_gate() -> None:
    """The schema version in this file and the compiler's `V639` are one fact.

    If they ever disagree, the gate judges a population the compiler does not
    recognise — and the disagreement would be invisible, because each side would
    go on being internally consistent. Asserted rather than commented.
    """
    assert BUMP_FLOOR == compile_v63.V639, (
        f"this gate bumps at {FORMAT_BUMP_AT_SCHEMA} ({BUMP_FLOOR}) and "
        f"`compile_v63.V639` is {compile_v63.V639}")


