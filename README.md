# kgspin-blueprint

The declarations that the KGSpin engine ([kgspin-core](https://github.com/kgspin/kgspin-core)) executes: the bundle
schema with its full field documentation, the language packs, genres and pipelines a bundle reads, the compiler that
turns a bundle instance into the `bundle.json` the engine loads, and a worked example bundle.

Apache-2.0. Copyright 2026 Pireno, LLC. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

## What a bundle is

A bundle declares what to extract from a corpus: the entity types and their parents in the NER model's label set,
the relationships between them, the evidence the engine weighs, and the word lists it reads. It is plain YAML, so a
change is reviewed like any other change. The engine reads the compiled form, `bundle.json`, which the compiler
produces from the YAML deterministically: the same instance and packs always compile to the same bytes.

## What is in this repository

```
references/
  schemas/v6.3.48.yaml                 the bundle schema: every field, its type, default and documentation
  schemas/v6.3.48.surface.json         the same schema as a flat list of fields
  schemas/v6.3.48.entry-grammar.json   the grammar of list entries and references
  schemas/ea-sidecar-v1.json           the schema of the per-run usage sidecar
  common/linguistic/                   the language packs a bundle includes (global@1.0.0, en@7.0.0, en-defaults@1.1.0)
  genres/                              genre declarations (SEC filings, news, papers, clinical trials, ...)
  pipelines/                           reference pipeline declarations
  flows/                               the extraction flows a run names (fan_out_*, discovery_*, agentic_*)
  ner_models.yaml, normalizers*.yaml   the registries of NER models and normalizers the compiler checks against
  contracts/core-evidence-families.json   the evidence families the engine declares
examples/
  twowiki.v6.3.48.yaml                 an example bundle for the 2WikiMultiHopQA benchmark
  twowiki.v6.3.48.compiled.json        its compiled form, as the engine loads it
  twowiki-sr.v6.3.48.yaml              the same bundle with twelve self-reference words
  twowiki-sr.v6.3.48.compiled.json     its compiled form
  finance-10k.v6.3.48.yaml             an example bundle for US annual reports (SEC 10-K filings)
  finance-10k.v6.3.48.compiled.json    its compiled form
schema-src/                            JSON Schemas for the sidecar and the entry grammar
scripts/v63/, scripts/masterdata/      the compiler and the validators it runs
docs/                                  the authoring and compilation guides, and the known gaps
tests/                                 the tests that run on this tree
```

Start with [docs/authoring-a-bundle.md](docs/authoring-a-bundle.md). The field reference is the schema itself,
[references/schemas/v6.3.48.yaml](references/schemas/v6.3.48.yaml): every field carries its documentation there.

## The example bundles

Three compiled examples ship in `examples/`, each beside the YAML it compiles from:

- `twowiki.v6.3.48` is the bundle the 2WikiMultiHopQA benchmark ran: 9 entity types under the NER model's parent
  labels and 26 relationships, each with its definition, seat types and direction. It declares no anchors, cues or
  master data, so its edges come from the relation model.
- `twowiki-sr.v6.3.48` is the same bundle plus twelve self-reference words (`he`, `she`, `the film`, ...) that resolve
  to each passage's subject. They resolve only when the run is given each passage's title as its subject.
- `finance-10k.v6.3.48` is a finance bundle fitted on public SEC 10-K filings, for documents of the `sec_filing` type;
  `examples/README.md` describes it, and the "Run it on a 10-K you download" section of the
  [demo](https://github.com/kgspin/kgspin-examples/tree/main/extract-demo) runs it on a filing.

Load any `.compiled.json` with kgspin-core, or compile the YAML (below). `examples/README.md` says how each
compiled file relates to its YAML.

## The fields: who sets what

A bundle is one YAML file; the schema, `references/schemas/v6.3.48.yaml`, documents every field it may declare. The
schema declares 259 fields and marks each with who sets it:

| Mark in the schema | Fields | Who sets it | What it is |
|---|---:|---|---|
| `BOOTSTRAP_ONLY` | 118 | a person | Meaning: types, relationships, their definitions, seat types and direction, the bundle's identity |
| `TUNABLE`, tuning mode `local` or `policy` | 60 | a person | Words and labels: cues, anchors, keywords, stoplists, negation, model labels, self-reference words |
| `TUNABLE`, tuning mode `calibrated` | 22 | measurement | Numbers: evidence weights, confidence floors, thresholds, seat-choice weights, set against graded examples |
| `STRUCTURAL`, `DEPLOYMENT` | 19 | set once | Structure: the NER model, how relationships form, the packs a deployment reads |
| `REFERENCE` | 36 | the language packs | Word lists a bundle includes rather than writes (`include: linguistic/en-defaults@1.1.0`) |
| `AGENTIC` | 4 | a person, agentic flows only | Prompt text an LLM-backed flow reads |

| Section | What it declares | Meaning / words (people) | Calibrated | Set once |
|---|---|---:|---:|---:|
| `identity` | name, domain, description, and the schema version the file conforms to | 20 / 0 | 0 | 5 |
| `include` | the language-pack files whose lists the bundle uses | 1 / 0 | 0 | 0 |
| `ontology` | entity types under the NER model's parent labels: definition, anchors, keywords, stoplist, evidence weights | 8 / 12 | 4 | 1 |
| `relationships` | each relationship: definition, subject and object types, direction, cues and anchors, floor, formation | 30 / 36 | 12 | 10 |
| `relationship_defaults` | what every relationship inherits unless it says otherwise: the seat-choice rules and weights | 6 / 2 | 1 | 0 |
| `protagonist` | the passage's subject and the words that refer back to it | 2 / 2 | 0 | 0 |
| `ner_models` | the NER model the bundle is written for, and how its labels map | 1 / 0 | 0 | 3 |
| `relation_model` | the relation model's thresholds and labels per pair | 3 / 2 | 2 | 0 |
| `vocabulary` | the list fields a bundle may set or include | 26 / 0 | 0 | 0 |
| `identity_resolution` | how a mention is tied to a known entity | 4 / 4 | 2 | 0 |
| `list_vote` | how list members vote on a type | 0 / 1 | 1 | 0 |
| `sections` | per-section toggles of the pipeline | 4 / 0 | 0 | 0 |
| `compound_formation`, `embedded_master_factors`, `scenarios`, `gliner_label_mode`, `gliner_label_aliases` | finer controls of formation, master data, scenarios and the label set | 13 / 1 | 0 | 0 |

The `linguistic_packs` section holds the 36 pack lists, and `agentic` holds 3 of the 4 prompt fields. A starting
bundle carries its numbers at their declared starting values (`lineage: bootstrap`), and the compile says so.

## Checking a bundle

```bash
python -m scripts.v63.conformance examples/twowiki.v6.3.48.yaml
python -m scripts.v63.conformance examples/finance-10k.v6.3.48.yaml
```

The linter reads the schema version the bundle declares and reports every finding, one per line (`ERROR`, `LEGACY`,
`WARN`, `DEFER`); it exits 1 when any is an error. It catches a key the schema does not declare (a misspelled field), a
value of the wrong shape or outside its declared range, a retired key with what replaced it, and a header out of
order.

The compiler runs its own checks and refuses, naming the field, a retired or renamed key (for example `symmetric`,
replaced by `direction`), a key the declared schema version does not have yet, a per-type map keyed by a type outside
the relationship's seats, a model label without a declared parent, and an include it cannot resolve. It warns,
without refusing, when a type or relationship has nothing in the bundle that can evidence it and when every number is
still a starting value.

**Known gaps, open for contributors:**

- [BUG-1062](docs/known-gaps.md#bug-1062): a relationship that names an entity type the bundle does not declare is
  accepted by both the linter and the compiler's checks.
- [BUG-1063](docs/known-gaps.md#bug-1063): a cue under a relationship it does not mean (for example `married` under
  `directed_by`) is accepted; nothing compares a cue's words with its relationship.

## Compiling a bundle

The compiler is `scripts/v63/compile_v63.py`:

```bash
python -m scripts.v63.compile_v63 --instance examples/twowiki.v6.3.48.yaml --output /tmp/twowiki/bundle.json
```

From schema 6.3.47 the compiler resolves a bundle's `include:` lists with kgspin-core's list layer. It uses
the kgspin-core installed in your environment (see "Install and test") and records that engine's version, and
its commit when the install recorded one, in the compiled bundle's `compile_provenance.engine`. With
`--require-engine <commit>` the compile refuses unless that installed kgspin-core was installed from exactly that
commit.

## Walkthrough: change one word and see what it does

The demo `extract-demo/` in [kgspin-examples](https://github.com/kgspin/kgspin-examples) extracts a
graph from eight passages with the self-reference example and scores it. Steps 1 and 2 run in this repository;
steps 3 to 5 in `extract-demo/` of a kgspin-examples checkout beside it, with `python` the interpreter
of a kgspin-core checkout beside both (after `uv sync` in it: `../../kgspin-core/.venv/bin/python`), as that demo's
README sets out. On the first run, add `--allow-model-download` to `extract`.

1. **Remove a self-reference word.** In `examples/twowiki-sr.v6.3.48.yaml`, under `protagonist.self_reference`,
   delete the line `- he` from `tokens`, so "He" no longer stands for the passage's subject (the demo's
   `edits/remove-he.diff`).
   Check it: `python -m scripts.v63.conformance examples/twowiki-sr.v6.3.48.yaml` prints `0 error(s)`.

   Adding a `cues` block to a relationship is not enough on its own: the engine scores the block only on a
   relationship that also sets `formation.type_signature: true` or `formation.object_seat: typed_offerings_in_span`,
   and it refuses to load a compiled bundle with a `cues` block it cannot score. The linter reports such a block as
   an error and the compiler refuses it (`cue_block_unread_by_any_flow`).

2. **Compile.**

   ```bash
   python -m scripts.v63.compile_v63 --instance examples/twowiki-sr.v6.3.48.yaml --output out/bundle.json
   ```

   The summary shows the change (`self_reference 11 tokens`).

3. **Run** the demo with the shipped bundle and with yours:

   ```bash
   python demo.py extract --bundle <blueprint>/examples/twowiki-sr.v6.3.48.compiled.json --out graph.json
   python demo.py extract --bundle <blueprint>/out/bundle.json --out graph-edited.json
   ```

4. **Diff the graphs:** `python demo.py diff graph.json graph-edited.json` prints the edges added and removed: five
   edges read from a sentence that calls its subject "He" are removed (`0 added, 5 removed, 49 unchanged`). To see
   one of them with its sentence and the span marked: `python demo.py show-edge <id> graph.json`.

5. **Score both:** `python demo.py score graph.json` and `python demo.py score graph-edited.json` give precision,
   recall and F1 against the demo's answer key (`gold-exhaustive.json`; see its NOTE): precision 0.673 and recall
   0.653 become 0.702 and 0.612. These are training passages: the numbers show how the change moves the graph, not a
   benchmark result.

## Install and test

Python 3.11 or later. The KGSpin packages this repository uses are not on a
package index; install them from their repositories at a release tag:

```bash
python -m pip install "pyyaml>=6.0" "pytest>=7.0" "jsonschema>=4.0" "regex==2026.4.4" \
  "kgspin-errors @ git+https://github.com/kgspin/kgspin-errors.git@v0.1.0" \
  "kgspin-interface @ git+https://github.com/kgspin/kgspin-interface.git@v0.59.0" \
  "kgspin-core @ git+https://github.com/kgspin/kgspin-core.git@v0.3.0"
python -m pytest -q tests
```

With uv, `uv run pytest -q` installs the same set from `pyproject.toml`. With pip, `pip install ".[dev]"` from a
clone does the same.

## Third-party data

The language packs, and the compiled examples that carry their lists, hold values derived from the GLEIF Entity
Legal Forms list (ISO 20275, CC0), filtered with WordNet 3.0 (the WordNet licence), and from Faker (MIT). The attributions and licence
texts are in [NOTICE](NOTICE).

## How this project is built

This project is built with AI-assisted development, using an agentic workflow template:
https://github.com/apireno/agent-workflow-template.

## Contact

Security reports: security@kgspin.pro (see [SECURITY.md](SECURITY.md)). Everything else: info@kgspin.pro.
Contributions: see [CONTRIBUTING.md](CONTRIBUTING.md).
