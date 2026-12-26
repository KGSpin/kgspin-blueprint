# Authoring a bundle

A bundle is one YAML file, an *instance* of the bundle schema. This guide covers the shape of an instance at schema
6.3.54 and how to check it. The field-by-field reference is the schema, `references/schemas/v6.3.54.yaml`, which
carries the full documentation of every field.

Start from the example, `examples/twowiki.yaml`, and change it.

## The shape of an instance

```yaml
include:
- include: linguistic/en-defaults@1.1.0     # the word lists the bundle reads, by reference to a language pack
identity:
  bundle_schema_version: 6.3.54             # the schema the file conforms to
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
ner_models: {...}                           # the NER model the bundle is written for, and its label set
protagonist: {...}
```

- **`include:`** brings in named lists (legal forms, honorifics, function words, ...) from the packs under
  `references/common/linguistic/`. `en-defaults@1.1.0` sets every list field the schema declares to its reference
  into `global@1.0.0` and `en@7.0.0`.
- **`identity`** names the bundle and the schema version it conforms to. `bundle_schema_version` selects the schema
  the compiler validates against.
- **`ontology`** is a tree: each top-level key is a parent label of the declared NER model, and each child is a type
  of yours with its `definition` and the weights of the evidence that can type a mention as it. A value's
  `lineage` says where it came from (`bootstrap` for a starting value).
- **`relationships`** declares each relationship with its subject and object types.
- **`ner_models`** declares the model and its labels. The compiler refuses a kept label without a declared parent.

Every field, its allowed values and its default are in the schema. Fields the schema marks deprecated are refused.

## Experimental fields

The schema marks a field experimental on the field's own definition, with one key beside its documentation:

```yaml
    when:                       # relationships.<REL_NAME>.fields.when, in references/schemas/v6.3.54.yaml
      experimental: true
      value: boolean
```

A slot is experimental when it, or a slot above it, carries the marker. A map slot whose keys come from a key domain
may carry `experimental: [key, ...]` instead, which marks only those keys (`seat_choice.weights` marks
`sentence_distance` this way). An experimental field is optional like any
other: a bundle uses it or leaves it out, and a bundle that leaves it out compiles as if it did not exist. It may
change or be removed in a later schema version, and it graduates by losing its marker. There is one schema file:
experimental fields sit beside the stable ones, because a new field can change how existing ones behave. A bundle
carries no experimental flag of its own; a key `experimental` where the schema declares none is refused
(`key.experimental`), and a key the schema reads from a key domain (a type or a predicate name) gets that domain's
message.

The compiled bundle lists the experimental fields a bundle writes, as dotted paths, under `experimental_fields`
(absent when it writes none), and each compiled relationship field carries the marker, `{experimental: true}`, so
the engine can stamp it on the values it writes. `references/schemas/v6.3.54.surface.json` lists every experimental
field under `experimental`. At 6.3.54 they are (added in 6.3.49 unless
stated):

- **The sentence window**, `seat_choice.sentence_window` (in `relationship_defaults` and per relationship), and the
  `sentence_distance` weight that prices it, a key of `seat_choice.weights`. Off by default and not yet measured on
  real documents; the schema text lists its known limits.

- **Relationship fields**, `relationships.<REL_NAME>.fields`: one boolean per field a relationship of that predicate
  may carry: `when` (a date or a date range), `tense` (past, present or future), `version` (a version or generation
  stated beside the name), `amount` (a money amount), `title` (a position title, as written). Each field has its own
  marker, so each graduates alone. A field is filled only when the sentence states it, and no field decides whether an
  edge exists. The value shapes are kgspin-interface's relationship-field shapes.
- **The mentions record**, `mentions_record: {enabled, labels}`: off when absent. When on, flows that already run the
  spaCy model write a record beside the extract of each labelled span the detector found (kept labels only), and
  of the verb of each sentence that carries a relationship. It is raw material, never graph data.
- **Master growth**, `ontology.<SPACY_TYPE>.<TYPE>.master_growth` and `master_growth_by_genre`: what the master
  binder does with a name of that type the curated ladder left unbound. `mode` is `grow`, `snap_only` or `off`
  (absent = `off`); `match` holds `threshold`, `ranking` (`core`, `source` or `blend`), `blend_weight` (under `blend`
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
- **The licensing window's settings**, `relationships.<REL_NAME>.precision.licensing_cue` (added in 6.3.52; the engine
  read them before a schema declared them). `refuse_cross_clause` and `require_cue_in_clause`, both true when absent,
  switch off one check each: that the two names stand in one clause, and that the trigger word stands in it too. `clause_separators` lists words that open a new clause beside `;`, `:` and a dash;
  `bare_and_is_a_boundary` lets a comma or a list word ("and", "or") written there count, which also cuts a list of
  objects apart. All four act only where `licensing_cue.enabled` is on.
- **The contrast phrases**, `relationships.<REL_NAME>.precision.licensing_cue.inversion_cues` ("rather than", "instead
  of", "without"). A phrase denies the words it introduces and nothing else, read from the sentence's parse. "Orvik
  Corporation acquired Harvell Corporation rather than Pellam Corporation" keeps the first purchase and denies the
  second, whichever way the engine came to it; "divested, instead of acquired, Harvell Corporation" denies `acquired`
  and keeps `divested`. A fact stated wholly inside the contrast stands. Declare phrases that come before what they set
  aside: one that comes after it ("is almost absent") introduces nothing and denies nothing. A flow that does not parse
  (the LLM flows) reads no contrast and says so in its ledger. `cue_window_tokens` has no part in it.
- **What a lost licence costs**, two weights (added in 6.3.53):
  `relationships.<REL_NAME>.precision.licensing_cue.weight` for a reading whose trigger word does not license it, and
  `relationships.<REL_NAME>.formation.clause_licence_weight` for a reading whose subject or object the sentence's own
  clause gives to another statement (armed by `acquirer_clause_licence`). Each is what the reading loses, a number of 0
  or more. Absent, the reading is worth 0. A relationship stands on its other readings either way: each reading is
  judged on its own evidence.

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
- **`case: sensitive` is read wherever the entry is.** On a type's anchor, keyword or stoplist entry and on a
  suppress entry the token matches only as it is written, inside a name and beside it (`position: adjacent`, the
  line under the name, its table row); a legal form always ignores case.
- **The last word of a name says what it names.** A stoplist entry with `match: last_word` (added in 6.3.54) refuses its
  type to every name that ends in one of its words: with `badge` and `badges` on a product type, "Class D Badge" and
  "Velmar Badges" are not products, and "Badge Ledger Pro" still can be. The name may take another type: "Tarvane
  Badges" stays a company. List a word only where no product you want ends in it, since a product sold as "Quellor
  Badges" cannot be told from a badge by its last word, and a brand mark after the word does not save it.
- **A misspelled setting is refused.** An unknown key or value on an entry (`match`, `case`, `position`, ...), a negation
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
