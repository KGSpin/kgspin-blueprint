# Authoring a bundle

A bundle is one YAML file, an *instance* of the bundle schema. This guide covers the shape of an instance at schema
6.3.57 and how to check it. The field-by-field reference is the schema, `references/schemas/v6.3.57.yaml`, which
carries the full documentation of every field.

Start from the example, `examples/twowiki.yaml`, and change it.

## The shape of an instance

```yaml
include:
- include: linguistic/en-defaults@1.1.0     # the word lists the bundle reads, by reference to a language pack
identity:
  bundle_schema_version: 6.3.57             # the schema the file conforms to
  name: <bundle name>
  domain: <domain>
  domain_version: 1.0.0
  description: <what the bundle extracts, in a sentence or two>
ontology:                                   # entity types, by NER parent label, then your own types
  PERSON:
    INDIVIDUAL_PERSON:
      definition: <what counts as one>
      evidence_weights: {...}               # how much each kind of evidence counts for this type
relationships: {...}                        # the relationships you extract, with the types they connect
ner_models: {...}                           # what the NER models' labels mean for these types
protagonist: {...}
```

- **`include:`** brings in named lists (legal forms, honorifics, function words, ...) from the packs under
  `references/common/linguistic/`. `en-defaults@1.1.0` sets every list field the schema declares to its reference
  into `global@1.0.0` and `en@7.0.0`.
- **`identity`** names the bundle and the schema version it conforms to. `bundle_schema_version` selects the schema
  the compiler validates against.
- **`ontology`** is a tree: each top-level key is a parent label of the NER models, and each child is a type
  of yours with its `definition` and the weights of the evidence that can type a mention as it. A value's
  `lineage` says where it came from (`bootstrap` for a starting value).
- **`document_name_matching`**, on a type, says which spellings of a name are one entity inside one document. Without it
  every spelling is its own entity: "O. Vennick" and "Orla Vennick" are two. `key_steps` lists what is set aside before two names
  are compared, and `naming` how the merged entity is named; its other spellings become its aliases:

  ```yaml
  document_name_matching:
    key_steps: [strip_titles, fold_accents, fold_case, split_initials, ordered_tokens, lone_token]
    min_matched_tokens: 2
    min_full_words: 1
    naming: fullest_tokens
  ```

  Names with the same words after the first four steps are one. With `ordered_tokens` a shorter name joins the one entity
  whose name holds its words in the same order: "T. R. Quarle" and "Tobin Quarle" join "Tobin Rell Quarle". At least
  `min_matched_tokens` words must match, and `min_full_words` of them must be whole words, not initials. With `lone_token` a
  word alone joins the one name in the document that carries it. A name that fits two joins neither, and a closing "Jr." or
  "III" must agree. Neither step reaches across a word of `list_delimiters`: "Anna Lorre" is no short form of "Boris Tannek
  and Anna Lorre". `fullest_tokens` names the entity by the fullest word seen at each place, which can be a name the
  document never writes; `longest_form`, `first_mention` and `most_frequent` pick a written one. Two people whose names fit
  each other are joined: see kgspin-core's `KNOWN_LIMITATIONS.md`.

  `document_name_matching_by_genre` replaces the record for one genre; `key_steps: []` turns it off there. The words come
  from the bundle's lists (`name_titles`, `corporate_legal_forms`, ...).
- **`relationships`** declares each relationship with its subject and object types.
- **`ner_models`** says what the models' labels mean: `label_map` gives each label a declared parent or `drop`, and
  `merge` says how two models' hits on one span combine. The flow names the models (below), never the bundle or a genre.
  The compiler refuses a kept label without a declared parent.
- **`tuned_with`** is not yours to write: a tuning tool records there the models that ran while it tuned the bundle. The
  compiler copies it, and a run reports where its own models differ.

Every field, its allowed values and its starting value are in the schema. Fields the schema marks deprecated are refused.

## The models are the flow's

A flow (`references/flows/`) names each local model it uses as `name@revision`:

```yaml
dependencies:
  syntax_model: en_core_web_sm@3.8.0          # the parser every step shares
  model_archives:                             # for a model installed as a package: its archive
    en_core_web_sm@3.8.0: {url: https://..., sha256: ...}
flow:
  - step: detect_entities
    models: {spacy: [en_core_web_sm@3.8.0], gliner: [<repository>@<commit>]}
  - step: extract_relationships_hmodule
    model: <repository>@<commit>
```

