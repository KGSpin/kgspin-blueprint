"""The `kgspin_blueprint` package API, in a source checkout: every path it returns is the repository's own file, read
in place, and every named file the repository ships is reachable by name. The installed-wheel half is
tests/test_wheel_install.py."""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest
import yaml

import kgspin_blueprint as bp
from kgspin_blueprint import __main__ as cli

REPO = Path(__file__).resolve().parents[2]


def test_a_checkout_reads_the_repository_in_place() -> None:
    assert bp.root() == REPO
    assert bp.references_dir() == REPO / "references"
    assert bp.schemas_dir() == REPO / "references" / "schemas"
    assert bp.linguistic_dir() == REPO / "references" / "common" / "linguistic"
    assert bp.genres_dir() == REPO / "references" / "genres"
    assert bp.flows_dir() == REPO / "references" / "flows"
    assert bp.pipelines_dir() == REPO / "references" / "pipelines"
    assert bp.examples_dir() == REPO / "examples"


def test_the_version_is_the_project_version() -> None:
    """The version is written once (`__version__`); the build reads it from there. The changelog names a released
    version; a development version is newer than every released one, its changes listed under "Unreleased" (the
    release workflow refuses a tag whose version has no changelog entry)."""
    pyproject = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    assert "version" not in pyproject["project"] and pyproject["project"]["dynamic"] == ["version"]
    assert pyproject["tool"]["hatch"]["version"]["path"] == "src/kgspin_blueprint/__init__.py"
    changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    if f"## [{bp.__version__}]" in changelog:
        assert f"[{bp.__version__}]: https://github.com/kgspin/kgspin-blueprint/compare/" in changelog
    else:
        released = [tuple(map(int, v.split("."))) for v in re.findall(r"^## \[(\d+\.\d+\.\d+)\]", changelog, re.M)]
        assert "## [Unreleased]" in changelog and released
        assert tuple(map(int, bp.__version__.split("."))) > max(released)


def test_the_release_check_reads_the_version() -> None:
    """The release workflow's tag check runs `.github/scripts/package_version.py`; it must print `__version__`."""
    if not (REPO / ".github").is_dir():
        pytest.skip("the release workflow is not shipped in the sdist")
    workflow = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "version=$(python .github/scripts/package_version.py)" in workflow
    out = subprocess.run([sys.executable, str(REPO / ".github" / "scripts" / "package_version.py")],
                         capture_output=True, text=True, check=True, cwd=REPO).stdout
    assert out.strip() == bp.__version__


def test_every_shipped_file_is_reachable_by_name() -> None:
    genres = sorted(p.name.removesuffix(".GENRE.yaml") for p in (REPO / "references/genres").glob("*.GENRE.yaml"))
    flows = sorted(p.name.removesuffix(".FLOW.yaml") for p in (REPO / "references/flows").glob("*.FLOW.yaml"))
    assert bp.genres() == genres and len(genres) == 10
    assert bp.flows() == flows and len(flows) == 8
    assert bp.examples() == ["financial", "twowiki"]
    assert len(bp.pipelines()) == 8
    for name in genres:
        assert bp.genre_path(name).is_file()
    for name in flows:
        assert bp.flow_path(name).is_file()
    for name in bp.pipelines():
        assert bp.pipeline_path(name).is_file()
    for name in bp.examples():
        assert bp.example_bundle(name) == REPO / "examples" / f"{name}.compiled.json"
        assert bp.example_bundle(name, compiled=False) == REPO / "examples" / f"{name}.yaml"


def test_schema_archive() -> None:
    assert bp.schema_versions() == ["6.3.54", "6.3.56"]
    assert bp.schema_path() == bp.schema_path(bp.SCHEMA_VERSION) == REPO / "references/schemas/v6.3.56.yaml"
    assert bp.schema_path("v6.3.54") == bp.schema_path("6.3.54") == REPO / "references/schemas/v6.3.54.yaml"
    # 6.3.54 ships as history, below the floor: no older version is shipped
    with pytest.raises(bp.BlueprintDataError, match="no bundle schema v6.3.27"):
        bp.schema_path("6.3.27")
    # the schema of record is the newest one, and every example declares one that ships
    assert bp.SCHEMA_VERSION == bp.schema_versions()[-1]
    for name in bp.examples():
        doc = yaml.safe_load(bp.example_bundle(name, compiled=False).read_text(encoding="utf-8"))
        assert doc["identity"]["bundle_schema_version"] in bp.schema_versions()


