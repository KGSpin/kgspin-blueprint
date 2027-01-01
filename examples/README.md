# Example bundles: 2WikiMultiHopQA and finance (10-K)

| File | What |
|---|---|
| `twowiki.yaml` | The bundle instance, at schema 6.3.57. |
| `twowiki.compiled.json` | The compiled bundle the engine loads, compiled from the YAML beside it with kgspin-core 0.3.3 (sha256 `a2ce28cac62bdcc9168c4ffcc234167943ce903376291893652e3ca7eccf12be`). |
| `financial.yaml` | The finance bundle instance, at schema 6.3.57 (see below). |
| `financial.compiled.json` | Its compiled bundle, compiled from the YAML beside it with kgspin-core 0.3.3. |

The instance declares 9 entity types under the parent labels of its NER model and 26 relationships, each with a
definition, its subject and object types and its direction. Its only anchors are titles that propose the name after them; it declares no cues or master data, and its
evidence weights are starting values (`lineage: bootstrap`). `protagonist.self_reference` declares twelve words (`he`,
`she`, `his`, `her`, `him`, `the film`, `the album`, `the song`, `the band`, `the series`, `the novel`, `the company`)
that resolve, as a whole surface, to the passage's subject, so a sentence such as "She directed it" can join an edge to
the person the passage is about. They resolve only when the run is given each passage's subject: pass the passage's title
as its main entity (and any short alias of it); without one they are left as they are. Two of its model labels are worded for this corpus:
GPE is labelled "city or town" and NORP's nationality type "nationality". Its `relationship_defaults.seat_choice`
block holds the schema's starting seat-choice weights, as the benchmarked bundle does.

A fresh compile of the instance is byte for byte the shipped compiled bundle. Against the bundle the benchmark ran
with these self-reference words (sha256 `eec4d2becbb6837a97096ae062df1a12180dd68712884c76efcec028abe78fe5`) it differs in:

- `bundle_schema_version` and `identity.bundle_schema_version`: 6.3.57 here, 6.3.48 in the benchmarked bundle. The
  instance moved to schemas 6.3.49 and 6.3.50 by its version line alone; it uses none of the fields 6.3.49 adds and
  arms no possessive marker (the one setting 6.3.50 changes).
- the settings schema 6.3.57 requires a bundle to write. The benchmarked bundle left them out and the engine that ran it
  supplied a value or left the mechanism off; the instance now writes that same value, so no edge moves, except for
  `surface_policy` (next item). Where the engine of the run did more than the setting's starting value says, the instance
  writes what the engine did: `formation.structural_token_endpoint: true` on every relationship, and
  `reading_order_first_seat: subject` on `child_of` and `teacher_of`.
- `surface_policy` on every type: `maker_retaining` on `COMMERCIAL_OFFERING`, `whole` on the others. The engine of the
  run split a compound name, and on the discovery flows took a title off a name, without being asked. A graph can
  differ there.
- `document_name_matching` on every type: which spellings are one entity inside one document. The engine of the run joined
  most of these spellings without being asked. **On people the rule differs**: the engine of the run joined a family name
  alone or an initial with the longer name; here a shorter name of two words or more that fits one entity joins it, one
  word alone joins nothing, a generation word must agree, and the entity is named by the fullest word at each place. A
  graph can differ there.
- the lists schema 6.3.57 requires a bundle to write, empty where there is nothing in them, and `determiners`, the
  language's two determiner lists together. An empty list and a list left out read the same.
- six settings of the English pack that say how a name is written: `name_titles`, `person_name_patterns`,
  `initial_patterns`, `joined_initials_patterns`, `generation_suffixes` and `family_name_position`. The engine of the
  run held its own rules for these.
- `entry_matching`, and what an entry of a token list no longer writes: how each kind of list is compared with the text is
  stated once, at the values each entry had or the engine supplied, and a stoplist is three groups. `birth`,
  `birth_max_tokens` and `position` of the birth anchors stand once per type (`every_anchor`). No edge moves.
- `ner_models`: the bundle says what the labels mean (`label_map`, `merge`, `dependency_roles`) and names no model. The
  model it named, `en_core_web_sm` 3.8.0, is the one the flows here name, so the same model reads the text.
- `relationships.<REL>.evidence_weights` on all 26 relationships: a weight each for the two producers schema 6.3.52
  names, `construction` at the relationship's `anchor` weight and `agentic_proposal` at its `model_proposal` weight,
  the weights those edges had. No edge moves.