A step that uses a model and names none is refused when the flow loads. To run another model, edit the flow. The LLM of
an agentic flow is named by the run (`--provider`, `--model`). Every run writes the models that answered into its output.

## Every setting is written

A field the schema marks `required:` is written in the bundle; one that is missing stops the compile, which names it
(`relationships.<REL_NAME>.signal_strength`). Nothing is filled in for you, by the compiler or by the engine, so what a bundle
does can be read from the bundle. A mechanism that is off is written off: `false`, `off`, `none`, or `0.0` for a weight.
A list is written too: `[]` where there is nothing in it. The `vocabulary` lists may come from an `include`.

`bootstrap:` in the schema is the value to start from. To write the missing ones into a source:

```bash
python -m scripts.compiler.fill my-bundle.yaml          # writes them, and prints each one
python -m scripts.compiler.fill my-bundle.yaml --check  # writes nothing; exit 1 when one is missing
```

It inserts lines and changes nothing that is there. It does the same for a flow, whose steps write their settings too
(this needs kgspin-core installed: the engine declares a step's settings). A value you write is obeyed, whatever it is.

## Experimental fields

The schema marks a field experimental on the field's own definition, with one key beside its documentation:

```yaml
    when:                       # relationships.<REL_NAME>.fields.when, in references/schemas/v6.3.57.yaml
      experimental: true
      value: boolean
```

A slot is experimental when it, or a slot above it, carries the marker. A map slot whose keys come from a key domain
may carry `experimental: [key, ...]` instead, which marks only those keys (`seat_choice.weights` marks
`sentence_distance` this way). An experimental field that is a switch or a number is written like any other; one that
is a block of its own (a timeline) is used or left out. It may
change or be removed in a later schema version, and it graduates by losing its marker. There is one schema file:
experimental fields sit beside the stable ones, because a new field can change how existing ones behave. A bundle
carries no experimental flag of its own; a key `experimental` where the schema declares none is refused
(`key.experimental`), and a key the schema reads from a key domain (a type or a predicate name) gets that domain's
message.

The compiled bundle lists the experimental fields a bundle writes, as dotted paths, under `experimental_fields`
(absent when it writes none), and each compiled relationship field carries the marker, `{experimental: true}`, so
the engine can stamp it on the values it writes. `references/schemas/v6.3.57.surface.json` lists every experimental
field under `experimental`. At 6.3.57 they are (added in 6.3.49 unless
stated):

- **The sentence window**, `seat_choice.sentence_window` (in `relationship_defaults` and per relationship), and the
  `sentence_distance` weight that prices it, a key of `seat_choice.weights`. Off at its starting value and not yet measured on
  real documents; the schema text lists its known limits.

- **Relationship fields**, `relationships.<REL_NAME>.fields`: one boolean per field a relationship of that predicate
  may carry: `when` (a date or a date range), `tense` (past, present or future), `version` (a version or generation
  stated beside the name), `amount` (a money amount), `title` (a position title, as written). Each field has its own
  marker, so each graduates alone. A field is filled only when the sentence states it, and no field decides whether an
  edge exists. The value shapes are kgspin-interface's relationship-field shapes.
- **The mentions record**, `mentions_record: {enabled, labels}`: off at its starting value. When on, flows that already run the
  spaCy model write a record beside the extract of each labelled span the detector found (kept labels only), and
  of the verb of each sentence that carries a relationship. It is raw material, never graph data.
- **Master growth**, `ontology.<SPACY_TYPE>.<TYPE>.master_growth` and `master_growth_by_genre`: what the master
  binder does with a name of that type the curated ladder left unbound. `mode` is `grow`, `snap_only` or `off`; `match` holds `threshold`, `ranking` (`core`, `source` or `blend`), `blend_weight` (under `blend`
  only) and `maker_must_agree`; `admission` (under `grow` only) holds `min_documents`, `min_genres` and
  `min_same_maker_documents`. A genre record replaces the base record for documents of that genre. Refused on a type
  under a parent `key_lists.master_growth_refused_parents` names (`PERSON`). `mode`, `ranking` and
  `maker_must_agree` are set by a person; the threshold, the blend weight and the three counts are calibrated values,
  read at ingest and measured by a growth readout (names bound and masters added), not by an extraction sweep.

  The names and value rules are those of the growth settings file (`kgspin-growth-settings/1`) that kgspin-interface
  reads. The compiled bundle carries both keys verbatim in `ontology.effective_lists.<TYPE>`, so the settings file of
  a compiled bundle is, for each type that declares either key, `{"format": "kgspin-growth-settings/1", "types":
  {<TYPE>: {"master_growth": ..., "master_growth_by_genre": ...}}}` (`scripts/compiler/master_growth.py`,
  `settings_file`). kgspin-interface's `growth_settings_types` and `resolve_master_growth` read that file; decimals
  become integer parts per million there (`0.85` is 850000).

- **The timeline**, `relationships.<REL_NAME>.timeline` (added in 6.3.51): see the next section.
- **The licence's settings**, `relationship_defaults.precision.licensing_cue` (added in 6.3.52; the engine
  read them before a schema declared them). `refuse_cross_clause` and `require_cue_in_clause`, both true to start from,
  switch off one check each: that the two names stand in one clause, and that the trigger word stands in it too. `clause_separators` lists words that open a new clause beside `;`, `:` and a dash;
  `bare_and_is_a_boundary` lets a comma or a list word ("and", "or") written there count, which also cuts a list of
  objects apart. `clause_separators` is written bundle-wide alone; a relationship may write the other three itself. All four
  act only where a lost licence costs something (`weight` is not 0).
