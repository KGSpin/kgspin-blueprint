# Compilation

The engine does not read a bundle's YAML. It reads the compiled bundle, `bundle.json`, which
`scripts/compiler/compile.py` produces from an instance:

```bash
python -m scripts.compiler.compile --instance <instance>.yaml --output <dir>/bundle.json
```

## What the compile does

1. **Validates** the instance against the schema its `identity.bundle_schema_version` names
   (`references/schemas/v<version>.yaml`) and refuses a field the schema does not declare, a deprecated field, or a
   value of the wrong type, with a message that names the field. This is the linter's own check, run first: the
   compile refuses (`compile.check`) on every `ERROR` the linter reports, with the linter's text, and the linter runs
   the compile's later stages too, so the two refuse the same bundles. A key the schema does not declare is refused
   at any depth (`key.undeclared`, with the full key path).
2. **Resolves includes and references.** `include:` lists and `{ref}` entries are expanded from the language packs
   under `references/common/linguistic/`; the instance keeps its references, and the compiled file carries the
   expanded lists. A `master_data` reference must pin a snapshot by hash (`master/<domain>/<set>@sha256-<64 hex>`):
   the compile checks it against the snapshot pointer `references/masterdata/<domain>/snapshots/<id>.manifest.json`
   and records the pointer's sha256 in `compile_provenance.master_snapshots`. A reference to `@current` is refused.
3. **Refuses what is not written.** A field the schema marks `required:` and the instance leaves out stops the
   compile, which names every such field; nothing is filled in. `python -m scripts.compiler.fill` writes the schema's
   starting values into the source. The labels `ner_models.label_map` names are checked against `references/ner_models.yaml` and the evidence families against
   `references/contracts/core-evidence-families.json`.
4. **Writes** one JSON file. The compile is deterministic: no clock is read, and `compile_provenance` records a
   digest of the inputs (the instance text and each included pack file with its sha256), so the same inputs always
   give the same bytes and two compiled bundles can be compared.

## Which engine

From schema 6.3.47 the compile resolves includes with kgspin-core's list layer. By default it imports the
kgspin-core installed in the environment and records it in `compile_provenance.engine` (`package`, `version`, and
`commit` when the install recorded one), so a reader can see which engine resolved the lists. There is no command-line
option to require an engine or a schema: `lint` and `compile` read the same schema (the version the bundle declares)
and the same engine, so they cannot disagree about which files a bundle was judged against.

To compile against a kgspin-core checkout instead of the installed one, set `KGSPIN_BLUEPRINT_CORE_PINS` to a YAML
file that lists pins, one mapping per repository:

```yaml
- {repo: kgspin-core, sha: <full commit>}                         # the build pin: the one entry without `for`
- {repo: kgspin-core, sha: <commit>, for: <what it is for>}       # other entries are ignored here
```

The compile then imports kgspin-core from a checkout of that commit: the entry's `checkout` directory when it names
one. Without `checkout`, a compiler run from a checkout of this repository looks for `kgspin-core-wt-<first 7
characters of the commit>` beside that checkout; an installed package has no repository beside it, so there the pin
must name `checkout`. The compile refuses when the file named does not exist, when no build pin is listed, when an
installed package's pin names no `checkout`, or when the checkout is not at the pinned commit. Without the variable,
the installed kgspin-core is used.

## Using a compiled bundle

kgspin-core loads `bundle.json` directly. A compiled bundle carries `bundle_schema_version` and `artifact_format`,
so a reader can check it is reading the version it expects.