- `relationships.<REL>.timeline` on seven relationships (`based_in`, `detained_in`, `employed_by`, `manufactured_by`,
  `member_of`, `presented_by`, `spouse_of`), and the `experimental_fields` list that names them (and eight fields written
  off, empty or at their starting value): schema 6.3.51 adds the field for a consumer of the graph, and no extraction step reads it. The other
  relationships state facts that do not stop once they are true (`born_in`, `composed_by`, `child_of`), or have no clear
  answer, and declare none.
- `compile_provenance.source_digest`, the digest of the instance text. The benchmarked bundle was compiled before
  internal derivation notes (`identity.provenance`) were removed from the instance for publication, and the version
  line has changed since. No value the compile reads was changed.
- `compile_provenance.engine`, which a compile against the installed kgspin-core adds: the engine's package and
  version (and its commit when it was installed from a git URL).
- `compile_provenance.list_fields.files`, the sha256 of each language-pack file the bundle includes: the packs'
  descriptions were reworded after the run, and one list changed (the next item).
- `list_fields.possessive_clitics`: the English pack has since listed the clitic in capitals too ("’S", "'S"). A text
  that writes no possessive in capitals is read as the benchmarked bundle reads it.
- The compiled list records the engine writes beside each list (`<list>__origins`, `<list>__removed`). kgspin-core
  0.3.3 writes them beside every list under the types and relationships; the engine that compiled the benchmarked
  bundle wrote fewer. The engine drops these records when it loads a bundle, before anything reads it.

The compiled bundle's `artifact_format` is 5; an older compiled file must be recompiled.

To use the example, load `twowiki.compiled.json` with kgspin-core, or compile the instance:

```bash
python -m scripts.compiler.compile --instance examples/twowiki.yaml --output /tmp/twowiki/bundle.json
```

## The finance example: `financial`

`financial.yaml` is the finance bundle, fitted on public SEC 10-K filings. It declares 4 entity types
(`COMPANY` under ORG, `PERSON` and `CORPORATE_LEADER` under PERSON, `COMMERCIAL_OFFERING` under PRODUCT) and 6
relationships (`holds_position_at`, `is_subsidiary_of`, `acquired`, `divested`, `offers`, `competes_with`), each with
its definition and its subject and object types, and carries the anchors, cues and seat-choice settings it was run
with. It declares the experimental sentence window off: `relationship_defaults.seat_choice.sentence_window` gives
each producer (`anchor`, `cue_claim`, `model_proposal`) a width of 0, which is the behaviour before the window
existed. The window has not been measured on real documents, and finance does not use it until it has. Its `protagonist.self_reference` words (`we`, `our`, `company`, `registrant` and four more) resolve to the filer,
so a run resolves them only when it is given each filing's filer as its main entity.

It expects documents of the `sec_filing` type (`references/genres/sec_filing.GENRE.yaml`) and was run with the
four flows `discovery_rapid`, `discovery_deep`, `fan_out_rapid` and `fan_out_deep` from `references/flows/`.

The example names in its definitions (`positive_examples`, `negative_examples`) are company, person and product names
as they appear in public 10-K filings.

**The two files are not a byte-for-byte pair with the bundle that was run.** The shipped instance reproduces it only
through a recompile. Against that bundle (sha256 `bda1e330e759bdec86cface7381ea956b51b5b3f208c409f2ed03473b5ff140b`),
the shipped compiled bundle (sha256 `3c254ed89cdd211b258db5e05f4317a133474ed7291a12a5e784b84dd28b09b1`) differs in:

- `compile_provenance.source_digest`, `compile_provenance.engine` and the language-pack file digests in
  `compile_provenance.list_fields.files`, as described above for the 2Wiki example;
- the compiled list records (`<list>__origins`), 90 of them, as described above;
- `relationships.acquired.contradictors[0].source`, an internal note on where the contradictor tokens came from,
  removed from the instance with `identity.provenance`. The engine reads only a contradictor's `tokens`;
- the settings schema 6.3.57 requires a bundle to write, as described above for the 2Wiki example. Beside the starting
  values it writes what the engine did: `subtype_prior` 1.0 on COMPANY, PERSON and COMMERCIAL_OFFERING and 0.0 on
  CORPORATE_LEADER, `reading_order_first_seat: subject` on `is_subsidiary_of`, and `none` on `acquired` and `divested`,
  where nothing but word order would say which company bought which;
- `document_name_matching` on the four types: which spellings are one entity inside one document. The engine of the run
  joined them without being asked, by rules of its own. Two of its rules are not repeated: a name with a degree or a
  generation word ("Jr.") is not joined to the name without it, and a given name that some language uses as a title is not
  set aside;
