# Changelog

All notable changes to kgspin-blueprint are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Added

- The lorem bed, `references/beds/lorem/`: a made-up domain for engine testing, not for use. It holds the lorem
  bundle and its compiled form, its flow and genre, its master-data records, `manifest.json` (every field of the
  bundle and the passages that exercise it), and the test passages, each with the fields it exercises and an ideal
  graph written by hand. kgspin-core's engine-contract tests read it at a pinned commit.
- `references/masterdata/lorem/snapshots/`: the master-data snapshot pointer the lorem bundle names.
- `references/lexicon/wordnet-3.0/`: the WordNet 3.0 ordinary-word list, with its LICENSE and the sha256 of each
  file; the lorem check reads it by default.
- `scripts/beds/lorem_manifest.py` builds or checks the bed's `manifest.json`; `tests/test_lorem_bed.py` checks
  the bed is complete, current and reproducible.

### Changed

- `scripts/v63/bed_manifest.py`: an instance that declares `identity.kind: conformance_bed` at schema 6.3.46 or later
  lists its anchor and precision blocks as typed leaves, and a cue token's `weight` under the slot
  `.../cues/tokens/weight`. Every other instance, the three examples included, gets the same fields as before.
- The uv overrides name kgspin-core 0.3.2, kgspin-errors 0.1.1 and kgspin-interface 0.59.1.

## [0.2.1] - 2026-12-14

Schema 6.3.48 is the first public schema of record. This release removes what only served older schema versions,
removes internal references from the text, and adds the failure-code definitions. The three example bundles compile
and lint to the same bytes as in 0.2.0, and no language pack, flow, genre or pipeline file changed.

### Removed

- Schema 6.3.27: `references/schemas/v6.3.27.yaml` is no longer shipped. `schema_versions()` returns only `6.3.48`,
  and `schema_path("6.3.27")` raises `BlueprintDataError`.
- Every migration step below 6.3.48. `scripts/v63/migration.py` keeps the mechanism for steps after 6.3.48 (none
  ships yet); asked for an older step it says the bundle is rebuilt on the current schema, and asked for 6.3.48 it
  says there is nothing to migrate.
- The migration options `--linguistic-packs` and `--include`, the `apply_step` keywords `linguistic_packs` and
  `include`, and the constants `MOVE_VERSION`, `INCLUDE_SUCCESSORS`, `LEGACY_REF_PREFIX`, `LEGACY_REF_PREFIXES` and
  `PACK_LIST_VERSION` of `scripts/v63/migration.py`.
- In the compiler, the code paths for bundles below 6.3.47 (a single pinned language pack, the 6.3.44 pack list,
  and the pack-block receipt selection), and the functions only they called: `include_pack_vocabulary`,
  `archived_release_of` and `declares_v636` of `scripts/v63/compile_v63.py`.
- The compiler options `--pack`, `--pack-receipt`, `--candidate-packs` and `--pack-list-root`, and the
  `compile_instance` arguments `pack_path` (it was the second positional argument), `pack_receipt`,
  `pack_receipt_path`, `allow_candidate_packs` and `pack_list_root`. None of them did anything for a 6.3.47 or newer
  bundle in 0.2.0 either. `CompileResult.pack_receipt` is gone with them.
- `scripts/v63/receipt_provenance.py`, `scripts/v63/pack_release.py` and `scripts/v63/pack_blocks.py` (nothing
  reachable imported them), the R&D emitter's `pack_receipt` argument, and the functions only the removed compiler
  paths called: in `pack_list.py` everything but `uses_pack_list`; `cues.ref_blocks`, `cues.doubly_declared_marks`,
  `later_slots.required_pack_blocks` and `master_ref.NOTE`.
- `scripts/v63/selfref.py`, the linter's self-reference shape check that only ran below 6.3.47 and read a contract
  file the package does not ship, and `patterns.lint_block` with its pack loading (it resolved a pack name the
  shipped packs do not use).
- The R&D emitter's `--pack` option and `emit(pack=...)` (its default named a file the package does not ship, and
  the pack was only quoted in the receipt) and the spec key `pack_repin` (it re-pinned `identity.linguistic_pack`,
  which a 6.3.48 bundle may not carry); a spec that declares `pack_repin` is refused.
- The bed-manifest tool's edit-spec arm form (`edit.yaml`): it needed a module the package does not ship.
- Seven rows of the schema's `compiled_shape` table: `linguistic_pack`, `identity.linguistic_pack`,
  `linguistic_pack.attributes`, `linguistic_packs`, `identity.linguistic_packs`, `compile_provenance.pack_digests`
  and `linguistic_packs.sources`. A 6.3.48 artifact carries no included pack and no pack pin (the compiler refuses
  both pin keys), and kgspin-core refuses an artifact that does.
- `bed_manifest`'s default pack file (`references/common/en-linguistic-v6.yaml`, not shipped): a `{ref:}` token
  that needs a pack is now refused by name instead of failing on the missing file.

### Changed

