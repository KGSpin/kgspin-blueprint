"""Schema 6.3.48: the parser's dependency roles move under the model declaration, `ner_models.dependency_roles`
(FLEET-ADR-114 CTO proposal 1; CTO I13; CTO-20261125-b24, sprint-bundle-includes-20261124 Phase 2, T1b)."""
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from scripts.v63 import compile_v63, deprecations, migration  # noqa: E402

ROLES = {"subject": ["nsubj"], "object": ["dobj", "obj"]}


def test_the_rename_is_declared_top_level_only_with_a_conversion():
    (r,) = [x for x in deprecations.renames_for_version("6.3.48") if x.key == "dependency_roles"]
    assert (r.now, r.under, r.conversion, r.since, r.legal_through) == (
        "ner_models.dependency_roles", ".", "move_to_path", "6.3.48", "6.3.47")
    assert r.applies_at("/dependency_roles") and r.applies_at("bundle/dependency_roles")
    assert not r.applies_at("/ner_models/dependency_roles") and not r.applies_at("bundle/ner_models/dependency_roles")
    assert not any(x.key == "dependency_roles" for x in deprecations.renames_for_version("6.3.47"))


def test_compile_refuses_the_old_place_and_not_the_new_one():
    renames = deprecations.renames_for_version("6.3.48")
    old = {"identity": {"bundle_schema_version": "6.3.48"}, "dependency_roles": ROLES, "ner_models": {"models": []}}
    new = {"identity": {"bundle_schema_version": "6.3.48"}, "ner_models": {"models": [], "dependency_roles": ROLES}}
    assert [w for w, _ in compile_v63._deprecated_sites(old, renames)] == ["dependency_roles"]
    assert compile_v63._deprecated_sites(new, renames) == []
    with pytest.raises(compile_v63.CompileError, match="RENAMED in v6.3.48"):
        compile_v63._refuse_deprecated_keys(old)
    compile_v63._refuse_deprecated_keys(new)


# -- the 6.3.47 -> 6.3.48 step ----------------------------------------------------------------------------------------


# -- the defaults include and the rubric skeleton ---------------------------------------------------------------------


# -- Phase 2 migration (T4) ------------------------------------------------------------------------------------------


def test_the_model_declaration_accepts_dependency_roles_from_6348_only():
    """T1b: `ner_models.dependency_roles` is a key of the declaration at 6.3.48 (the lorem inline base writes it there);
    at 6.3.47 it is refused by name. The resolved block never carries it (core's list layer writes it, I36)."""
    from scripts.v63 import ner_models
    block = {"merge": "vote", "models": [], "dependency_roles": ROLES}
    at48 = ner_models.declaration_problems(block, where="ner_models", at=(6, 3, 48))
    at47 = ner_models.declaration_problems(block, where="ner_models", at=(6, 3, 47))
    assert not [p for p in at48 if "dependency_roles" in p]
    assert [p for p in at47 if "ner_models.dependency_roles: unknown key" in p]


