"""The registered emitters of non-seed landed artifacts (CTO condition C1, sprint-rd-companion-…-20260924
accept; executed by sprint-followons-lorem-v13-reading-bugflow01-bedrun-generator-registration-20260924).

`scripts/v63/rd_emit.py` is the sanctioned emitter of `compiled/*-rd*` + `domains/*/*-rd*`, and
`scripts/v63/migration.py` of migration outputs incl. `compiled/candidates/*`. Since
sprint-landing-companion-v6320-…-20260924 (CTO step-1 ruling Q2 (b)) `scripts/v63/bootstrap_edit.py`
also claims `compiled/candidates/*` — a content edit the CTO parks rather than promotes — and the
artifact's own `compile_provenance.emitter` decides which claimant it answers to. Every such landed artifact
names its emitter and the sha256 of a receipt that is on disk, in `compile_provenance`; the registry
(`scripts/v63/emitters.py`) and the prose manifest (`.claude/generated-paths`) name the same emitters.
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.v63 import emitters, migration  # noqa: E402
from scripts.v63.pack_blocks import RECEIPT_F8DD7437  # noqa: E402

DOMAINS = REPO / "references/bundles/domains"
PACK = REPO / "references/common/en-linguistic-v6.yaml"
COMPANION = REPO / "docs/sprints/sprint-rd-companion-migration-6318-declarations-6319-lorem-classes-20260924"


# -- every covered artifact names its emitter + a receipt on disk -------------------------------


# -- the candidate's receipt IS the migration generator's output ---------------------------------


# -- MUST-FAIL: the check can fail -----------------------------------------------------------------


# -- the compiler's stamp refuses what the registry does not sanction -----------------------------

@pytest.mark.parametrize("argv,why", [
    (["--emitter", "python -m scripts.v63.migration"], "go together"),
    (["--emitter", "python -m scripts.v63.nothing", "--emitter-receipt",
      str(COMPANION / "migration-receipt.md")], "not a registered emitter"),
    (["--emitter", "python -m scripts.v63.rd_emit", "--emitter-receipt",
      str(COMPANION / "rd/rd-emit-receipt-rd.md")], "not a registered emitter"),
    (["--emitter", "python -m scripts.v63.migration", "--emitter-receipt",
      str(COMPANION / "dev-report.md")], "not a receipt on disk"),
])
def test_the_compiler_refuses_an_unsanctioned_stamp(tmp_path: Path, argv: list, why: str) -> None:
    run = subprocess.run([sys.executable, "-m", "scripts.v63.compile_v63", "--instance",
                          str(DOMAINS / "financial/financial-v6.3.19.yaml"), "--pack", str(PACK),
                          "--output", str(tmp_path / "x.json"), *argv], cwd=REPO, capture_output=True, text=True)
    assert run.returncode == 2 and why in run.stdout, run.stdout
    assert not (tmp_path / "x.json").exists()


# -- the prose manifest names what the registry names ---------------------------------------------

