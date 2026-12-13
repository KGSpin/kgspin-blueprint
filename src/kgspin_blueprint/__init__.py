"""kgspin-blueprint as a Python package: locate the bundle schema, the language packs, genres, flows, pipelines and
example bundles, and run the bundle compiler and linter.

The same functions answer in an installed package and in a source checkout:

- installed (``pip install kgspin-blueprint``): the data is package data under ``kgspin_blueprint/``, in the same
  layout as the repository (``references/``, ``examples/``, ``scripts/``);
- a source checkout (``src/`` on the import path, or an editable install): the data is read in place from the
  repository root; nothing is copied.

    >>> import kgspin_blueprint as bp
    >>> bp.schema_path("6.3.48")            # the bundle schema of a version
    >>> bp.genre_path("sec_filing")         # references/genres/sec_filing.GENRE-v6.3.yaml
    >>> bp.flow_path("fan_out_deep")        # references/flows/fan_out_deep.FLOW-v6.3.yaml
    >>> bp.example_bundle("finance-10k")    # examples/finance-10k.v6.3.48.compiled.json
    >>> bp.environment()                    # the environment variables a KGSpin consumer reads, set to these paths

Every path returned is a real directory or file on disk (``pathlib.Path``), so it can be handed to the engine or put
in an environment variable as is.
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path

__version__ = "0.2.0"

__all__ = [
    "__version__",
    "BlueprintDataError",
    "SCHEMA_VERSION",
    "root",
    "references_dir",
    "schemas_dir",
    "schema_path",
    "linguistic_dir",
    "genres_dir",
    "genre_path",
    "flows_dir",
    "flow_path",
    "pipelines_dir",
    "pipeline_path",
    "examples_dir",
    "example_bundle",
    "genres",
    "flows",
    "pipelines",
    "examples",
    "schema_versions",
    "environment",
]

#: The bundle schema version of record: the version the example bundles declare and the README documents.
SCHEMA_VERSION = "6.3.48"

_GENRE_SUFFIX = ".GENRE-v6.3.yaml"
_FLOW_SUFFIX = ".FLOW-v6.3.yaml"
_EXAMPLE_SUFFIX = f".v{SCHEMA_VERSION}"


class BlueprintDataError(FileNotFoundError):
    """A blueprint file or directory that was asked for does not exist; the message names what does."""


def _package_dir() -> Path:
    # importlib.resources answers for the package as it is installed (a directory in site-packages, or src/ in a
    # checkout). The package is never zipped: the wheel is installed unpacked, and every caller needs real paths.
    return Path(str(resources.files(__name__)))


def root() -> Path:
    """The directory that holds ``references/``, ``examples/`` and ``scripts/``.

    Installed: the package directory itself. Source checkout: the repository root (``src/kgspin_blueprint`` ->
    two levels up). Raises :class:`BlueprintDataError` when neither layout is found."""
    pkg = _package_dir()
    for candidate in (pkg, pkg.parent.parent):
        if (candidate / "references" / "schemas").is_dir():
            return candidate
    raise BlueprintDataError(
        f"no blueprint data next to {pkg}: expected references/ in the installed package or in the source checkout "
        "two levels up. Reinstall kgspin-blueprint, or run from a complete clone."
    )


def _dir(*parts: str) -> Path:
    path = root().joinpath(*parts)
    if not path.is_dir():
        raise BlueprintDataError(f"no directory {'/'.join(parts)} under {root()}")
    return path


def references_dir() -> Path:
    """``references/``: schemas, language packs, genres, flows, pipelines and registries."""
    return _dir("references")


def schemas_dir() -> Path:
    """``references/schemas/``: the immutable bundle-schema archive, one ``v<version>.yaml`` per version.

    kgspin-core reads this directory from ``KGSPIN_SCHEMA_ARCHIVE_DIR`` (see :func:`environment`)."""
    return _dir("references", "schemas")


def linguistic_dir() -> Path:
    """``references/common/linguistic/``: the language packs a bundle includes (``include: linguistic/<pack>``)."""
    return _dir("references", "common", "linguistic")


def genres_dir() -> Path:
    """``references/genres/``: the genre (document type) declarations."""
    return _dir("references", "genres")


def flows_dir() -> Path:
    """``references/flows/``: the extraction flows a run names."""
    return _dir("references", "flows")


def pipelines_dir() -> Path:
    """``references/pipelines/``: the reference pipeline declarations."""
    return _dir("references", "pipelines")


def examples_dir() -> Path:
    """``examples/``: the example bundle instances and their compiled forms."""
    return _dir("examples")


def _names(directory: Path, suffix: str) -> list[str]:
    return sorted(p.name[: -len(suffix)] for p in directory.iterdir() if p.is_file() and p.name.endswith(suffix))


def _named(directory: Path, name: str, suffix: str, kind: str) -> Path:
    path = directory / f"{name}{suffix}"
    if not path.is_file():
        raise BlueprintDataError(f"no {kind} {name!r} in {directory}; available: {', '.join(_names(directory, suffix))}")
    return path


def schema_versions() -> list[str]:
    """The bundle-schema versions in the archive, oldest first."""
    found = [p.name[1:-5] for p in schemas_dir().glob("v*.yaml")]
    return sorted(found, key=lambda v: tuple(int(x) if x.isdigit() else x for x in v.split(".")))


def schema_path(version: str = SCHEMA_VERSION) -> Path:
    """The bundle schema of ``version`` (``references/schemas/v<version>.yaml``)."""
    version = version[1:] if version.startswith("v") else version
    path = schemas_dir() / f"v{version}.yaml"
    if not path.is_file():
        raise BlueprintDataError(f"no bundle schema v{version} in {schemas_dir()}; available: "
                                 f"{', '.join(schema_versions())}")
    return path


def genres() -> list[str]:
    """The genre names, e.g. ``sec_filing``, ``news_article``."""
    return _names(genres_dir(), _GENRE_SUFFIX)


def genre_path(name: str) -> Path:
    """The genre file of ``name`` (``references/genres/<name>.GENRE-v6.3.yaml``)."""
    return _named(genres_dir(), name, _GENRE_SUFFIX, "genre")


def flows() -> list[str]:
    """The flow names, e.g. ``fan_out_deep``, ``discovery_rapid``."""
    return _names(flows_dir(), _FLOW_SUFFIX)


def flow_path(name: str) -> Path:
    """The flow file of ``name`` (``references/flows/<name>.FLOW-v6.3.yaml``)."""
    return _named(flows_dir(), name, _FLOW_SUFFIX, "flow")


def pipelines() -> list[str]:
    """The reference pipeline names, e.g. ``fan-out-deep``."""
    return _names(pipelines_dir(), ".yaml")


def pipeline_path(name: str) -> Path:
    """The pipeline file of ``name`` (``references/pipelines/<name>.yaml``)."""
    return _named(pipelines_dir(), name, ".yaml", "pipeline")


def examples() -> list[str]:
    """The example bundle names, e.g. ``twowiki``, ``twowiki-sr``, ``finance-10k``."""
    return _names(examples_dir(), f"{_EXAMPLE_SUFFIX}.yaml")


def example_bundle(name: str, compiled: bool = True) -> Path:
    """An example bundle: its compiled form the engine loads (``examples/<name>.v6.3.48.compiled.json``), or with
    ``compiled=False`` the YAML instance it compiles from (``examples/<name>.v6.3.48.yaml``)."""
    suffix = f"{_EXAMPLE_SUFFIX}.compiled.json" if compiled else f"{_EXAMPLE_SUFFIX}.yaml"
    return _named(examples_dir(), name, suffix, "example bundle")


def environment() -> dict[str, str]:
    """The environment variables a KGSpin consumer reads to find blueprint data, set to this installation's paths.

    - ``KGSPIN_SCHEMA_ARCHIVE_DIR``: kgspin-core's schema-version gate (the schema archive);
    - ``KGSPIN_BLUEPRINT_ROOT``: the directory holding ``references/`` and ``examples/``;
    - ``KGSPIN_V63_GENRES_DIR`` and ``KGSPIN_V63_FLOWS_DIR``: the genre and flow directories.

    ``python -m kgspin_blueprint env`` prints them as shell ``export`` lines."""
    return {
        "KGSPIN_SCHEMA_ARCHIVE_DIR": str(schemas_dir()),
        "KGSPIN_BLUEPRINT_ROOT": str(root()),
        "KGSPIN_V63_GENRES_DIR": str(genres_dir()),
        "KGSPIN_V63_FLOWS_DIR": str(flows_dir()),
    }