- **The contrast phrases**, `relationship_defaults.precision.licensing_cue.inversion_cues`. The English pack lists three
  (`linguistic/en@7.0.0#contrast_markers`: "rather than", "instead of", "without"). A phrase denies the words it introduces and nothing else, read from the sentence's parse. "Orvik
  Corporation acquired Harvell Corporation rather than Pellam Corporation" keeps the first purchase and denies the
  second, whichever way the engine came to it; "divested, instead of acquired, Harvell Corporation" denies `acquired`
  and keeps `divested`. A fact stated wholly inside the contrast stands. Declare phrases that come before what they set
  aside: one that comes after it ("is nowhere to be seen") introduces nothing and denies nothing. A flow that does not parse
  (the LLM flows) reads no contrast and says so in its ledger. `licensing_cue.contrast_weight` is what a
  reading loses to it: 1 denies the reading, 0 lets it stand.
- **What the sentence says of its own statement**, `relationship_defaults.precision.assertion` (added in 6.3.55, in place
  of `relationships.<REL_NAME>.negation`, a word list with a window of tokens). Read from the parse, one sentence at a time:
  - *denied*: the parser's own mark of negation ("not", "never"), or one of `denial_words` ("failed to", "no", "neither").
    A reading loses `denial_weight`: 1 leaves no fact, 0 costs nothing. "Not" before a name denies that name alone: in
    "competes with Harvell Corporation and Pellam Corporation, but not Castrel Corporation" two facts stand;
  - *supposed*: one of `speculation_words` ("may", "would", "if"). A reading loses `speculation_weight`;
  - `marker_links` is how many links of the parse a marker may stand from a word of the statement, and `statement_links`
    how many steps the statement is followed up to the verb it completes ("it is not true that ..."). At 0 a marker must be a word
    of the statement itself, and the statement is read alone.
  Where both weights are 0 nothing is asked of the sentence.
  A relationship that is over or still to come is **kept**: its `tense` field reads "former", "used to" and "until" as
  past, and "will" and "plans to" as future. Those words are the relationship-field data's (`past_markers`, `end_markers`,
  `future_auxiliaries`, `infinitive_markers`), so put none of them in `denial_words`: the fact would be refused before its
  tense is read. Declare `fields.tense` on a relationship to have the mark. A type's own `negation` list is another
  thing and is as it was.
- **What a lost licence costs**, two weights (added in 6.3.53):
  `relationship_defaults.precision.licensing_cue.weight` for a reading whose trigger word does not license it, and
  `relationships.<REL_NAME>.formation.clause_licence_weight` for a reading whose subject or object the sentence's own
  clause gives to another statement (armed by `acquirer_clause_licence`). Each is what the reading loses, a number of 0
  or more, or `refuse`: the reading is worth 0. A relationship stands on its other readings either way: each reading is
  judged on its own evidence.

## The precision levers: written once, and where one relationship differs

Four checks refuse or weaken a relationship: the generic-word sieve, the licensing cue, what a sentence says of its own
statement, and the citation sieve. Their settings are the `precision` block. Write it once, in
`relationship_defaults.precision`. A relationship writes, in its own `precision`, only the keys in which it differs, and only
these may differ, because their right value depends on what the relationship means:

