# Compilation

The engine does not read a bundle's YAML. It reads the compiled bundle, `bundle.json`, which
`scripts/v63/compile_v63.py` produces from an instance:

```bash
python -m scripts.v63.compile_v63 --instance <instance>.yaml --output <dir>/bundle.json
```

## What the compile does

1. **Validates** the instance against the schema its `identity.bundle_schema_version` names
   (`references/schemas/v<version>.yaml`) and refuses a field the schema does not declare, a deprecated field, or a
   value of the wrong type, with a message that names the field.
2. **Resolves includes and references.** `include:` lists and `{ref}` entries are expanded from the language packs
   under `references/common/linguistic/`; the instance keeps its references, and the compiled file carries the
   expanded lists.
3. **Fills defaults** the schema declares for fields the instance leaves out, and checks the declared NER model
   against `references/ner_models.yaml` and the evidence families against
   `references/contracts/core-evidence-families.json`.
4. **Writes** one JSON file. The compile is deterministic: no clock is read, and `compile_provenance` records a
   digest of the inputs (the instance text and each included pack file with its sha256), so the same inputs always
   give the same bytes and two compiled bundles can be compared.

## Which engine

From schema 6.3.47 the compile resolves includes with kgspin-core's list layer. By default it imports the
kgspin-core installed in the environment and records it in `compile_provenance.engine` (`package`, `version`, and
`commit` when the install recorded one). `--require-engine <commit>` compiles only when that installed kgspin-core
was installed from that exact commit (an install from its git repository records it) and refuses otherwise.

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
