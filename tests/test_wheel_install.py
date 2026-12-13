"""The installed wheel: built from a clean copy of this tree, installed with the engine in a new virtual environment,
it carries every data file byte-for-byte, finds its data inside site-packages (never in this checkout), and its
compiler compiles the three example bundles to the same bytes as a compile from this checkout.

Slow and networked (the build backend, the engine and its dependencies), so it runs only with
KGSPIN_BLUEPRINT_WHEEL_TEST=1. Options, all environment variables:

    KGSPIN_BLUEPRINT_WHEEL        a wheel built already (the release workflow tests the wheel it uploads); default:
                                  build the sdist, and the wheel from it, from a clean copy of this tree
    KGSPIN_BLUEPRINT_ENGINE       the engine requirements, one per line; default: kgspin-core and the two
                                  packages it needs from their repositories at the release tags pyproject.toml names
    KGSPIN_BLUEPRINT_PIP_ARGS     extra installer arguments, e.g. an index for CPU-only torch

The installer is uv when it is on PATH, pip otherwise.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = ("twowiki", "twowiki-sr", "finance-10k")
#: where each repository directory sits in the wheel
MAPPED = {"references": "kgspin_blueprint/references", "examples": "kgspin_blueprint/examples",
          "scripts/v63": "kgspin_blueprint/scripts/v63", "scripts/masterdata": "kgspin_blueprint/scripts/masterdata",
          "src/kgspin_blueprint": "kgspin_blueprint"}
DEFAULT_ENGINE = (
    "kgspin-core @ git+https://github.com/kgspin/kgspin-core.git@v0.3.0",
    "kgspin-errors @ git+https://github.com/kgspin/kgspin-errors.git@v0.1.0",
    "kgspin-interface @ git+https://github.com/kgspin/kgspin-interface.git@v0.59.0",
)

pytestmark = [
    pytest.mark.wheel,
    pytest.mark.skipif(os.environ.get("KGSPIN_BLUEPRINT_WHEEL_TEST") != "1",
                       reason="builds and installs the wheel with the engine; set KGSPIN_BLUEPRINT_WHEEL_TEST=1"),
]


def _run(cmd: list[str], cwd: Path, timeout: int = 1800, env: dict | None = None) -> str:
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    assert done.returncode == 0, f"{shlex.join(cmd)} (cwd {cwd}) exited {done.returncode}:\n{done.stdout}\n{done.stderr}"
    return done.stdout


def _engine_requirements() -> list[str]:
    raw = os.environ.get("KGSPIN_BLUEPRINT_ENGINE")
    if raw is None:
        return list(DEFAULT_ENGINE)
    return [line.strip() for line in raw.splitlines() if line.strip()]


def _tracked(rel: str) -> list[str]:
    """The files under `rel` that the build copies (tracked, plus untracked files git does not ignore)."""
    out = _run(["git", "-C", str(REPO), "ls-files", "-co", "--exclude-standard", "--", rel], cwd=REPO)
    return sorted(line for line in out.splitlines() if line)


def _build_wheel(work: Path) -> Path:
    """sdist, then the wheel from the sdist, from a copy of the files git would ship (tracked, plus untracked files
    git does not ignore), so nothing local (bytecode, a sprint folder, a virtual environment) can reach the wheel."""
    out = _run(["git", "-C", str(REPO), "ls-files", "-co", "--exclude-standard"], cwd=REPO)
    tree = work / "tree"
    for rel in out.splitlines():
        src = REPO / rel
        if src.is_file():
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, tree / rel)
    dist = work / "dist"
    if shutil.which("uv"):
        _run(["uv", "build", "--out-dir", str(dist)], cwd=tree)
    else:
        _run([sys.executable, "-m", "build", "--outdir", str(dist)], cwd=tree)
    assert len(list(dist.glob("*.tar.gz"))) == 1
    (wheel,) = dist.glob("*.whl")
    return wheel


@pytest.fixture(scope="module")
def installed(tmp_path_factory) -> dict:
    work = tmp_path_factory.mktemp("wheel")
    wheel = Path(os.environ["KGSPIN_BLUEPRINT_WHEEL"]) if os.environ.get("KGSPIN_BLUEPRINT_WHEEL") else _build_wheel(work)
    venv = work / "venv"
    extra = shlex.split(os.environ.get("KGSPIN_BLUEPRINT_PIP_ARGS", ""))
    if shutil.which("uv"):
        _run(["uv", "venv", "--python", sys.executable, str(venv)], cwd=work)
        python = venv / "bin" / "python"
        # --no-sources: a git install of kgspin-core must not follow its pyproject's sibling-checkout sources
        install = ["uv", "pip", "install", "--no-sources", "--python", str(python)]
    else:
        _run([sys.executable, "-m", "venv", str(venv)], cwd=work)
        python = venv / "bin" / "python"
        install = [str(python), "-m", "pip", "install"]
    _run(install + extra + _engine_requirements() + [f"{wheel}[compile]"], cwd=work, timeout=3600)
    return {"wheel": wheel, "python": python, "cli": venv / "bin" / "kgspin-blueprint", "work": work}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_the_wheel_carries_every_file_byte_for_byte_and_nothing_else(installed) -> None:
    with zipfile.ZipFile(installed["wheel"]) as zf:
        names = [n for n in zf.namelist() if not n.endswith("/")]
        assert not [n for n in names if "__pycache__" in n or n.endswith(".pyc")]
        expected = {}
        for rel, inside in MAPPED.items():
            for path in _tracked(rel):
                expected[inside + path[len(rel):]] = _sha((REPO / path).read_bytes())
        package = {n: _sha(zf.read(n)) for n in names if n.startswith("kgspin_blueprint/")}
        assert package == expected
        licences = sorted(n.rsplit("/", 1)[1] for n in names if "/licenses/" in n)
        assert licences == ["LICENSE", "NOTICE"]
        metadata = zf.read(next(n for n in names if n.endswith(".dist-info/METADATA"))).decode()
        assert "@ git+" not in metadata and "Requires-Dist: kgspin-core" in metadata


def test_the_installed_package_reads_site_packages_not_this_checkout(installed) -> None:
    probe = ("import json, kgspin_blueprint as bp; print(json.dumps({'root': str(bp.root()), "
             "'env': bp.environment(), 'examples': bp.examples(), 'genres': len(bp.genres()), "
             "'flows': len(bp.flows()), 'version': bp.__version__}))")
    got = json.loads(_run([str(installed["python"]), "-I", "-c", probe], cwd=installed["work"]))
    root = Path(got["root"])
    assert "site-packages" in root.parts and root.name == "kgspin_blueprint"
    assert REPO not in root.parents
    assert got["examples"] == ["finance-10k", "twowiki", "twowiki-sr"] and got["genres"] == 10 and got["flows"] == 8
    assert all(Path(v).is_dir() and root in Path(v).parents or Path(v) == root for v in got["env"].values())
    import kgspin_blueprint
    assert got["version"] == kgspin_blueprint.__version__
    # nothing installed a top-level `scripts` package
    assert _run([str(installed["python"]), "-I", "-c",
                 "import importlib.util; print(importlib.util.find_spec('scripts'))"], cwd=installed["work"]).strip() \
        == "None"


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_installed_compiler_matches_a_compile_from_this_checkout(installed, name) -> None:
    work = installed["work"]
    root = Path(_run([str(installed["python"]), "-I", "-c", "import kgspin_blueprint as bp; print(bp.root())"],
                     cwd=work).strip())
    instance = root / "examples" / f"{name}.v6.3.48.yaml"
    assert instance.read_bytes() == (REPO / "examples" / instance.name).read_bytes()

    lint = _run([str(installed["cli"]), "lint", str(instance)], cwd=work)
    assert "0 error(s)" in lint

    from_wheel = work / "from-wheel" / name / "bundle.json"
    _run([str(installed["cli"]), "compile", "--instance", str(instance), "--output", str(from_wheel)], cwd=work)
    # the same engine, the compiler and data of this checkout
    from_checkout = work / "from-checkout" / name / "bundle.json"
    _run([str(installed["python"]), "-m", "scripts.v63.compile_v63", "--instance", f"examples/{instance.name}",
          "--output", str(from_checkout)], cwd=REPO)
    assert from_wheel.read_bytes() == from_checkout.read_bytes(), f"{name}: installed compile differs from checkout"


@pytest.mark.parametrize("name", ("twowiki-sr", "finance-10k"))
def test_the_installed_compiler_reproduces_the_shipped_example_but_the_engine_record(installed, name) -> None:
    """The shipped compiled examples were compiled from the YAML beside them; a recompile differs only in the engine
    record (`compile_provenance.engine`: which kgspin-core compiled it). `twowiki` is not such a pair (its compiled
    file is the benchmarked bundle; examples/README.md lists the differences)."""
    compiled = installed["work"] / "from-wheel" / name / "bundle.json"
    if not compiled.is_file():
        pytest.skip("the compile test did not run first")
    shipped = json.loads((REPO / "examples" / f"{name}.v6.3.48.compiled.json").read_text(encoding="utf-8"))
    ours = json.loads(compiled.read_text(encoding="utf-8"))
    for doc in (shipped, ours):
        doc["compile_provenance"].pop("engine", None)
    assert ours == shipped