| Key | Why one relationship may differ |
|---|---|
| `generic_endpoint_sieve.generic_noun_lexicon` | a word that is generic for one relationship is a real endpoint of another |
| `licensing_cue.weight` | what a trigger word outside the clause is worth depends on the trigger words |
| `licensing_cue.refuse_cross_clause`, `require_cue_in_clause`, `bare_and_is_a_boundary` | whether the relationship is stated across clauses, or of a list of objects |

Everything else in the block is a fact of the language and the same for every relationship: the contrast phrases and
their cost, the words that open a clause, all of `assertion`, and the citation shapes. On a relationship they are refused by name.

There is no switch. A list with nothing in it, or a cost of 0, is a check that does nothing: `generic_noun_lexicon: []`;
`inversion_cues: []`; `weight: 0.0`; `denial_weight: 0.0` with `speculation_weight: 0.0` (the parser's own "not" denies
without a listed word, so an empty `denial_words` alone does not switch the denial off); `reject_pattern: []`.

```yaml
relationship_defaults:
  precision:
    generic_endpoint_sieve: {generic_noun_lexicon: [bandwidth, latency]}
    licensing_cue:
      inversion_cues: [{ref: linguistic/en@7.0.0#contrast_markers}]
      weight: refuse
      # ... the other keys
    # ... assertion
    citation_shape_sieve:
      reject_pattern: [{ref: linguistic/global@1.0.0#citation_patterns}]
relationships:
  acquired:
    precision:
      licensing_cue: {weight: 1.0}     # every other key is the shared one
```

- A key a relationship writes takes the place of the shared key, for that relationship. A list is one key: a list written
  on a relationship **replaces** the shared list and adds nothing to it. To add a word for one relationship, write the
  reference again and the word after it.
- A key the engine reads that stands at neither level is refused, at compile and at load, by the relationship's name and
  the key's. Nothing is filled in.
- The lists (`generic_noun_lexicon`, `inversion_cues`, `denial_words`, `speculation_words`, `reject_pattern`) take a language pack's list by `{ref}`.
  `{not: <entry>}` after it switches one entry off, by its word or its pattern's `key`, without a copy of the list:
  `inversion_cues: [{ref: linguistic/en@7.0.0#contrast_markers}, {not: without}]`. A `not` that matches nothing is
  refused. `references/common/domain/` holds lists of a field of work, taken the same way:
  `generic_noun_lexicon: [{ref: domain/computing@1.0.0#generic_nouns}, bandwidth]`.
- An entry of `reject_pattern` is a pattern record, `{key, pattern, meaning}`.

## What a statement says over time

A document says a relationship begins, holds or ends, often with a different relationship for each. A consumer that
keeps every statement (a graph store) can work out what holds now between two entities only when it knows which
relationships speak of the same thing. The timeline says so, beside the relationship's definition:

```yaml
  acquired:
    timeline:
      family: acquisition     # what it speaks of; relationships that speak of the same thing share the name
      marks: start            # state: it holds; start: it begins; end: it ends
  divested:
    timeline:
      family: acquisition
      marks: end
  competes_with:
    timeline:
      family: competition     # alone in its family
      marks: state
```

- **A person sets it once**, with the definition and the seat types. It changes no extraction output, so no
  measurement on extracted graphs can set it, and a tuning run leaves it alone.
- **Leave the block out when the answer is not clear.** The consumer then keeps the statements and reports the
  current state as unknown; nothing is guessed from the relationship's name. Leave it out too for a fact that cannot
  stop once it is true (a birthplace, an author, a parent): as a `state`, "was the son of" would read as ended.
- **The members of a family run in the same direction.** The subject plays the same part in every member, and so
  does the object: a consumer compares statements about one (subject, object) pair. `acquired` puts the buyer on the
  subject and `is_subsidiary_of` puts the parent on the object, so they never share a family (and buying a company is
  an event between two companies, not a parent and its subsidiary). The compiler and the linter refuse a family whose
  members differ in `direction`, name different seats in `hierarchy.parent_seat`, or share no subject and object type.
  They warn when a member that declares a `hierarchy` joins one that does not. They cannot see two opposite
  relationships with the same types on both seats and neither sign: check that by reading the definitions.
- Also refused: one key without the other, a value outside `state | start | end`, a family name that is not
  lowercase letters, digits and underscores, a family with only an `end`, and a family that has the name of a
  relationship outside it.