- Every command that reads a bundle refuses one that declares a schema version below 6.3.48: the compiler and the
  linter, the surface check (`scripts/v63/surface.py`), the bed-manifest tool and the NER-model check. The compiler
  and the linter refuse a bundle below 6.3.48, by name and before any
  other check, with `compile.schema_version.older` / `lint.schema_version.older`: "this package reads bundles
  at schema 6.3.48 or newer; an older bundle is rebuilt on the current schema". A bundle with no valid
  `bundle_schema_version` gets `compile.schema_version.invalid` / `lint.schema_version.invalid` instead; the
  linter used to exit 2 asking for `--schema`, and now exits 1 with that error. Both read the version the same way
  (`identity.bundle_schema_version`, else a top-level `bundle_schema_version`).
- The 6.3.48 schema files were re-issued: documentation text changed (rulings, read-site notes, reader
  descriptions and comments that named internal records; the retired `identity.linguistic_pack(s)` texts), and the
  seven `compiled_shape` rows above were removed; no field, type, default or allowed value changed. Their sha256 therefore
  differ from 0.2.0: `v6.3.48.yaml` fa6e9d9f318b9d73d6f6bcdd942d2f8dd5d4d9acedda2e12f919921a4e3b1e15 is now
  f0329576246bf35547ebdfd5fbc9f9f34f7bb4c55fa7d0039b9ce99f4613eedb, and `v6.3.48.surface.json`
  b250ca0aa50571b7aa139e19b046863dd65e41cef83ceb0d7bb4e683f658e95c is now
  b8a091b5afe590ea0451c3535a728eb86dc0259fc8a314b4c36a7d694aa974e7. `v6.3.48.entry-grammar.json`
  names the new hashes in its provenance and so moved too. From this release on, a published schema version's files
  are never edited; `PUBLIC-CHECKSUMS.json` declares every hash (now including `ea-sidecar-v1.json`) and a test
  checks each.
- The usage sidecar schema (`schema-src/ea-sidecar.schema.json`, `references/schemas/ea-sidecar-v1.json`) was
  reworded the same way; its `x-generated.source_sha256` is updated.
- `references/contracts/core-evidence-families.json` is re-taken from public kgspin-core 0.3.2. Family, detector and
  relationship-source names are unchanged; descriptions are in core's words.
- Compiling against a kgspin-core checkout instead of the installed engine is now switched on by the environment
  variable `KGSPIN_BLUEPRINT_CORE_PINS`, naming a pins file (see "Which engine" in `docs/compilation.md`); the
  module's `PINS_FILE` is `None` by default. Before, a pins file at a fixed path inside the repository switched it on
  by being present, and the checkout was looked for in a fixed directory under the home directory. Now the checkout
  is the pin's `checkout` directory, or, in a repository checkout only, `kgspin-core-wt-<commit>` beside the
  repository; an installed package needs `checkout`. A named pins file that does not exist is refused.
- The linter refuses a retired key the schema still lists as a slot (`identity.linguistic_pack`,
  `identity.linguistic_packs`) with the compiler's message, where it used to accept it.
- `bed_manifest check` requires `--manifest` (the package ships no `references/beds/`, so the default path never
  existed), and `ner_models check` reports a file that is not a mapping as REFUSED instead of failing with a
  traceback.
- `scripts/v63/legal_form_packs.py` requires `--curation` (its curation directory) and `--log` (its build-log path).
  Its recorded disables file is `recorded-disables.yaml`, and each entry's `ledger` key is now `record`.
- The research-and-development emitters look for their receipts under `docs/receipts/` (they looked under
  a directory the package does not ship).
- The version is written once, as `__version__` in `src/kgspin_blueprint/__init__.py`; `pyproject.toml` reads it,
  and the release workflow's tag check reads it through `.github/scripts/package_version.py`.
- `--rd-pack-block` (and `compile_instance(rd_pack_blocks=...)`) records the named blocks in
  `compile_provenance.rd_pack_blocks` and does nothing else: a bundle at 6.3.48 includes no pack, so no block is
  inlined and the domain_version is not checked by the compiler. The help and documentation said otherwise; this was
  already the behaviour for a 6.3.47 or newer bundle in 0.2.0.
- Comments, documentation, and compiler and linter messages no longer cite internal records; messages state the rule
  they enforce.

### Added

- Failure-code definitions: `references/common/failure-mode-taxonomy-v3.yaml` defines every failure code the schema's
  `failure_modes` cite, 44 codes by stage and direction: a vocabulary for classifying extraction misses and false
  edges or entities. Definitions only; which edit addresses a code is not part of the file. A test holds every code
  the schema cites to a definition.
- `references/FILE-CHECKSUMS.json`: the sha256 of every shipped file under `references/` and `examples/` that no other
  checksum file declares (genres, language packs, pipelines, contracts, the example bundles and their compiled forms,
  the failure codes).
- Tests that check every declared sha256 against its file: the schema archive, the flow checksums, the genre hashes
  the grandfathered normalizers pin, the compiled bundles' hashes stated in `examples/README.md`, and
  `references/FILE-CHECKSUMS.json`. Each checksum file must also name every file shipped in the folders it covers
  (README files aside; OS files such as `.DS_Store` are ignored), so a stray undeclared file fails a test.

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
