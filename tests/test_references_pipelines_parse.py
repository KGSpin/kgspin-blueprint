"""Parse-shape test for `references/pipelines/*.yaml`.

Every canonical pipeline YAML under `references/pipelines/` must parse
into one of the five schema-2 extractor configs exposed by
`kgspin_interface.load_pipeline_config`. This is the minimal structural
guardrail: if a YAML drifts off the schema-2 discriminated-union shape,
it fails collection, not a partner's loader at runtime.

Files under `references/pipelines/archive/` are legacy schema-1 YAMLs
retained for provenance only and are intentionally excluded.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from kgspin_interface import load_pipeline_config

REPO_ROOT = Path(__file__).resolve().parent.parent
PIPELINES_DIR = REPO_ROOT / "references" / "pipelines"


def _pipeline_yamls() -> list[Path]:
    if not PIPELINES_DIR.exists():
        return []
    return sorted(PIPELINES_DIR.glob("*.yaml"))


def _ids(paths: list[Path]) -> list[str]:
    return [p.relative_to(REPO_ROOT).as_posix() for p in paths]


def test_pipelines_dir_has_yaml_files() -> None:
    yamls = _pipeline_yamls()
    assert yamls, (
        f"{PIPELINES_DIR} contains no *.yaml files; the canonical "
        f"reference pipeline set should never be empty."
    )


@pytest.mark.parametrize("yaml_path", _pipeline_yamls(), ids=_ids(_pipeline_yamls()))
def test_pipeline_yaml_parses_as_mapping(yaml_path: Path) -> None:
    with yaml_path.open() as f:
        data = yaml.safe_load(f)
    assert isinstance(data, dict), (
        f"{yaml_path}: top-level YAML is not a mapping (got "
        f"{type(data).__name__})."
    )


@pytest.mark.parametrize("yaml_path", _pipeline_yamls(), ids=_ids(_pipeline_yamls()))
def test_pipeline_yaml_validates_as_schema_2(yaml_path: Path) -> None:
    with yaml_path.open() as f:
        data = yaml.safe_load(f)
    cfg = load_pipeline_config(data)
    assert cfg.schema_version == 2, (
        f"{yaml_path}: parsed config has schema_version="
        f"{cfg.schema_version!r}, expected 2."
    )