- `marks` is about the relationship, not one sentence. Whether a sentence is past or future is its own `tense`
  (`fields.tense`).

The compiled bundle carries the block unchanged, so a consumer reads the mapping from it:

```python
bundle = json.load(open("bundle.json"))
timelines = {name: rel["timeline"] for name, rel in bundle["relationships"].items() if "timeline" in rel}
# {"acquired": {"family": "acquisition", "marks": "start"}, ...}; a relationship not in it is not declared
```

## Rules worth knowing before you start

- **Class vocabulary only in lists.** Keyword lists, stoplists and anchors carry words that describe a class
  ("company", "manufacturer"), never the name of one instance ("Apple Inc.", a ticker or a registry id).
- **Lowercase self-reference tokens.** `self_reference` entries are written in lowercase ASCII ("the company").
- **How a list's words are compared with the text is written once per kind of list**, in the block `entry_matching`,
  every line required:

  ```yaml
  entry_matching:
    type_anchors: {match: word_boundary, case: insensitive}
    keywords: {match: word_boundary, case: insensitive}
    stoplist: {case: insensitive}
    suppress: {match: whole_surface, case: insensitive}
    self_reference: {case: insensitive}
    negation: {position: preceding}
  ```

  No entry writes `match` or `case`, and no negation cue `position`: one that does is refused by name. `case: sensitive`
  compares every word of that kind of list as it is written, in a name, beside it (`position: adjacent`, the line under
  the name, its table row) and in the text; a legal form always ignores case. `case: positional` lets a capital count
  only in mid-sentence: there an anchor or a keyword must have one, and a stoplisted or suppressed word that has one is
  let through. A relationship's anchors have no line here: the relationship's `cue_fold` says how its phrases are compared, and an entry
  of theirs writes its `tokens` and, if it needs one, its `bind`.
- **A stoplist is three lists.** `whole_surface`: the name is one of the words, and the type is refused to it.
  `compositional`: a word stands inside the name; it counts against the type and can be outvoted. `last_word`: the next
  rule. Each is written, `[]` where it is empty, and a type also has the entries of its parent label.
- **What a whole list has in common is written once.** Beside a type's `anchors`, `every_anchor` states `position`, `birth`
  or `birth_max_tokens` for every entry; beside its `negation`, `every_negation` states the `window`. A value stands there
  or on the entries: written in both places it is refused, and so is the block beside an empty list. The compiler puts it
  on the entries, so the compiled bundle has entries only. A type's block speaks for its own entries, not for those of its
  parent label.
- **The last word of a name says what it names.** An entry of a stoplist's `last_word` list refuses its
  type to every name that ends in one of its words: with `badge` and `badges` on a product type, "Class D Badge" and
  "Velmar Badges" are not products, and "Badge Ledger Pro" still can be. The name may take another type: "Tarvane
  Badges" stays a company. List a word only where no product you want ends in it, since a product sold as "Quellor
  Badges" cannot be told from a badge by its last word, and a brand mark after the word does not save it.
- **A misspelled setting is refused.** An unknown key or value on an entry or in `entry_matching`, a negation
  cue that is empty or longer than its `window`, and a `confidence_floor` written as text stop the bundle at load.
- **No environment interpolation.** What the YAML says is what the engine reads.
- **An armed possessive marker declares the possessor's seat.** `formation.possessive_is_rel_marker: true` makes a
  possessive or attributive construction ("X's Y", "X Y") a fixed point of the relationship, and it needs
  `formation.possessor_seat`, beside it: `subject` (X -> Y) or `object` (Y -> X). The compiler, the linter and the
  engine refuse the marker without it. Declaring the seat arms nothing else: a relationship with no `seat_choice` block
  keeps its seating, and the construction seats its members directly. Where a `seat_choice` block arms the weighted
  seat choice, the same field gives the verb frame's `possessive` signal its seat; set
  `seat_choice.weights.possessive` to `{value: 0.0}` to keep that signal silent. Who may be the possessor: the
  `formation.subject_coreference` type list when there is one (it must be a subset of the types of the seat the
  possessor takes); otherwise any subject-seat type on the subject seat, and only the declared main entity on the
  object seat. A marker under which no type may possess is refused.

## Checking an instance

Lint it against the schema it declares:

```bash
python -m scripts.compiler.conformance <instance>.yaml
```

Then compile it (see [compilation.md](compilation.md)); the compiler runs its own checks and refuses with a message
naming the field. The tests in `tests/` check the packs, the schema files and the validators.
