# kgspin-blueprint

The declarations that the KGSpin engine ([kgspin-core](https://github.com/kgspin/kgspin-core)) executes: the bundle
schema with its full field documentation, the language packs, genres and pipelines a bundle reads, the compiler that
turns a bundle instance into the `bundle.json` the engine loads, and a worked example bundle.

Apache-2.0. Copyright 2026 Pireno, LLC. See [LICENSE](https://github.com/kgspin/kgspin-blueprint/blob/main/LICENSE) and [NOTICE](https://github.com/kgspin/kgspin-blueprint/blob/main/NOTICE).

## Install

Most users should install `kgspin`, which brings in kgspin-core and this package together:

```bash
pip install kgspin
```

Install kgspin-blueprint on its own only when you have a reason: you already run kgspin-core and want only the
bundle data, schemas and linter, or you pin bundle versions separately from the engine.

```bash
pip install kgspin-blueprint               # the schemas, language packs, genres, flows, pipelines, examples, the linter
pip install "kgspin-blueprint[compile]"    # and kgspin-core, which the compiler needs
```

Python 3.11 or later. Tested on macOS (Apple silicon); Linux and Windows should work but are untested end to end.
The package carries this repository's data in the repository's own layout and finds it for you:

```python
import kgspin_blueprint as bp

bp.example_bundle("financial")   # .../kgspin_blueprint/examples/financial.compiled.json
bp.genre_path("sec_filing")        # .../kgspin_blueprint/references/genres/sec_filing.GENRE.yaml
bp.flow_path("fan_out_deep")       # .../kgspin_blueprint/references/flows/fan_out_deep.FLOW.yaml
bp.schema_path("6.3.56")           # .../kgspin_blueprint/references/schemas/v6.3.56.yaml
bp.genres(), bp.flows(), bp.examples()
```

Every path is a real file on disk. In a clone, the same functions return the clone's own files. The
`kgspin-blueprint` command does the same from a shell:

```bash
kgspin-blueprint paths                       # where each kind of file is
eval "$(kgspin-blueprint env)"               # the environment variables a KGSpin consumer reads, set to these paths
kgspin-blueprint lint my-bundle.yaml         # lint a bundle against the schema version it declares
kgspin-blueprint compile --instance my-bundle.yaml --output out/bundle.json
```

kgspin-core checks a bundle's schema version against the schema archive named by `KGSPIN_SCHEMA_ARCHIVE_DIR`;
`kgspin-blueprint env` sets it to the installed archive. A tool that asks for a blueprint checkout directory can be
given `kgspin-blueprint paths`' `root`: it holds `references/` and `examples/` as a clone does.

## What a bundle is

A bundle declares what to extract from a corpus: the entity types and their parents in the NER model's label set,
the relationships between them, the evidence the engine weighs, and the word lists it reads. It is plain YAML, so a
change is reviewed like any other change. The engine reads the compiled form, `bundle.json`, which the compiler
produces from the YAML deterministically: the same instance and packs always compile to the same bytes.

## What is in this repository

```
references/
  schemas/v6.3.56.yaml                 the bundle schema: every field, its type, starting value and documentation
  schemas/v6.3.56.surface.json         the same schema as a flat list of fields, and the experimental ones
  schemas/v6.3.56.entry-grammar.json   the grammar of list entries and references
  schemas/v6.3.54.*                    the same three at 6.3.54, kept as history (a bundle is read at 6.3.56)
  schemas/ea-sidecar-v1.json           the schema of the per-run usage sidecar
  common/linguistic/                   the language packs a bundle includes (global@1.0.0, en@7.0.0, en-defaults@1.1.0)
  common/failure-mode-taxonomy-v3.yaml the failure codes the schema's `failure_modes` cite (definitions only)
  genres/                              genre declarations (SEC filings, news, papers, clinical trials, ...)
  pipelines/                           reference pipeline declarations
  flows/                               the extraction flows a run names (fan_out_*, discovery_*, agentic_*)
  ner_models.yaml, normalizers*.yaml   the registries of NER models and normalizers the compiler checks against
  contracts/core-evidence-families.json   the evidence families the engine declares
  FILE-CHECKSUMS.json                  the sha256 of every shipped file here and under examples/ outside schemas/ and
                                       flows/ (each has its own PUBLIC-CHECKSUMS.json); README files are prose
  beds/lorem/                          the engine's test passages: the lorem bundle (for engine testing, not for
                                       use), its flow, and each passage with its ideal graph
  masterdata/lorem/                    the master-data snapshot pointer the lorem bundle names
  lexicon/wordnet-3.0/                 the WordNet 3.0 ordinary-word list (lemmas per part of speech, exception lists,
                                       the morphology table) an ordinary-word lexicon is built from; its LICENSE
                                       and manifest.json (each file's sha256) beside it
examples/
  twowiki.yaml                         an example bundle for the 2WikiMultiHopQA benchmark
  twowiki.compiled.json                its compiled form, as the engine loads it
  financial.yaml                       an example bundle for US annual reports (SEC 10-K filings)
  financial.compiled.json              its compiled form
schema-src/                            JSON Schemas for the sidecar and the entry grammar
scripts/compiler/                      the compiler and the linter
src/kgspin_blueprint/                  the Python package: finds the data, and the kgspin-blueprint command
docs/                                  the authoring and compilation guides, and the known gaps
tests/                                 the tests that run on this tree
```

Start with [docs/authoring-a-bundle.md](https://github.com/kgspin/kgspin-blueprint/blob/main/docs/authoring-a-bundle.md). The field reference is the schema itself,
[references/schemas/v6.3.56.yaml](https://github.com/kgspin/kgspin-blueprint/blob/main/references/schemas/v6.3.56.yaml): every field carries its documentation there.

## The example bundles

Two compiled examples ship in `examples/`, each beside the YAML it compiles from:

- `twowiki` is a bundle for the 2WikiMultiHopQA benchmark: 9 entity types under the NER model's parent
  labels and 26 relationships, each with its definition, seat types and direction. It declares no anchors, cues or
  master data, so its edges come from the relation model. Its twelve self-reference words (`he`, `she`, `the film`, ...)
  resolve to each passage's subject, only when the run is given each passage's title as its subject.
- `financial` is a finance bundle fitted on public SEC 10-K filings, for documents of the `sec_filing` type;
  `examples/README.md` describes it, and the "Run it on a 10-K you download" section of the
  [demo](https://github.com/kgspin/kgspin-examples/tree/main/extract-demo) runs it on a filing.

Load any `.compiled.json` with kgspin-core, or compile the YAML (below). `examples/README.md` says how each
compiled file relates to its YAML.

## The fields: who sets what

A bundle is one YAML file; the schema, `references/schemas/v6.3.56.yaml`, documents every field it may declare. The
schema declares 398 fields and marks each with who sets it:

| Mark in the schema | Fields | Who sets it | What it is |
|---|---:|---|---|
| `BOOTSTRAP_ONLY` | 159 | a person | Meaning: types, relationships, their definitions, seat types and direction, what the models' labels stand for, the bundle's identity |
| `TUNABLE`, tuning mode `local` or `policy` | 136 | a person | Words and labels: cues, anchors, keywords, stoplists, negation, model labels, self-reference words |
| `TUNABLE`, tuning mode `calibrated` | 46 | measurement | Numbers: evidence weights, confidence floors, thresholds, seat-choice weights, set against graded examples; master growth's thresholds and counts, set against a growth readout |
| `STRUCTURAL`, `DEPLOYMENT` | 17 | set once | Structure: how relationships form, the packs a deployment reads, what a tool stamps |
| `REFERENCE` | 36 | the language packs | Word lists a bundle includes rather than writes (`include: linguistic/en-defaults@1.1.0`) |
| `AGENTIC` | 4 | a person, agentic flows only | Prompt text an LLM-backed flow reads |

| Section | What it declares | Meaning / words (people) | Calibrated | Set once |
|---|---|---:|---:|---:|
| `identity` | name, domain, description, and the schema version the file conforms to | 20 / 0 | 0 | 5 |
| `include` | the language-pack files whose lists the bundle uses | 1 / 0 | 0 | 0 |
| `entry_matching` | how the entries of each kind of token list are compared with the text: match, capitals, the side a negation cue stands on | 0 / 16 | 0 | 0 |
| `ontology` | entity types under the NER model's parent labels: definition, anchors, keywords, stoplist, evidence weights, which spellings of a name are one entity in a document, master growth (experimental) | 33 / 34 | 16 | 1 |
| `relationships` | each relationship: definition, subject and object types, direction, cues and anchors, floor, formation, relationship fields, timeline, the licensing window's four settings and the two licence weights (experimental) | 39 / 48 | 13 | 10 |
| `relationship_defaults` | what every relationship inherits unless it says otherwise: the seat-choice rules and weights, and the precision levers (the generic-word sieve, the licensing window, the citation sieve) | 5 / 27 | 2 | 0 |
| `protagonist` | the passage's subject and the words that refer back to it | 2 / 2 | 0 | 0 |
| `ner_models` | what the NER models' labels mean for the bundle's types; the flow names the models | 4 / 0 | 0 | 0 |
| `relation_model` | the relation model's thresholds and labels per pair; the flow names the model | 0 / 2 | 2 | 0 |
| `tuned_with` | the models that ran while the bundle was tuned; a tuning tool writes it | 0 / 0 | 0 | 1 |
| `vocabulary` | the list fields a bundle may set or include | 32 / 0 | 0 | 0 |
| `identity_resolution` | how a mention is tied to a known entity | 4 / 6 | 12 | 0 |
| `list_vote` | how list members vote on a type | 0 / 1 | 1 | 0 |
| `sections` | per-section toggles of the pipeline | 4 / 0 | 0 | 0 |
| `mentions_record` | the mentions record switch and the detector labels it keeps (experimental) | 3 / 0 | 0 | 0 |
| `compound_formation`, `embedded_master_factors`, `scenarios` | finer controls of formation, master data and scenarios | 12 / 0 | 0 | 0 |

The `linguistic_packs` section holds the 36 pack lists, and `agentic` holds 3 of the 4 prompt fields. 49 fields and
keys are experimental: the fields 6.3.49 adds, the timeline 6.3.51 adds, the four settings of the licensing window
6.3.52 declares and the two licence weights 6.3.53 adds (the window's settings and its weight at both levels a bundle writes them), the sentence window and its `sentence_distance` weight (see
[docs/authoring-a-bundle.md](https://github.com/kgspin/kgspin-blueprint/blob/main/docs/authoring-a-bundle.md#experimental-fields)): the schema marks them, a bundle uses them or
leaves them out, and they may change in a later schema version. A starting
bundle carries its numbers at their declared starting values (`lineage: bootstrap`), and the compile says so.

Every setting is written in the bundle. The schema marks a field a bundle must write with `required:` and states, as
`bootstrap:`, the value to start from. The compiler refuses a bundle that leaves one out and names it; neither it nor
the engine supplies a value. `python -m scripts.compiler.fill FILE.yaml` writes the missing ones into a bundle source
or a flow, and prints them.

## Failure codes

Many tunable fields in the schema carry `failure_modes`, naming the failure codes the field is a remedy for
(`FN-MEN-MISSED`, `FP-PRD-SENSE`, ...), by the edit that cures them. An edit that lets more through (a weight raised, a
floor lowered, a cue added, a check turned off) cures a missing fact; an edit that holds more back (a floor, a margin
or a penalty raised, a stoplist entry added, a check turned on) cures a false one. The codes are defined in
`references/common/failure-mode-taxonomy-v3.yaml`: a vocabulary for classifying extraction misses (`FN`, something
the text expresses is missing) and false edges or entities (`FP`, something the text does not support), by the stage
of reading where it goes wrong (layout, orthography, segmentation, mention, span, category, reference, grounding,
predication, argument, attribute, tense, polarity). The file holds definitions only: which edit to a bundle
addresses a mode is not part of it.

## Checking a bundle

```bash
python -m scripts.compiler.conformance examples/twowiki.yaml
python -m scripts.compiler.conformance examples/financial.yaml
```

Installed, the same linter is `kgspin-blueprint lint <bundle.yaml>`.

The linter reads the schema version the bundle declares and reports every finding, one per line (`ERROR`, `WARN`,
`DEFER`); it exits 1 when any is an error. It catches a key the schema does not declare (a misspelled field), a
value of the wrong shape or outside its declared range, and a header out of order.

The linter and the compiler run one check: the compiler runs the linter's check first and refuses the bundle
(`compile.check`, exit 2) on any `ERROR` it finds, quoting each finding as the linter prints it, and the linter also
runs the compiler's later stages without writing anything and reports what they refuse as an `ERROR` (exit 1). A
bundle one of them refuses, the other refuses too; a `WARN` is a warning in both. A key the schema does not declare
is an error at any depth (`key.undeclared`), naming the full key path and the schema version. A retired or renamed key (for example
`symmetric`, replaced by `direction`) is refused the same way; the message says what replaced it. The keys an
author names, such as entity types, relationship names and list names, are the ones the schema declares as open:
a `<WILDCARD>` slot (the name must fit the slot's key domain) or a `map <KEY> -> <VALUE>` slot. A slot typed
`map <KEY> in key_lists.<list> -> <VALUE>` takes only the members of that list in the schema's `key_lists:` (the seat
signals of `seat_choice.weights`, the evidence families of `evidence_weights`).

The compiler also refuses, naming the field, a key the declared schema version does not have yet, a per-type map
keyed by a type outside the relationship's seats, a model label without a declared parent, and an include it cannot
resolve. It warns,
without refusing, when a type or relationship has nothing in the bundle that can evidence it and when every number is
still a starting value.

**Known gaps, open for contributors:**

- [Undeclared relationship type](https://github.com/kgspin/kgspin-blueprint/blob/main/docs/known-gaps.md#undeclared-relationship-type): a relationship that names an entity type the bundle does not declare is
  accepted by both the linter and the compiler's checks.
- [Borrowed cue](https://github.com/kgspin/kgspin-blueprint/blob/main/docs/known-gaps.md#borrowed-cue): a cue under a relationship it does not mean (for example `married` under
  `directed_by`) is accepted; nothing compares a cue's words with its relationship.

## Compiling a bundle

The compiler is `scripts/compiler/compile.py`:

```bash
python -m scripts.compiler.compile --instance examples/twowiki.yaml --output /tmp/twowiki/bundle.json
```

Installed, the same compiler is `kgspin-blueprint compile --instance <bundle.yaml> --output <bundle.json>`, with the
same options. A compile from the installed package and one from a clone give the same bytes.

From schema 6.3.47 the compiler resolves a bundle's `include:` lists with kgspin-core's list layer. It uses
the kgspin-core installed in your environment (the `compile` extra, or see "Develop and test") and records that engine's version, and
its commit when the install recorded one, in the compiled bundle's `compile_provenance.engine`. `lint` and `compile`
take the same inputs: the bundle, the schema version it declares and the engine above. Neither has an option to name
another schema or engine.

## Walkthrough: change one word and see what it does

The demo `extract-demo/` in [kgspin-examples](https://github.com/kgspin/kgspin-examples) extracts a
graph from eight passages with the self-reference example and scores it. Steps 1 and 2 run in this repository;
steps 3 to 5 in `extract-demo/` of a kgspin-examples checkout beside it, with `python` the interpreter
of a kgspin-core checkout beside both (after `uv sync` in it: `../../kgspin-core/.venv/bin/python`), as that demo's
README sets out. On the first run, add `--allow-model-download` to `extract`.

1. **Remove a self-reference word.** In `examples/twowiki.yaml`, under `protagonist.self_reference`,
   delete the line `- he` from `tokens`, so "He" no longer stands for the passage's subject (the demo's
   `edits/remove-he.diff`).
   Check it: `python -m scripts.compiler.conformance examples/twowiki.yaml` prints `0 error(s)`.

   Adding a `cues` block to a relationship is not enough on its own: the engine scores the block only on a
   relationship that also sets `formation.type_signature: true`, `formation.list_unit_claim: true` or
   `formation.object_seat: typed_offerings_in_span`,
   and it refuses to load a compiled bundle with a `cues` block it cannot score. The linter reports such a block as
   an error and the compiler refuses it (`cue_block_unread_by_any_flow`).

2. **Compile.**

   ```bash
   python -m scripts.compiler.compile --instance examples/twowiki.yaml --output out/bundle.json
   ```

   The summary shows the change (`self_reference 11 tokens`).

3. **Run** the demo with the shipped bundle and with yours:

   ```bash
   python demo.py extract --bundle <blueprint>/examples/twowiki.compiled.json --out graph.json
   python demo.py extract --bundle <blueprint>/out/bundle.json --out graph-edited.json
   ```

4. **Diff the graphs:** `python demo.py diff graph.json graph-edited.json` prints the edges added and removed: five
   edges read from a sentence that calls its subject "He" are removed (`0 added, 5 removed, 49 unchanged`). To see
   one of them with its sentence and the span marked: `python demo.py show-edge <id> graph.json`.

5. **Score both:** `python demo.py score graph.json` and `python demo.py score graph-edited.json` give precision,
   recall and F1 against the demo's answer key (`gold-exhaustive.json`; see its NOTE): precision 0.673 and recall
   0.653 become 0.702 and 0.612. These are training passages: the numbers show how the change moves the graph, not a
   benchmark result.

## Develop and test

From a clone, with [uv](https://docs.astral.sh/uv/):

```bash
uv sync
uv run pytest -q
```

uv installs kgspin-core 0.3.3 and the two packages it needs at exact versions from PyPI (`[tool.uv]` in
`pyproject.toml`). With pip, `python -m pip install -e ".[dev]"`, then `python -m pytest -q tests`.

The tests are the compiler's and the linter's: `tests/test_shipped_bundles.py` compiles and lints the four shipped
bundles, and checks that a fresh compile of each is byte for byte its shipped compiled file; the other tests check
what the two commands refuse. A compiled file
records the installed kgspin-core's version, and its commit when it was installed from a git URL, so the
byte-for-byte checks pass only with the engine the shipped files name (kgspin-core 0.3.3, installed with no commit
record).

`tests/test_wheel_install.py` builds the sdist and wheel, installs the wheel with the engine in a new virtual
environment, and checks that the installed compiler compiles the three example bundles to the same bytes as the
clone. It is slow, so it runs only when asked: `KGSPIN_BLUEPRINT_WHEEL_TEST=1 uv run pytest -q tests/test_wheel_install.py`.

## Third-party data

The language packs, and the compiled examples that carry their lists, hold values derived from the GLEIF Entity
Legal Forms list (ISO 20275, CC0), filtered with WordNet 3.0 (the WordNet licence), and from Faker (MIT). The attributions and licence
texts are in [NOTICE](https://github.com/kgspin/kgspin-blueprint/blob/main/NOTICE).

## How this project is built

This project is built with AI-assisted development, using an agentic workflow.

## Contact

Security reports: security@kgspin.pro (see [SECURITY.md](https://github.com/kgspin/kgspin-blueprint/blob/main/SECURITY.md)). Everything else: info@kgspin.pro.
Contributions: see [CONTRIBUTING.md](https://github.com/kgspin/kgspin-blueprint/blob/main/CONTRIBUTING.md). Changes: [CHANGELOG.md](https://github.com/kgspin/kgspin-blueprint/blob/main/CHANGELOG.md).