- `entry_matching` and the shorter entries of the token lists, as described above for the 2Wiki example;
- `ner_models`, which names no model any more, as described above for the 2Wiki example;
- `relationship_defaults.seat_choice.sentence_window`, added after the run with a width of 0 for each producer.
  A width of 0 is the behaviour before the field: the extraction output is unchanged;
- `identity.domain_version`: 6.3.57 here, 6.3.48 in the bundle that was run. It is the bundle's own version and takes
  the number of the schema the bundle is written at, followed, once the compiled content changes within that schema
  version, by a fourth number that counts those changes (6.3.57, 6.3.57.1, 6.3.57.2). Consumers may register a bundle by
  name and version, so a change to the shipped compiled bundle comes with a new `domain_version`; a test holds this one
  to its version;
- `bundle_schema_version` and `identity.bundle_schema_version` (6.3.57, as for the 2Wiki example), and
  `experimental_fields`, which names the sentence window (marked experimental in schema 6.3.49), the six timelines and
  the relationship fields: the compiled bundle lists the experimental fields it writes. The engine does not read the list;
- `relationships.<REL>.confidence_floor` on each of the six relationships: a floor each for the two producers schema
  6.3.52 names, `construction` at the relationship's `anchor` floor and `agentic_proposal` at its `model_proposal`
  floor, the floors those edges met. No edge moves;
- `relationships.<REL>.timeline` on each of the six relationships, added in schema 6.3.51 for a consumer of the graph:
  `acquired` and `divested` are the start and the end of one family, and the other four are each a state of their own.
  No extraction step reads it;
- `relationships.<REL>.fields` on each of the six relationships: `when` and `tense`, both `true` (experimental). An
  edge then carries the date and the tense its sentence states, where it states them. They decide no edge: measured on
  332 invented sentences on `discovery_deep` and `fan_out_deep`, the entities and edges are the same with and without
  them. `experimental_fields` names the twelve;
- the possessor seat. From schema 6.3.50 the seat a possessive gives its possessor is
  `relationships.<REL>.formation.possessor_seat`, beside the possessive marker, and `seat_choice.possessive_seat` is
  retired. `offers` (whose `formation.possessive_is_rel_marker` arms the fixed point "X's Y") declares
  `possessor_seat: subject`, the seat the fixed point always gave the possessor, and `weights.possessive:
  {value: 0.0}` in its `seat_choice` block (absent in the bundle that was run, so the defaults' 1.0): the declared
  seat would give the verb frame's `possessive` signal a seat, which the run's `possessive_seat: none` left without
  one, and the weight of 0 keeps it silent. `is_subsidiary_of` declares `possessor_seat: object`, the
  `possessive_seat` its `seat_choice` block carried in the run. The other relationships' `possessive_seat: none`
  lines are dropped. Measured on invented sentences with possessives inside and around `offers` and
  `is_subsidiary_of` verb frames, with and without a main entity, on `discovery_deep` and `fan_out_deep`: the move
  changes no graph (the engine and bundle before the move against those after it);
- the "parent" reading of `is_subsidiary_of`. The bundle that was run read "X's subsidiary Y" and had no anchor for
  "X's parent Y". It now has the anchor `parent`, whose `bind` takes the name in apposition after it as the parent, so
  the possessor is the child; "subsidiary" keeps the predicate's `possessor_seat: object`. `confidence_floor.cue_claim`
  moves from 0.3 to 0.0, which a relationship with a `bind` must declare; the relationship has no cues, so it decides
  nothing. **This changes the output**; the changelog states the measurement;
- what a sentence denies, supposes or says is over. No relationship has a `negation` list. A sentence that denies a
  relationship or only supposes it refuses it, read from the parse (`relationship_defaults.precision.assertion`). One that
  says it is over ("former", "no longer") or still to come ("will", "plans to") keeps it, and its `tense` field says so.
  **This changes the output.**

No other value the engine reads was changed. To use it, load `financial.compiled.json` with kgspin-core. Since the
bundle declares relationship fields, a run must name the relationship-field data (`--relationship-fields-data
references/lexicon/relationship-fields-en-0.2.0`): without it the extractor refuses to start. Give the run each
document's date too (`--document-date`), or a tense that only a date states is not read. Or compile the instance:

```bash
python -m scripts.compiler.compile --instance examples/financial.yaml --output /tmp/financial/bundle.json
```

## Third-party values in the compiled examples

A compiled bundle carries the lists of the language packs it includes. The compiled examples therefore carry
legal-form values derived from the ISO 20275 Entity Legal Forms code list v1.6 published by GLEIF (CC0-1.0), filtered
with WordNet 3.0 (the WordNet 3.0 License), and title and suffix values derived from Faker 40.36.0 (MIT).
The credits and licence texts are in the repository's `NOTICE`.

