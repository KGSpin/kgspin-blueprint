# Changelog

All notable changes to kgspin-blueprint are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

## [0.2.1] - 2026-12-14

### Changed

- Removed internal references from comments, documentation, compiler and linter messages, and the descriptive text
  of `references/normalizers.yaml`. Messages now state the rule they enforce. No compiled bundle, schema or language
  pack changes.

## [0.2.0] - 2026-12-12

### Added

- kgspin-blueprint is an installable Python package, `kgspin_blueprint`: `pip install kgspin-blueprint` installs the
  bundle schemas, language packs, genres, flows, pipelines, registries and example bundles as package data, with the
  compiler and linter. The data keeps the repository's layout inside the package; in a source checkout the same API
  reads the repository in place.
- A small API to locate the data: `root()`, `schemas_dir()`, `schema_path(version)`, `linguistic_dir()`,
  `genres_dir()`, `genre_path(name)`, `flows_dir()`, `flow_path(name)`, `pipelines_dir()`, `pipeline_path(name)`,
  `examples_dir()`, `example_bundle(name, compiled=True)`, the listings `genres()`, `flows()`, `pipelines()`,
  `examples()`, `schema_versions()`, and `environment()`, the environment variables a KGSpin consumer reads
  (`KGSPIN_SCHEMA_ARCHIVE_DIR` for kgspin-core's schema-version gate, among others) set to the installed paths.
- The `kgspin-blueprint` command (also `python -m kgspin_blueprint`): `paths`, `env`, `compile`, `lint`, `version`.
- The `compile` extra installs the engine the compiler needs: `pip install "kgspin-blueprint[compile]"`.
- A release workflow: a `v*` tag builds the sdist and wheel, checks them and, after approval on
  the `pypi` environment, uploads them to PyPI with trusted publishing.
- A test that builds the distributions, installs the wheel in a new virtual environment and compiles the three
  example bundles byte-identically to a compile from the source checkout.

### Changed

- The finance example bundle is now named `financial` (`examples/financial.v6.3.48.yaml` and its compiled form),
  matching the bundle's own name; it was `finance-10k`. The bundle's content is unchanged.
- The build backend is hatchling, and the published metadata names no direct URL or git reference (a package index
  refuses them). kgspin-core is a requirement of the `compile` extra (`kgspin-core>=0.3.0,<0.4`) instead of a direct
  git dependency; `uv sync` still takes the KGSpin packages from their repositories at release tags.
- The linter reports, and the compiler refuses, a `cues` block on a relationship that arms no scoring seat
  (`cue_block_unread_by_any_flow`, schema 6.3.27 on). kgspin-core already refused to load such a bundle.
- `--require-engine <commit>` checks the commit recorded by the installed kgspin-core instead of a checkout on disk.

### Fixed

- The compiler's modules import each other relatively when they are part of a package, so an installed compiler
  never puts a top-level `scripts` package on the import path.
- A bundle carrying a sensitivity stamp, checked where no sensitivity-arm registry is present, is refused with a
  named finding instead of failing with `ModuleNotFoundError`.

## [0.1.0] - 2026-12-08

First public release: the bundle schema 6.3.48 with its field documentation, the language packs, genres, flows and
pipelines, the compiler and linter, and three example bundles.

[0.2.1]: https://github.com/kgspin/kgspin-blueprint/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/kgspin/kgspin-blueprint/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kgspin/kgspin-blueprint/releases/tag/v0.1.0