@pytest.mark.parametrize("call, kind", [
    (lambda: bp.genre_path("no_such_genre"), "genre"),
    (lambda: bp.flow_path("no_such_flow"), "flow"),
    (lambda: bp.pipeline_path("no-such-pipeline"), "pipeline"),
    (lambda: bp.example_bundle("no-such-example"), "example bundle"),
    (lambda: bp.schema_path("9.9.9"), "bundle schema"),
])
def test_an_unknown_name_is_refused_with_what_exists(call, kind) -> None:
    with pytest.raises(bp.BlueprintDataError) as err:
        call()
    assert kind in str(err.value) and "available:" in str(err.value)
    assert isinstance(err.value, FileNotFoundError)


def test_environment_points_at_real_directories() -> None:
    env = bp.environment()
    assert set(env) == {"KGSPIN_SCHEMA_ARCHIVE_DIR", "KGSPIN_BLUEPRINT_ROOT", "KGSPIN_GENRES_DIR",
                        "KGSPIN_FLOWS_DIR"}
    assert all(Path(v).is_dir() for v in env.values())
    assert env["KGSPIN_SCHEMA_ARCHIVE_DIR"] == str(bp.schemas_dir())


def test_cli_paths_env_version(capsys) -> None:
    assert cli.main(["version"]) == 0
    assert capsys.readouterr().out.strip() == bp.__version__
    assert cli.main(["paths"]) == 0
    out = capsys.readouterr().out
    assert f"schemas     {bp.schemas_dir()}" in out
    assert cli.main(["env"]) == 0
    out = capsys.readouterr().out
    assert f"export KGSPIN_GENRES_DIR={bp.genres_dir()}" in out
    assert cli.main(["nonsense"]) == 2
    assert cli.main([]) == 2


def test_cli_lint_runs_the_linter_on_an_example(capsys) -> None:
    assert cli.main(["lint", str(bp.example_bundle("twowiki", compiled=False))]) == 0
    assert "0 error(s)" in capsys.readouterr().out


def test_cli_compile_delegates_to_the_compiler(capsys) -> None:
    """`compile --help` reaches the compiler's own argument parser (no engine needed to print it)."""
    with pytest.raises(SystemExit) as done:
        cli.main(["compile", "--help"])
    assert done.value.code == 0
    out = capsys.readouterr().out
    assert "--instance" in out and "--output" in out


def test_module_entry_point_runs() -> None:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(REPO / "src"), os.environ.get("PYTHONPATH", "")])}
    out = subprocess.run([sys.executable, "-m", "kgspin_blueprint", "version"], capture_output=True, text=True,
                         env=env, cwd=REPO.parent, check=True).stdout
    assert out.strip() == bp.__version__


def test_the_compiler_imports_no_top_level_scripts_package_when_packaged() -> None:
    """In an installed wheel the compiler is `kgspin_blueprint.scripts.compiler`; a module that put the package directory
    on sys.path and imported `scripts.compiler` would install a top-level `scripts` package in the user's environment.
    Every intra-compiler import is relative when the module is part of a package."""
    offenders = []
    for path in sorted((REPO / "scripts").rglob("*.py")):
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith(("from scripts.", "import scripts")) and not _guarded(path, n):
                offenders.append(f"{path.relative_to(REPO)}:{n}: {stripped}")
    assert offenders == []


def _guarded(path: Path, lineno: int) -> bool:
    """An absolute `scripts.` import is allowed only in the run-as-a-file branch (`else:` of `if __package__:`) or
    the `except ImportError:` fallback of a relative import."""
    lines = path.read_text(encoding="utf-8").splitlines()[:lineno]
    indent = len(lines[-1]) - len(lines[-1].lstrip())
    for line in reversed(lines[:-1]):
        stripped = line.strip()
        if stripped and len(line) - len(line.lstrip()) < indent:
            return stripped.startswith(("else:", "except ImportError"))
    return False
