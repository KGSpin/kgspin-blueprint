# Changelog

All notable changes to kgspin-blueprint are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [semantic versioning](https://semver.org/).

## [Unreleased]

### Changed

- **The precision levers have no switch.** Schema 6.3.57 removes `enabled` from `generic_endpoint_sieve`, `licensing_cue`,
  `assertion` and `citation_shape_sieve`, in `relationship_defaults.precision` and on a relationship, and the bare
  `enabled | disabled` a sieve took in its place. Their lists and costs are the only settings, every one is required, and a
  missing one is refused by name. A lever that does nothing is written with them: an empty list, or a cost of 0. A list
  with nothing in it, and a cost of 0, ask nothing of the text.
- **`licensing_cue.cue_window_tokens` is gone.** It counted words before a trigger word in a text with no parse, and no
  shipped flow that reads trigger words leaves its text unparsed.
- **What is a fact of the language is written once.** All of `assertion`, `citation_shape_sieve.reject_pattern`, and
  `inversion_cues`, `contrast_weight` and `clause_separators` of `licensing_cue` stand in `relationship_defaults.precision`
  alone; a relationship that writes one is refused by name. A relationship may still write its own `generic_noun_lexicon`,
  and its own `weight`, `refuse_cross_clause`, `require_cue_in_clause` and `bare_and_is_a_boundary`.
- A bundle at 6.3.56 is refused: 6.3.57 is the schema floor and takes the place of 6.3.56. The schema's
  header says how a bundle moves. The 2Wiki example, whose four levers were off, writes empty lists and costs of 0; the finance
  example (now version 6.3.57) loses the removed lines. Neither gives a different graph.
- `fill` starts a bundle that writes no `precision` block with every list empty, and with a lost licence, a denial and a
  supposition at their starting costs. It wrote the four switches off before.
- Bed: CU03 shows a relationship's own generic words (it showed a relationship's own contrast phrases); LW03
  and LW04 take their clause words from the bundle-wide list; AS77 and EV73 write costs of 0 where they switched a block
  off. AS79, AS87, AS88, AS89 and AS91 are gone: they showed one relationship writing its own `assertion` or
  `contrast_weight`, and AS02, AS07, AS27, AS78 and AS75 show the same sentences at the level that is left.
  EV12 ("Rather than Jane Pell, Castrel Corporation is a subsidiary of Darvale Corporation.") loses a `bound_person` edge to
  Jane Pell on `lorem_deep`, which its ideal graph names as absent: the contrast phrases, bundle-wide now, are asked of the
  seven relationships of the lorem bundle that had switched them off.

### Added

- **A list of names and the pairs of a sentence are switched apart (schema 6.3.56).**
  `relationships.<REL>.formation.list_unit_claim` arms the list a cue heads ("vies with A, B and C"), and `type_signature` the
  pairs of names of the right types in a sentence: either alone, both, or neither. The schema has had the field since
  6.3.20, but the engine refused a bundle that wrote it, and `type_signature` armed both. It is now a setting every
  relationship writes. The bundles here write it with the value of their `type_signature`, so they extract as before. A
  `cues` block on a relationship that arms the list only is one the engine scores, and the linter and the compiler accept it.
  This needs the
  kgspin-core commit that reads the setting.
- Bed: passages RF66 to RF70 on the verb a relationship's date and amount are read from: a relative clause on one of the names
  ("paid $5 million in 2021 to B, which it acquired in 2019"), and two controls. RF52 meets its expected graph now. This needs the
  kgspin-core commit that reads the clause.
- Bed: passages LU08 to LU14 on where a list ends: with the member its first joining word brings in ("B, C and D, and E opened
  the doors" lists three). LU07, which showed the fault, now meets its expected graph, and LU13 shows the cost, a list written
  with "and" twice. This needs the kgspin-core commit that ends the list there.
- Bed: passages LU02 to LU07 for the two switches, on the new variants `rivals-by-list`, `rivals-by-pairs` and
  `rivals-by-list-and-pairs`.
- Bed: passages MT01 to MT05, on the new variant `titles-kept-main-entity`: the declared main entity is found where the text
  writes its name behind a title ("Ms. Orla Vennick"), with or without an alias, and an alias stays the main entity's
  where another titled person has the same family name. A passage may give its main entity's other names
  (`main_entity_aliases`), which needs the kgspin-core commit that reads them.
- **How a list's words are compared with the text is written once.** `entry_matching` (schema 6.3.55) has one line for each
  kind of token list: `type_anchors` and `keywords` `{match, case}`, `stoplist` `{case}`, `suppress` `{match, case}`,
  `self_reference` `{case}`, `negation` `{position}`. Every line is required and refused by name where it is missing. An
  entry that writes `match`, `case` or a negation cue's `position` is refused. The compiler and kgspin-core each held a table that filled in
  what an entry left out; both tables are gone. Every bundle here writes the values that were in force.
- **`every_anchor` and `every_negation`** state once what every entry of a type's `anchors` or `negation` list has
  (`position`, `birth`, `birth_max_tokens`; `window`). A value stands there or on the entries, never in both. The compiler
  puts it on the entries. The 2Wiki example states its anchors' three values once for each type, 8 times where they stood
  on 64 entries.
- **Denied, supposed, over, still to come: four things, read apart.** `relationships.<REL>.negation` (a word list with a
  window) is gone from schema 6.3.55, and one list no longer both refuses a fact and marks it past.
  `relationship_defaults.precision.assertion` says what a denial and a supposition cost a reading, by which words, and how far
  a marker reaches along the parse: `enabled`, `denial_words`, `denial_weight`, `speculation_words`, `speculation_weight`,
  `marker_links`, `statement_links`. The finance example and the lorem bundle arm it at weight 1, which leaves no fact; the 2Wiki
  example, whose lists were empty, writes `enabled: disabled`. `licensing_cue.contrast_weight` is new beside it, 1 everywhere.
- **`linguistic/en@7.0.0`:** `negation_markers` holds only words that deny ("no", "neither", "at no time", "fail to", "failed to",
  "declined to", "denied", "abandoned"); "not" and "never" are the parser's own mark. `speculation_markers` is new ("may",
  "could", "would", "considering", "if"). `dependency_roles` gains `negation`, `auxiliary`, `clause_opener` and
  `statement_complement`.
- **`relationship-fields-en-0.2.0`:** the past words moved here from the pack's list. `past_markers` gains "used to", "ceased to",
  "ceased", "resigned", "stepped down" and "discontinued"; `end_markers` ("until"), `infinitive_markers`,
  `realised_infinitives` and `infinitive_morphology` are new.
- The lorem bundle declares `tense` for `is_subsidiary_of`, `competes_with` and `divested` (the expected graph of RF20
  gains its future mark).
- Bed: passages LM01 to LM23 for `entry_matching`, the three groups of a stoplist, `every_anchor` and `every_negation`, on
  sixteen new variants.
- `birth_max_tokens` may stand beside `birth: false`, so that the switch alone turns a birth off. Without `birth` it is refused.
- A relationship's `contradictors` entry whose `tokens` are no string, list of strings or `{ref}` is refused.
- Bed: passages AS02 to AS91 for these, on nine new variants, and one variant renamed (`denial-weight-zero`, once
  `negation-window-eight`). The expected graphs of NG02 and EV05 changed: a competition and an offer that ended are
  facts, and past.
- **Which spellings of a name are one entity in a document is written, per type.**
  `ontology.<PARENT>.<TYPE>.document_name_matching` (schema 6.3.55) lists `key_steps`, in order, and the `naming` rule of
  the merged entity; `document_name_matching_by_genre` replaces the record for a genre. Two names are one when their
  words are equal after the spelling steps (`strip_article`, `strip_titles`, `strip_legal_suffix`, `fold_accents`,
  `fold_case`, `split_initials`); then a shorter name joins the one entity it fits (`ordered_tokens`, with the written minimums
  `min_matched_tokens` and `min_full_words`), a word alone the one name that carries it (`lone_token`), and `defined_term` and
  `cut_form` read where the document writes a name. `naming` is `longest_form`, `first_mention`, `most_frequent` or
  `fullest_tokens`, which puts the name together from the fullest word at each place. **A type without a
  record merges nothing.** kgspin-core merged these spellings on every type before, whether or not a bundle asked.
- **How a person's name is written is the language pack's to say.** `linguistic/en@7.0.0` gains `person_name_patterns` (the
  shapes a name on a person's seat may have; none declared, no name is refused for its shape), `initial_patterns`,
  `joined_initials_patterns` ("T.R."), `generation_suffixes` ("Jr.", "III"), `family_name_position` and `name_titles`, an English list of the titles written before a name. `honorifics` is as it
  was: it mixes many languages' titles with name endings, and holds words that are also given names ("Don").
- **The precision levers are written once.** `relationship_defaults.precision` (schema 6.3.55) holds the settings of the
  generic-word sieve, the licensing window and the citation sieve for every relationship; `relationships.<REL>.precision`
  holds only the keys in which one relationship differs. A list written on a relationship replaces the shared one. A key
  written at neither level is refused by name. `fill` writes a missing one once, at the shared level.
- **The three precision lists take a language pack's list by reference**, and `{not: ...}` switches one entry off.
  `linguistic/en@7.0.0` gains `contrast_markers` ("rather than", "instead of", "without"); `linguistic/global@1.0.0` gains
  `citation_patterns` ("et al.", Latin, written in papers of many languages). `en-defaults` includes neither: a bundle
  names them where it uses them.
- Bed: 5 passages (CU01 to CU05) and 2 lorem variants for the above.
- `dependency_roles` gains `coordinator` and `punctuation`, two parser labels kgspin-core held in its code.
- Bed: 59 passages (NM01 to NM59) for the above, on the lorem variants `names-*`. NM51 to NM55 show known limits. NM57 to
  NM59: a merged entity has one vote per detector and type, the strongest among its spellings and never their sum.
- Bed: 13 passages (NM60 to NM72) and the variant `names-company-ordered-tokens`: neither `ordered_tokens` nor `lone_token`
  joins a name to a longer one across a word of `list_delimiters`. Two people, three in a list and two organisations stay
  apart; a title or a company whose name holds such a word stays whole.
- Bed: NM73 and NM74: two companies joined by "and" are two entities, and a statement made of both is made of each; a title
  that names two places is not cut. The notes of NM60, NM61, NM65, NM67, NM68 and NW05 no longer call the loss of a list's
  first name a known limit, and the expected graphs of NM63 to NM66 have the first name. This needs the kgspin-core commit
  that cuts a list of names.
- Bed: NM75 to NM78: an ampersand between two legal names parts them; one inside a company's name does not. NM75, on two
  people, scores the first as a miss on the fan-out flows.
- Bed: NM79 to NM82: the name behind a capitalised post and "of the" or "for the" is an entity, and so is the second of two
  names joined by "and the". A company's name that holds two connectives stays whole.
- Bed: 12 passages that need the kgspin-core commit which reads them right.
  - AP01 to AP05: a noun in apposition ("<A>, the <B> subsidiary, ...") says what the first company is and opens no list; the
    members of a list are still no subsidiaries of each other.
  - PS50 to PS52, on the variant `possessive-object`: "<Company>'s Chairman <Name>" is one person, and a title with no name
    behind it is none. PS51, on a title of two words, scores the person as a miss on the fan-out flows.
  - NM83 to NM86: people behind titles, in a list or before "of <Company>", are each found; a title alone is no person.
- Bed: CR11 and CR12, on the new variant `compound-low-floor`. A vote cast on a whole compound name counts for its
  remainder and never for its lead. The notes of CR02, CR05 and CR06 say so too; their expected graphs are unchanged.

- **`references/common/domain/`: word lists of a field of work.** `domain/computing@1.0.0` holds `generic_nouns`, the eleven
  computing words the finance example's `generic_noun_lexicon` wrote out ("gpu", "latency", "workload"). A bundle takes the
  list by `{ref: domain/computing@1.0.0#generic_nouns}`, adds a word beside it or takes one out with `{not: ...}`. It is
  no language pack: the words are a field's, not the language's. The finance example's compiled list is what it was.
- Bed: passages ST01 to ST15 for the settings below.
- **What says that a capitalised word is a name is written.** Where a common word is also a name on record,
  `identity_resolution.null_prior` (schema 6.3.55) gains `signal_weights`, one number for each of the four signals of the
  text (`type_evidence`, `name_case`, `document_corroboration`, `embedded_master`), and `midpoint`, which decides an even case.
  They are required, and every bundle here writes the values that were in kgspin-core's code: 1 each, and 0.5. An armed
  `null_prior_by_genre` record is whole: it writes them too.
- **A capital is evidence, by type.** `evidence_weights` has two more required families: `capitalization`, a capital inside a
  sentence, and `sentence_opening`, a capital that opens a sentence on a word that is no ordinary word of the language.
  Every type of every bundle here writes 0, where no vote is cast, so nothing moves.
- Bed: passages NP02 to NP18 and CP01 to CP05 for these, on 11 new variants, and one more made-up master record.

### Changed

- **A stoplist is three lists**: `whole_surface`, `compositional` and `last_word`, each written, `[]` where it is empty.
  The value `match: exact` is gone: it acted as `compositional`, whatever it said. `case: sensitive` now holds for all
  three, where only `last_word` read it.
- **Entry keys nothing read are refused**: on a relationship's anchors all but `tokens` and `bind`; `require_proper_modifier`,
  `capture_patterns` and `use` on keywords; `match`, `referent` and `use` on self-reference; `use` on `ontology.suppress` and on a
  negation cue; `surface: keep`. `zero_determiner` on a stoplist entry, which refined a per-entry `case`, is gone with it. An entry
  with `surface: strip` writes the side it is taken from.
- The compiled bundle carries `entry_matching` and the grouped stoplists, and its `artifact_format` is 5. This needs the
  kgspin-core release that reads it.
- **The lorem bundle declares `tense` for `divested`**, as the finance example does: "plans to divest" is a sale to come.
- **There is one 2Wiki example.** `examples/twowiki` now has the twelve self-reference words, which were all that
  `examples/twowiki-sr` added; the `-sr` files are gone.
- **A list the engine reads is written, empty where there is nothing in it.** It could be left out, which read the same as
  empty and looked like an oversight. This covers a type's and a parent label's `anchors`, `keywords`, `stoplist` and
  `negation`, `ontology.suppress`, a relationship's `subject_types`, `object_types`, `excludes`, `anchors`, `negation`,
  `cue_fold` and `contradictors`, both seats of an anchor's `bind`, `protagonist.self_reference`, and every `vocabulary`
  list. The vocabulary may still come from an `include`: `en-defaults@1.1.0` now writes all of it, `determiners` (the two
  determiner lists together) and `list_introducers` (empty) among them. `fill` writes what a source leaves out.
- **Three numbers kgspin-core held are settings.** A negation entry writes its `window`; an anchor with `birth: true`
  writes its `birth_max_tokens`; a type with `span_completion: enabled` writes `span_completion_max_extension_tokens`,
  how many tokens a completion may add. All three stand here at the value that was in force (3, 4 and 4).
- **`tuned_with` records what a model reads**: `reads`, the text encoder of a name detector as `name@revision`, compared
  with the run's own.
- **kgspin-core refuses a key the schema does not declare**, as the compiler here does.
  `python -m scripts.compiler.declared` prints the table it reads.
- **The rapid flows run no name detector but spaCy.** `discovery_rapid` and `fan_out_rapid` write `models: {}` on the
  relationship steps that asked GLiNER about a seat no other evidence typed, so they name and load no GLiNER and run on a
  machine without it. The balanced and deep flows are unchanged. The lorem flow variants `lorem_rapid` and
  `lorem_fan_out_rapid` follow. This needs the kgspin-core release that reads an empty map.
- **The finance example states an offer from a compound name on every flow.** `compound_formation.enabled` is `true`: where
  "<Maker> <Product>" stands as two names, the maker offers the product.
- **The finance example's `is_subsidiary_of` takes the English pack's negation markers by reference**, as its other
  relationships do. Its own three words left out "no longer", "former", "formerly" and "previously", so "formerly a
  subsidiary of" stated a present one.
- **The bundles here write the precision block once.** The compiled value of each relationship is what it was, but for one
  phrase: "is almost absent" leaves `inversion_cues`. It stands after what it is about, so it introduced and denied
  nothing.
- **An entry of `reject_pattern` is a pattern record** (`{key, pattern, meaning}`), as in every other pattern list. A bare
  string is refused.
- **`surface_policy` is a required setting, and says what a compound name's split does.** kgspin-core now raises the
  whole, the lead and the remainder of "<Maker> <Product>" and lets evidence choose; the remainder's type says how a split
  that stands is written: `maker_retaining`, `core`, or `whole`, which cuts nothing and is the starting value `fill`
  writes. The finance example keeps `maker_retaining` on its products, the 2Wiki example writes it on its own and `whole`
  on every other type, and the lorem bed's products move from `core` to `maker_retaining`.
- **Every flow writes `cut_name_master_min_families`** in its `observe_type` policy, at 1: how many other evidence families
  must agree before a master-data vote counts for a name cut out of a longer one.
- **The bundles here write the record where they relied on the merge.** The finance example joins people by title,
  accents, case and initials, then by `ordered_tokens` (two words, one of them whole) and `lone_token`, and names them by
  the fullest word at each place; companies by article, legal form, case and the terms a document defines; offerings by
  article and case. The 2Wiki example joins people as the finance example does but for `lone_token`, which it does not list:
  one word alone joins no name there. Every other type joins as before. The
  lorem bundle declares companies and offerings only.
- **The flow names the models; the bundle says what their labels mean.** Each flow writes `name@revision` for its
  parser (`dependencies.syntax_model`), its detectors (`models` on a step) and its relation model (`model` on a step),
  and the address and sha256 of a model installed as a package (`dependencies.model_archives`). All flows here name the
  models they ran before. In a bundle, `ner_models` keeps `label_map` (now by label, whichever model gives it), `merge`
  and `dependency_roles`; its `models` are refused, and so are `relation_model.backend`, `.model` and `.revision`, and a
  genre's `ner_models_override`: a genre may not change a model. The compiled `ner_models` is the block as written,
  without the registry's text or a digest. This needs the kgspin-core release that reads it.
- **`tuned_with`**: a tuning tool may write the models that ran while it tuned a bundle. The compiler checks its shape,
  copies it to `compile_provenance.tuned_with`, warns where its digest no longer matches, and uses it for nothing else.
  No bundle here carries one.
- **A cue's fold no longer depends on the flow.** kgspin-core has one surface engine, so the compiler's note that some
  `cue_fold` values were not read under the first one is gone. No bundle changes.
- **Every setting is written in the bundle.** Schema 6.3.55 marks each field a bundle must write (`required:`), and states
  as `bootstrap:` the value to start from. The compiler refuses a bundle that leaves one out and names every one; neither
  it nor kgspin-core supplies a value. This covers the numbers (weights, floors, thresholds, windows, counts), each
  relationship's settings, a type's settings, and each evidence family's weight on each type. 6.3.54 ships beside it as history.
- **`python -m scripts.compiler.fill` writes the missing ones.** It inserts the schema's starting values into a bundle
  source, or kgspin-core's into a flow's steps, prints what it wrote and changes nothing that is there. It holds no
  value of its own.
- **"Off" can be written.** New values: `none` for `protagonist_role`, `reading_order_first_seat` and
  `formation.possessor_seat`; `any` for a seat's `seat_prior_seeding_floor`; `refuse` for
  `precision.licensing_cue.weight` and `formation.clause_licence_weight`; `bound_anchor` for
  `formation.object_typing_by_role`, where only an anchor that binds its own object types it. `relation_model.relation_threshold` may be
  null: each step then uses its own cut-off. `relation_model.labels_per_pair` is a map of its two counts.
- **The name detector is asked in the declared labels, always.** `gliner_label_mode` and `gliner_label_aliases` are gone,
  and with them the mode that asked for type ids. A type with no `model_label` is not asked about. The compiler refuses
  both keys as undeclared.
- **The examples, the flows and the lorem bed write every setting**, at the value that was in force, and the examples and the bed are at
  schema 6.3.55. The finance example is version 6.3.55. Six lorem variants that showed an undeclared setting now show it
  written off, and are renamed: `starting-numbers`, `first-seat-none`, `formation-switches-off`, `label-share-zero`,
  `member-seat-none` and `titles-none`.
- **The compiler carries the `agentic` block.** `agentic.pre_prompt` and `agentic.post_prompt` stand before and after the
  text in an agentic flow's prompt; the compiled bundle left them out, so they reached no prompt.
- **The lorem bed declares what it relied on.** `bound_subsidiary` states `reading_order_first_seat: subject`; `acquired`,
  `divested` and `is_subsidiary_of`, and the variants `offers-contradictors` and `offers-seat-choice`, state
  `list_member_seat: object`; the four bed flows state `signature_blocks: sentences`.
- **Three starting values move in schema 6.3.55.** The floor for a relation model's proposal is 0.4 (it was 0.5), one
  value for every relationship: the separate 0.3 for `holds_position_at` is gone. The weight of the name detector's family
  (`evidence_family_defaults.gliner`) is 0.8 (it was 0.7). The summed floor, `confidence_floor.mass`, is 0.2, stated at
  `relationship_floor_defaults.mass`. It was 0.3, which one
  trigger word at the default strength did not clear. A bundle keeps the numbers it writes.
- **The schema says one thing about the summed floor**: evidence passes strictly above it. One line said at or above it.
  The engine does not change.
- **Schema 6.3.54: the last word of a name.** `references/schemas/v6.3.54.yaml`, `.surface.json` and
  `.entry-grammar.json` replace 6.3.53's files (which remain in the history); 6.3.54 is the schema floor. An entry of a
  type's stoplist may say `match: last_word`: the type is refused to a name that ends in one of the entry's words, and to
  no other name, and the name may take another type. The compiler and the linter refuse the value on every other list and
  beside `case: positional`. The two stoplists gain the failure code `FP-CAT-WRONG`. The descriptions of
  `relationships.<REL>.contradictors` and of an anchor's `case: sensitive` now say what the engine does. A bundle that
  uses the value needs the kgspin-core release that reads it: an earlier one refuses the bundle at load. Any other 6.3.53
  bundle moves by its version line.
- **Schema 6.3.54 also corrects the failure codes of eleven fields.** `failure_modes` names, for each edit of a field, the
  failure codes that edit cures. Eleven fields had missing and false the wrong way round: raising a penalty was said to
  cure a missing relationship. Corrected, by field:
  - `relationships.<REL>.precision.licensing_cue`: `weight`, `cue_window_tokens`, `refuse_cross_clause`,
    `require_cue_in_clause`, `clause_separators` and `bare_and_is_a_boundary`;
  - `relationships.<REL>.formation.clause_licence_weight`;
  - `seat_choice.sentence_window`, in `relationship_defaults` and in a relationship;
  - `list_vote.min_margin` and `embedded_master_factors.tail_common_penalty`.

  The description of `seat_choice.weights` names the two signals that take worth off (`contradictor` and
  `sentence_distance`), and the README states the rule. The engine reads no failure code, so no graph moves by this. A
  test now holds every field to the rule.
- **The three examples are written at schema 6.3.54** and recompiled; nothing else in them changes. The finance example is
  version 6.3.54. `examples/README.md` states the new hashes.
- **The lorem bed has six passages on the last word of a name** (NW01 to NW06; 341 in all) and a bundle variant,
  `last-word-types`, whose words (`badge`, `badges`, `token`) are the bed's own. NW06 is the known cost: a product whose
  name ends in a listed word is refused. The bed is written at schema 6.3.54 (domain version 6.3.54.0-test.1).
- **The lorem bed has twenty passages on who offers what** (OF01 to OF21, there is no OF05; 335 in all) and two bundle
  variants, `offers-seat-choice` and `offers-contradictors`. They hold a written self-reference beside a named company, a
  possessive before a common noun, a generic word as a product, and words that speak against `offers`. Those words
  (`neighbour`, `visitor`, `argues`, `noise`, `spoil`) are the bed's own and mean nothing outside it; OF21 holds a
  contradictor of `acquired`. The notes of OF01 to OF03, OF07, OF08 and OF14 say what the engine still gets wrong.
- **Schema 6.3.53: what a lost licence costs.** `references/schemas/v6.3.53.yaml`, `.surface.json` and
  `.entry-grammar.json` replace 6.3.52's files (which remain in the history); 6.3.53 is the schema floor. kgspin-core
  judges every reading of a relationship on its own evidence, so a reading that fails the licensing window or the
  clause licence loses worth and the relationship stands on its other readings. Two optional experimental weights say
  how much: `relationships.<REL>.precision.licensing_cue.weight` and
  `relationships.<REL>.formation.clause_licence_weight`, each a number of 0 or more, refused as anything else by the
  compiler. Absent, the failed reading is worth 0. A 6.3.52 bundle moves by its version line; the descriptions of the
  two checks and of their settings say what the engine now does, and those of `protagonist_role` and `first_seat` say
  that the main entity only fills an empty seat. The schema also says how to read an edge: `confidence`, `against` and
  `worth` are three separate fields, and `worth` is the number a consumer should threshold and sort on.
- **The finance example is version 6.3.53**, the schema it is now written at, with no fourth number: its content is that
  of 6.3.52.1. Only the version lines and `source_digest` move in the compiled bundle.
- The example bundles and the lorem bed (domain version 6.3.53.0-test.1) declare `bundle_schema_version: 6.3.53` and are
  recompiled; only the version stamps and `source_digest` move in the examples. The lorem bundle writes both weights at
  1.0 on `acquired`, which costs a reading everything, as leaving them out does.
- **A contrast phrase denies the words it introduces (kgspin-core).** `docs/authoring-a-bundle.md` says what the engine
  does with `relationships.<REL>.precision.licensing_cue.inversion_cues`, and so do that field's description in schema
  6.3.53 and those of `licensing_cue` and `cue_window_tokens` (no effect in a flow that parses). No field moves and no
  bundle changes.
- **Lorem bed: CT01 to CT16 and CX01 to CX10, on contrasts.** The CT passages are the forms a contrast takes: the phrase
  introduces a relationship's word, a company, a company with a possessive, a whole clause; opens the sentence; stands
  twice in one; or introduces nothing ("is almost absent"). In CT16 the denied statement is one a bound anchor seats, the
  reverse of the true one. The CX passages were written to break the rule, and their
  ideal graphs say what the text says, not what the engine finds. EV18, EV26 and EV27's notes say what the engine does.
- **Lorem bed: LW05 to LW07, on what a lost licence costs.** One text whose trigger loses its licence by mistake, with
  the loss priced at 0.1 (LW05, variant `licence-weight`) and at everything, where the relation model's reading holds
  the relationship up (LW06); and two purchases whose clause does not name the buyer, kept by the relation model's
  readings where that loss is priced at 0.1 (LW07, variant `clause-licence-weight`).
- **The finance example is version 6.3.52.** `examples/financial.yaml` has `identity.domain_version: 6.3.52`, the number
  of the schema it is written at, and is recompiled. It had stayed at 6.3.48 since the first release while the bundle's
  content changed, so a consumer that registers bundles by name and version could meet two contents under one version.
  Nothing else in the compiled bundle moves but `source_digest`. A new test records the compiled file's sha256 for its
  version, so a later change without a new version fails. The 2Wiki examples keep 6.3.48, the version of the bundle the
  benchmark ran; `examples/README.md` says how they differ from it, and states the finance bundle's new hash.
- **A finance example whose content changes within one schema version takes a fourth number.** `identity.domain_version`
  is the number of the schema the bundle is written at, then, from the first change of its compiled content under that
  schema version, a count of those changes. The entry below made it 6.3.52.1. The
  schema's own number does not move, and the count starts again at the next schema version. `examples/README.md` states
  the rule.
- **The finance example reads "X's parent Y" as X `is_subsidiary_of` Y.** Three values of `is_subsidiary_of` in
  `examples/financial.yaml` change, and the bundle is recompiled (`examples/README.md` states the new hash):
  - A new anchor `parent` with `bind: {object: [appos_right]}`: the name in apposition after "parent" takes the parent's
    seat, so the possessor is the child. The predicate's own `possessor_seat: object` goes on seating "X's subsidiary
    Y". Where the parser does not read the name as an apposition ("Orvik Corporation's parent Pellam Holdings"), the
    anchor forms no edge and the relation model's proposal gives it, on the two flows that run that model.
  - `confidence_floor.cue_claim: 0.0` (was 0.3), which a relationship with a `bind` must declare. It has no cues.
  - `negation` is `not`, `ceased to` and `ceased` (was the language pack's `negation_markers`). "former", "formerly",
    "previously" and "no longer" say that the ownership is over. The relationship's definition counts past ownership, and
    the `tense` field reads the same four words as past, so "Orvik Corporation's former parent Pellam Holdings" gives the
    relationship with the tense past. A consumer that reads no tense sees an ended subsidiary as a subsidiary. "Ceased
    to" stays a denial: the tense data does not read it.

  `protagonist_role: object` stays. It needs the kgspin-core that seats the main entity only where the text leaves the
  parent's seat empty; an older one turns "X's parent, Y" round when X is the main entity.

  Measured with that kgspin-core on 132 invented sentences that state 125 parent and subsidiary pairs, on
  `discovery_deep` and `fan_out_deep`, against the bundle and engine before. With the subsidiary as the main entity: 61
  and 69 right pairs become 99 and 107, and 48 and 49 reversed ones become 3 and 5. With the parent as the main entity:
  73 and 81 right become 98 and 106, and 9 and 11 reversed become 3 and 5. No right pair is lost. `acquired` and
  `divested` turn the right way in the same sentences where the main entity is the company sold ("<main entity> became a
  wholly owned subsidiary of Y" gave <main entity> `acquired` Y). Costs, each on one sentence, a false edge: "Y, as
  parent guarantor, and Z, as lender, ..."; "X's parent company, not Y, ..."; and "Y sold its former subsidiary X to Z",
  which gives the reverse beside the right edge, as "Y sold its subsidiary X to Z" already did. `fan_out_rapid` has no
  relation model and still misses most of these forms.
- **Lorem bed: nineteen passages for who takes the parent's seat**, PS31 to PS49. PS31 to PS46 run on the new variant
  `parent-anchor`; the lorem bundle does not move.
  - The two noun anchors that seat the possessor differently: "X's parent, Y" (PS31), its mirror "X's subsidiary Y"
    (PS32), a control where the name after "parent" is not in apposition to it (PS35), "X's former parent, Y" (PS36)
    beside "Y is not the parent of X" (PS37), and "X was previously a wholly owned subsidiary of Y" (PS38).
  - The main entity never turns a pair the text writes: it is the child (PS33, PS39), the parent (PS34), or neither
    (PS40, and PS44 with "our" elsewhere in the sentence). "Our subsidiary X" (PS41), "Our parent X" (PS42) and "We are a
    wholly owned subsidiary of X" (PS43) each seat it where they say. A regulator in the sentence takes no seat (PS45),
    nor does one written as the parent (PS46). PS47 is the same rule on `acquired`.
  - A bound anchor's seats outrank a relation model's reversed proposal (PS48).
  - The main entity takes a seat the text leaves empty (PS49, "X is a wholly owned subsidiary."), on the new variant
    `unwritten-main-entity`, which gives `seat_choice.weights.filer_unwritten` a weight. The lorem bundle gives it none,
    and the finance example gives it 0: there the anchor forms no edge from it. `lorem_fan_out` misses PS49's edge, since
    its binder weighs the seats only where the anchor's sentence has two names.
- **Schema 6.3.52: two edge producers get their own names, and the licensing window's settings are declared.**
  `references/schemas/v6.3.52.yaml`, `.surface.json` and `.entry-grammar.json` replace 6.3.51's files (which remain in
  the history), with new hashes in `PUBLIC-CHECKSUMS.json` and the archive test's pin; 6.3.52 is the schema floor.
  - `construction` is an edge read off how two names are written together (a possessive, a name written as another's
    modifier, a maker inside its product's name), filed under `anchor` until now. `agentic_proposal` is an edge an LLM
    asserted, filed under `model_proposal` until now. Each has a cell in the per-source
    `relationships.<REL>.confidence_floor` map and in `relationships.<REL>.evidence_weights`.
  - **Every bundle that declares either map adds the two cells.** Both maps name every producer, so the compiler, the
    linter and kgspin-core refuse one that leaves a cell out; the message on a weight map says where the new weight
    starts. The starting values are the cells the edges leave: `construction` the relationship's `anchor` value,
    `agentic_proposal` its `model_proposal` value. No floor and no weight moves.
  - Four settings of `relationships.<REL>.precision.licensing_cue` that the engine read and no schema declared are
    declared, all optional and experimental: `refuse_cross_clause` and `require_cue_in_clause` (true when absent),
    `clause_separators` (none when absent) and `bare_and_is_a_boundary` (false when absent). A bundle that writes none
    of them behaves as before.
  - An officer-table row and an LLM state no confidence; the descriptions of the `anchor` and `agentic_proposal` cells
    say so.
- The example bundles and the lorem bed (domain version 6.3.52.0-test.1) declare `bundle_schema_version: 6.3.52`, carry
  the two cells and are recompiled; so do the five lorem variants that set a floor or a weight. The lorem bundle also
  writes the four licensing settings, at their defaults (three on `offers`, `require_cue_in_clause` on
  `holds_position_at`). Nothing else in the compiled bundles moves but the version stamps, `experimental_fields` (lorem)
  and `source_digest`. `examples/README.md` states the new hashes.
- `references/contracts/core-evidence-families.json` is copied from kgspin-core's new export: five relationship sources.
- **Lorem bed: a passage for each licensing setting (LW01 to LW04).** Each runs on a variant of its own
  (`licence-across-clauses`, `licence-without-a-cue`, `licence-clause-words`, `licence-and-ends-a-clause`) that changes
  one setting (LW02's also arms the possessive marker and floors the relation model at 1.0, so the setting alone decides
  its edge). The window judges these edges on `lorem_deep`; on `lorem_fan_out` the passages record what that flow
  makes of the same text. EV01 is tagged at the `construction` floor too.
- **The fan-out flows no longer cap the names of a whole document.** `fan_out_deep`, `fan_out_balanced` and
  `fan_out_rapid` set `birth_slugs.policy.top_k: 50`, which kept only the 50 names a document writes most often. A long
  document holds hundreds, and the officers, targets, subsidiaries and rivals it writes once or twice were dropped
  before any model read them. The setting is gone from the three flows; `max_candidates_per_role: 50`, a limit per
  sentence, stays. Expect on long documents: many more fan-out relationships, false ones among them; more entities; and
  a slower run, because the models and the binder judge more names. A document of 50 names or fewer is not affected by
  this.
- **In `fan_out_deep` the relation model runs after `claim_spans`.** `enrich_relation_model` ran before it, so a name
  born there ("Corvexa® Desk Lamp", which the capitals rule cuts at its mark) was never offered to the relation model.
  This can add relationships to a document of any length. `fan_out_balanced` and `fan_out_rapid` have no
  relation-model step and keep their order.
- Known limits of the fan-out flows after both changes: a name born in `claim_spans` still gets no vote from the entity
  models, which run before it; the piece the capitals rule took ("Corvexa") stays beside the whole name, with a
  relationship of its own; and a name that is not a run of capitalised words is found only in a sentence whose cues
  claim it.
- **Lorem bed: a long document (LD01) and a name born by the span claim (SC01).** LD01 states an officer, an
  acquisition, a subsidiary, a product and a rival once each among ninety made-up places named twice each; with
  `top_k: 50` put back, `lorem_fan_out` loses four of the five and kgspin-core's wiring check fails. SC01 is one
  sentence whose relationship forms only where the relation model runs after `claim_spans`. Both run on `lorem_deep`
  too. `lorem_fan_out` takes both flow changes; the lorem bundle and `lorem_deep` do not move. New tests
  (`tests/test_fan_out_flows.py`): no flow sets `top_k`, the relation model comes after `claim_spans`, and
  `lorem_fan_out` is `fan_out_deep` with graduation floor 0.
- The flows' sha256 change: `fan_out_balanced` is now
  773cedf7245a033fc8549ca293465eea57d2684856f2ca6207b58b375113d5f3; `fan_out_deep`
  116476bffb281cd015b9bb7ad12c48964b9390f545ec041d420148ca97aea747; `fan_out_rapid`
  7cba12faee0a4a760000414cea6dc1e0d6042a8a1df5f54f816fa44815eec7a2. `PUBLIC-CHECKSUMS.json` records them.
- **Lorem bed: forty-nine passages on what a relationship rests on.** EV01 to EV0L: what forms a relationship (a
  possessive, a list, a cue, a relation model) and which of them a trigger's licence can speak of. EV10 to EV25: what a
  contrast ("rather than", "instead of", "without") takes back, and what it leaves. EV30 to EV34: a declared
  contradictor on a summed floor and on a floor per source. EV40 to EV43: endpoints that must be what they are on their
  own evidence. EV50 to EV55: a title before a name. EV70 to EV73: one witness each for a list below its header, a
  product named after its maker, two members of one list, and a row of an officer table; each names in `readings` the
  reading that must have formed it. EV26 and EV27 show how far a contrast may reach. Each ideal graph
  is what the text says; the engine misses some of them, and a passage's `note` says which are known misses. They run on
  `lorem_deep`, and kgspin-core can run the whole bed on `lorem_fan_out` too (`lorem --flow lorem_fan_out`). Seven
  bundle variants come with them: `contradictor-mass`, `contradictor-floors`, `contradictor-model-floor`,
  `leader-title-cue`, `compound-offers`, `competitors-pairs` and `officer-table-rows`. Eight more fields have a passage:
  `offers`' `negation`, and `precision.licensing_cue.inversion_cues` on `is_subsidiary_of`, `acquired`, `divested`,
  `offers` and `competes_with`, `surface_policy` on COMMERCIAL_OFFERING, and `precision.licensing_cue.enabled` on
  `holds_position_at`. A test holds the manifest to the passages there are. PS02's note now says which of its two
  readings has a licence to lose. The lorem bundle does not move.
- **Lorem bed: thirteen passages for corrected extraction behaviour.** On the fan-out flow variant: CN01 to CN04 (a name
  written with a comma before its legal form: alone, first in a list, before "and", and with a second comma), CN05 (the
  control: a place and its state after a comma), CN06 and CN07 (a person with letters after the name that are also a
  legal form) and LF01 (a legal form of several words). On lorem_deep: NG15 (a negated
  pair whose endpoint has no recorded span), NG16 (a sentence that denies a relationship and a later one that states
  it), LC01 (a capital dotted I before the anchor), LU01 (a colon list after an abbreviated name, on the variant
  `competitors-co-members`) and MR02 (two master records with one surface; `master-data.json` gains them). Each ideal
  graph is what the text says, whether or not the engine reaches it.
- `docs/authoring-a-bundle.md` says where the engine reads `case: sensitive` (everywhere the entry is matched; the
  schema's guidance text, which names one place, is corrected with the next schema version) and which misspelled
  settings it refuses at load.
- **The finance example reads dates and tenses.** `examples/financial.yaml` sets the experimental relationship fields
  `when` and `tense` to `true` on all six relationships, as the lorem bundle does on its own, and is recompiled;
  nothing else in the bundle moves. The fields decide no edge: on 332 invented sentences the entities and edges are the
  same with and without them, on `discovery_deep` and `fan_out_deep`. **A run of this bundle must now be given the
  relationship-field data** (`--relationship-fields-data references/lexicon/relationship-fields-en-0.2.0`); the
  extractor refuses a bundle that declares fields without it. `examples/README.md` states the new hash.
- **Schema 6.3.51: a relationship's timeline (experimental).** `references/schemas/v6.3.51.yaml`, `.surface.json` and
  `.entry-grammar.json` replace 6.3.50's files (which remain in the history), with new hashes in
  `PUBLIC-CHECKSUMS.json` and the archive test's pin; 6.3.51 is the schema floor. One optional field is added and
  nothing else changes:
  - New `relationships.<REL>.timeline: {family, marks}`, beside the relationship's definition. `family` names what the
    relationship speaks of, shared by the relationships that speak of the same thing; `marks` says whether stating it
    means that thing holds (`state`), begins (`start`) or ends (`end`). It is for a consumer that keeps every statement
    (a graph store) and works out what holds now. Absent, nothing is filled in and nothing is inferred: the consumer
    keeps the statements and reports the current state as unknown.
  - It is set once by a person (`BOOTSTRAP_ONLY`, no tuning mode). No extraction step reads it, so it changes no
    extraction output.
  - The members of a family run in the same direction. The compiler and the linter refuse (`scripts/compiler/timeline.py`):
    one key without the other or an extra key; a value outside `state | start | end`; a family name that is not
    lowercase letters, digits and underscores; a family with only an `end`; a family that has the name of a
    relationship outside it; and a family whose members differ in `direction`, name different seats in
    `hierarchy.parent_seat`, or share no subject type and object type. They warn when a member that declares a
    `hierarchy` joins one that does not. Two opposite relationships with the same types on both seats and neither
    sign are not detected; the authoring guide says so.
  - Compiled verbatim into `relationships.<REL>.timeline`, present only when declared (compiled shape table v12).
- The example bundles and the lorem bed declare `bundle_schema_version: 6.3.51` and are recompiled. `financial`
  declares a timeline on all six relationships (`acquired` and `divested` are the start and the end of one family),
  the 2Wiki examples on seven of 26, and the lorem bundle (domain version 6.3.51.0-test.1) on seven of 14; the rest are
  left out because the answer is not clear or the fact cannot stop once it is true. Nothing else in the compiled
  bundles moves but the version stamps, `experimental_fields` and `source_digest`. No lorem passage is added: there
  is no extraction behaviour to exercise. `examples/README.md` states the new hashes.
- `v6.3.51.entry-grammar.json` names the sha256 of its own version's schema and surface files under `provenance`
  (6.3.50's named 6.3.49's).
- `docs/authoring-a-bundle.md` gains "What a statement says over time". Tests: `tests/unit/test_timeline.py`.
- **The English pack lists the possessive clitic in capitals too.** `linguistic/en@7.0.0#possessive_clitics` gains ’S
  and 'S, in that order: kgspin-core has every local model read a clitic in the first form listed with its letters,
  and the pinned parser model reads a sentence in capitals much better with ’S (and one in mixed case better with 's).
  The lorem bundle's own list and the four compiled bundles follow. An engine older than this change refuses the list
  ("every clitic carries the same letters"), so kgspin-core moves with it.
- **Lorem bed: twenty-five passages for the possessive rules on both flows, and a fan-out flow variant.**
  `references/beds/lorem/flow/variants/lorem_fan_out.FLOW.yaml` (EXPERIMENTAL) is fan_out_deep with graduation
  floor 0, run by a passage whose `passage.json` names `"flow_variant": "lorem_fan_out"`. On it: PS06 and PS11 (a
  trailing possessive clitic is taken off a name and one inside it never cuts it, with a straight and a curly
  apostrophe), PS07 (a noun anchor: the possessor is seated as the parent by the weighted seat choice), PS10 (PS07's
  sentence with the anchor floor raised, on the new variant `subsidiary-anchor-floor`: the refused anchor edge leaves
  the model's proposal standing), PS12 (each member of a list is judged on its own pair, on the new variant
  `acquired-enumeration`), PS15 (a written self-reference stands at its own length), PS16 and PS17 (a possessor and
  what it possesses are two names, with a straight and a curly apostrophe), PS18 (two legal names a model reads as one
  span), PS19 (a company, a title and a person in one capitals run), PS20 (a list of possessives in one run), PS21 (a run
  longer than the name a model reads whole), PS22 (a possessor that ends on its legal form's period), PS23 (a sentence the
  models read otherwise when its apostrophe is curly), PS24 (a possessor whose possessive is the apostrophe alone) and
  PS25 (every pair of a list of rivals, on the new variant `competitors-co-members`), PS26 (a run ends where a
  quotation in single marks closes), PS28 (a possessor and its clitic in capitals), PS29 (one edge where a short name
  resolves to the full one after its edge was formed) and PS30 (one rival, on PS25's variant). On lorem_deep: PS08 and PS14
  (a possessor of a word the cue is not about casts no possessive vote), PS09 (PS07's sentence) and PS13 (the
  possessor of the noun the cue modifies does), and PS27 (a sentence in capitals). The lorem bundle's `is_subsidiary_of` now declares
  `formation.possessor_seat: object`, `seat_choice.anchor_complement_seat: subject`, `anchor_possessor_seat: object`,
  the `possessive`, `anchor_complement` and `anchor_possessor` weights, and the anchor "wholly owned subsidiary"; the
  compiled file, manifest and checksums follow.
- **Schema 6.3.50: the possessor's seat.** `references/schemas/v6.3.50.yaml`, `.surface.json` and
  `.entry-grammar.json` replace 6.3.49's files (which remain in the history), with new hashes in
  `PUBLIC-CHECKSUMS.json` and the archive test's pin; 6.3.50 is the schema floor, and the compiler and the linter
  refuse a 6.3.49 bundle as older. Only text and refusals change:
  - New slot `relationships.<REL>.formation.possessor_seat` (`subject | object`), beside
    `formation.possessive_is_rel_marker`. It is read by every possessive the engine reads: the possessive/attributive
    fixed point ("X's Y", "X Y"), at discovery, seating and the admission gate, and the verb frame's `possessive`
    signal. `subject` forms X -> Y; `object` reverses the edge ("X's unit Y" forms Y -> X); absent forms no fixed
    point. Declaring it arms no weighted seat choice: a relationship with no `seat_choice` block still seats the
    construction directly.
  - `seat_choice.possessive_seat` (per relationship and in `relationship_defaults`) is removed. The compiler and the
    linter refuse it, naming the new field, as kgspin-core does at load.
  - `formation.possessive_is_rel_marker` arms the fixed point and needs that seat: the compiler and the linter refuse
    a marker with no seat, naming both fields (6.3.49's compiler warned), and a value outside `subject | object`. It
    no longer needs `subject_coreference`, whose type list now limits who may be the possessor on either seat (with no
    list: any subject-seat type on the subject seat, the main entity only on the object seat), and the compiler no
    longer warns about a marker's `subject_coreference` when a seat is declared. kgspin-core refuses the same bundles
    at load.
  - A `subject_coreference` type list must be a subset of the types of the seat the possessor takes: the
    `object_types` where `possessor_seat` is `object` (6.3.49 checked the `subject_types` always, which on a
    person-to-company relation left the object seat with no possessor type). An armed marker whose possessor set is
    empty is refused too, naming the fields. kgspin-core refuses both at load.
  - The text states that the possessive's gate runs before its votes: a formation the gate refuses casts no vote
    and makes no claim.
- The example bundles declare `bundle_schema_version: 6.3.50` and are recompiled (version stamps and
  `source_digest`). `examples/financial.yaml` moves its seats beside the markers: `offers` declares
  `formation.possessor_seat: subject` and `weights.possessive: {value: 0.0}` (the seat keeps its fixed point's
  possessor on the subject, and the weight keeps the verb frame's `possessive` signal silent, as `none` did);
  `is_subsidiary_of` declares `formation.possessor_seat: object` (its former `possessive_seat`); the other
  relationships' `possessive_seat: none` lines are dropped. The move alone changes no output (measured, both flows,
  with and without a main entity). The extraction output does change, through kgspin-core's possessive gate (it now
  judges a construction before its votes and withdraws a refused construction's births), on `discovery_deep` only;
  `fan_out_deep` is identical (the fixed point does not form on these sentences there). Measured on invented
  sentences, with and without a main entity:
  - "Company's Person": the refused `offers` construction no longer votes COMMERCIAL_OFFERING onto the person, who
    now types CORPORATE_LEADER where it read AMBIGUOUS ("Halvern Corporation's Vera Lisk joined the board of Brisk
    Corporation.", "Brisk Corporation's Vera Lisk sold the Opal Engine to Quarro Corporation.", "Darvale
    Corporation's Orrin Arland advises Brisk Corporation."). No relationship changes.
  - "Company's Title Person": the titled duplicate the refused construction bore is gone with its edge
    ("Halvern Corporation's Chairman Dana Quillon retired." no longer gives "Chairman Dana Quillon holds_position_at
    Halvern Corporation"; "Dana Quillon holds_position_at Halvern Corporation" stays). The output equals the
    marker off.
  `examples/README.md` states the new hashes. The 2Wiki examples move by their version line only.
- The lorem bed (6.3.50): `offers` and `advises` arm the marker, so each declares `formation.possessor_seat:
  subject`; neither declares a `seat_choice` block. New passages: PS01 and PS04 (a true subject-seat fixed-point
  edge; PS04's possessive stands inside an `offers` verb frame), PS02 (the object seat on the new variant
  `bundle/variants/possessive-object.yaml`, which arms `holds_position_at`'s marker with `possessor_seat: object`; the
  construction's edge replaces the relation model's proposal of the same edge and is removed by that relationship's
  licensing-cue window, and kgspin-core admits the proposal as itself, since the edge that superseded it no longer
  stands), PS03 (the marker off on the new variant
  `bundle/variants/possessive-none.yaml`, forming no edge; tagged at the marker only, since with the marker off the
  seat reads nothing) and PS05 (a refused possessive leaves nothing, its birth included: "Orvik Corporation's
  Chairman Dana Quillon retired this spring." gives no "Chairman Dana Quillon", and "Dana Quillon" with their
  `holds_position_at` edge stays; tagged at `offers`' marker; the bed's flow is a discovery flow, and on
  `fan_out_deep` the fixed point forms no construction on it, so the fan-out side is witnessed by kgspin-core's
  synthetic tests only). GS0189's ideal records its `advises` edge as a false positive, with a note. `manifest.json`
  tags the passages (669 fields, 227 tagged, 174 passages) and `references/FILE-CHECKSUMS.json` holds the new
  hashes. kgspin-core re-records its wiring-check baselines for it.
- Tests: `tests/unit/test_possessive_marker_needs_a_seat.py` (the refusal, the retired `seat_choice.possessive_seat`,
  the compiler carrying the seat and adding no `seat_choice`, the warning skipped for a declared seat, a value
  outside the enum, a list inside and outside the possessor seat's types, an empty possessor set).

- kgspin-core's engine-contract tests are now its wiring check (`kgspin_core.wiring_check`, `tests/wiring_check/`):
  the lorem bed README and the bed-gold test name the new module and paths. The bed-gold test imports
  `kgspin_core.wiring_check.score`, so it needs a kgspin-core release that has the wiring check.
- CI on the experimental branch installs kgspin-core and kgspin-interface from their experimental branches at
  pinned commits (kgspin-interface 62bf42f6263c8f46913d9cb32618a6dc061b3afc), kgspin-core from a local checkout so
  the install records no commit; the pins return to PyPI releases when this work is released. The release workflow
  still tests with kgspin-core 0.3.3 from PyPI.
- The uv overrides no longer name kgspin-errors, which is retired; this package never imported it. The architecture
  test now refuses an import of it in production code.

### Experimental

- The lorem bed adds UD01 to UD07. UD01 to UD06 each run on a bundle variant that leaves one setting undeclared
  (`first-seat-undeclared`, `formation-switches-undeclared`, `member-seat-undeclared`, `label-share-undeclared`,
  `titles-undeclared`); UD07 has a name written in capitals.
- Every value of `surface_policy` is open to every type, a person type included (schema 6.3.55; a change in kgspin-core).
- The lorem bed adds TK01 and TK02: a titled person whose types declare `surface_policy: whole` (bundle variant
  `titles-kept`), or whose leader type alone does (`titles-kept-for-leaders`). The name keeps its title in both.
- The lorem bed adds CR01 to CR10, compound names: a list of rivals each named with its product, with and without cues; a
  maker written only inside its product's name; `whole`; a lead or a remainder below its floor; two types no
  relationship joins; a master-data vote with and without the agreement it needs; all three readings written. They
  run on the bundle variants `compound-keeps-maker`, `compound-rivals`, `compound-whole`, `compound-no-relationship` and
  `compound-master`, and one on the flow variant `lorem_deep_master_two`. EV71 no longer asks the fan-out flow for its
  compound edge: the maker's evidence there does not clear its floor.
- The lorem bed adds NT12 and NT13: a titled person "of" one company, sued by another, on a fan-out flow with no name
  detector and on the shared flow; both record a miss. It adds BD01 with the bundle variant `bootstrap-defaults`, which
  leaves out two types' floors and evidence weights and a relationship's strength and floors: the schema's defaults give
  the graph the declared numbers give.
- The lorem bed adds NT07 to NT11: a title beside a name that spaCy reads as a person, on fan-out flows with and without
  a name detector. Without one, spaCy's reading is the name evidence the pack asks for (NT07), and a title with no
  company in its sentence states no relationship (NT10). With one, only the detector's reading is (NT08, NT09). NT11
  records the cost: a room that spaCy reads as a person becomes a leader. New flow variant `lorem_fan_out_rapid`.
- The lorem bed adds NT05 and NT06: three titled people and one company in a sentence, on the fan-out flow. Each title
  states the position of the name it is written with. Bundle variant `position-by-trigger` rests the relationship on
  its trigger words alone.
- The lorem bed adds PT01 to PT04: a person behind a trigger, where the relationship types that seat by its role. PT01
  and PT02 fill it with a leader (by the seat's vote, and by the vote and a share of the person reading), PT03 has a
  person outside the seat and PT04 a company in it. Bundle variants `leader-seat-by-role` and `leader-share-of-person`.
- The lorem bed adds NT01 to NT04 (a person's title: beside a name on a flow with no name detector, a real fragment of
  a title, and the title off the name on the fan-out flow), NP01 (a common word the text reads as a company keeps its
  master record) and SG01 and SG02 (one sentence with the subject within reach of the trigger and out of it,
  `formation.subject_clause_gap_tokens`), with the flow variant `lorem_rapid` and the bundle variants
  `subject-gap-four` and `subject-gap-wide`. PS19's note no longer records the title as a miss.
- `references/lexicon/relationship-fields-en-0.2.0`: the relationship-field data adds eight lists. `price_nouns`
  (consideration, price, deal; not proceeds, which a seller receives) and `price_links` (of): the nouns an amount may
  stand under when they hang from a relationship preposition, and the preposition that links such a noun to its
  amount ("for total consideration of EUR 12.5 million", "in a $40 million deal"). `amount_limits` ("less than", "up
  to", ...), `amount_limits_after` ("or more", "or less", ...) and `amount_rates` ("per", "a share", ...): an amount
  written as a bound or a rate is not the relationship's. `payment_verbs` (pay, paid, ...): a governing verb whose
  object is a price ("paid $40 million for X"). `membership_participles` (including, comprising): a participle that
  names a member of what the verb above it is about. `alternative_conjunctions` (or, nor): verbs joined by one offer
  alternatives, so they give no tense, and two dates joined by one give no date. Every other list is unchanged. 0.1.0 is kept as it was; kgspin-core's readers now require the new lists.
- The lorem bed adds RF34 to RF65 (relationship fields): sentences longer than 300 characters whose values and object
  stand after the 300th character, one whose 300th character is a space (RF34, RF35); a line break inside a sentence,
  between the anchor and the object (RF36) and after both names (RF37, a known limit); a legal form ending in a period
  before a parenthesis (RF38, a known limit); participles in a modifier role: "excluding" as a near miss (RF39) with a
  control (RF40), "including" with a control (RF41, RF42), a reduced relative clause (RF43), "as and if declared by"
  off the path (RF44), and near misses where "following", "regarding" or "acquiring" belongs to another event (RF49 to
  RF53); price nouns ("total consideration", "purchase price", "deal") and an impairment charge that is not a price
  (RF45 to RF48); near misses for the amount: another deal's price, a bound and a rate (RF54 to RF56), and a bound
  written after the amount (RF61); a member named through "including" that takes no amount, range or open range from
  its group (RF57 to RF60) and one whose year the parser hangs on the group (RF63, a known limit); and a past and a
  present verb sharing one object, read present (RF62); a member dated in its own phrase (RF64); and two dates
  offered as alternatives (RF65).
  `manifest.json` tags them at the fields they exercise, and `references/FILE-CHECKSUMS.json` lists the new files and
  the new hash of `manifest.json`.
- The lorem ideal graphs move to format `kgspin-lorem-ideal/2`: every gold item names the passages it is read from
  (`passages`). `absent_entities` rows become objects (`name`, `passages`), and `no_other_relationships` becomes an
  object holding only `passages`; nothing else in the rows changed. A passage is graded alone, so each item names its
  own passage. A relationship stated more than once in one graded unit now states the same values every time:
  `tests/test_lorem_bed_gold.py` checks both rules on every ideal graph: an item with no passage or a passage outside
  the unit, more than one row for one relationship (a relationship the text states several times has one gold row;
  one relationship is decided as kgspin-core's scorer decides it, with its name normalisation and the `also`
  spellings), two values of one field, and a relationship both stated and stated absent. RF06 is rewritten to follow
  it: its two sentences stated one acquisition with two dates (2018 and 2021); they now state it with one date,
  worded with two tokens of `acquired`'s anchor list ("acquired", then "completed the acquisition of"), and its ideal
  expects 2018 once. kgspin-core's lorem reader reads format 2 only.
- XC0 to XC3 state that Orvik Corporation receives the unit Quintar Corporation (XC0 and XC1: Tessaly divests it to
  Orvik; XC2 and XC3: Orvik bought it), so their ideal graphs add `Orvik Corporation -acquired-> Quintar Corporation`
  beside `no_other_relationships`, which had counted that true edge as wrong. In XC1 to XC3 it is a known limit,
  scored as a miss and recorded in their notes: the buyer is linked to Quintar only through "the unit", named a
  sentence later, and "bought" is not an anchor of `acquired` in the lorem bundle. `references/FILE-CHECKSUMS.json`
  lists the new hashes of every `ideal.json`, of RF06's `passage.txt` and `passage.json`, and of XC0 to XC3's
  `passage.json`.
- Schema 6.3.49 (`references/schemas/v6.3.49.yaml`, with its surface export and entry grammar; 6.3.48's files are
  no longer shipped, and the compiler and the linter refuse a 6.3.48 bundle as older). One general way to mark a
  field experimental: a slot of the schema carries `experimental: true`, and every slot under it is experimental; a
  map slot whose keys come from a key domain may carry `experimental: [key, ...]` instead, which marks only those
  keys. An experimental field is optional; a bundle uses it or leaves it out, and it may change or be removed in a
  later schema version. A bundle carries no experimental flag of its own: a key `experimental` where the schema
  declares none is refused by name at lint and compile (`key.experimental`); a key the schema reads from a key domain
  keeps that domain's message. The compiled bundle lists the experimental fields it writes under
  `experimental_fields` (absent when none), and `v6.3.49.surface.json` lists every experimental field under
  `experimental` and on each field's record. The schema loader refuses any other marker value.
- The sentence window is marked with it: `seat_choice.sentence_window` (in `relationship_defaults` and per
  relationship) and the `sentence_distance` key of `seat_choice.weights`, which the schema text already called
  experimental.
- Relationship fields, `relationships.<REL_NAME>.fields`: one boolean per field a relationship of that predicate may
  carry (`when`, `tense`, `version`, `amount`, `title`), each marked experimental on its own. Compiled into
  `relationships.<REL>.fields` as one entry per field set `true`, `{experimental: true}`, the marker copied from the
  schema so the engine can stamp it on what it writes. An undeclared field is refused like any undeclared key.
- The mentions record switch, `mentions_record: {enabled, labels}`, experimental and off when absent. A kept label
  must be one the bundle's declared NER models emit. Compiled verbatim into the top-level `mentions_record`.
- Master growth settings per entity type, `ontology.<SPACY_TYPE>.<TYPE>.master_growth` and
  `master_growth_by_genre`, experimental and `off` when absent: `mode` (`grow`, `snap_only`, `off`), `match`
  (`threshold`, `ranking` `core` | `source` | `blend`, `blend_weight`, `maker_must_agree`) and `admission`
  (`min_documents`, `min_genres`, `min_same_maker_documents`), with the names and value rules of the growth settings
  file kgspin-interface reads; a genre record replaces the base record. `mode`, `ranking` and `maker_must_agree` are
  set by a person; the threshold, the blend weight and the three admission counts are calibrated values, read at
  ingest and measured by a growth readout, not by an extraction sweep. Refused at lint and compile
  (`scripts/compiler/master_growth.py`): a block a mode does not take or lacks, a missing required key, a blend weight
  without `blend` or the reverse, a decimal outside [0, 1] or with more than six places, a count below its minimum, a
  genre that is not of record, and a type under a parent `key_lists.master_growth_refused_parents` names (`PERSON`).
  Compiled verbatim into `ontology.effective_lists.<TYPE>`; `master_growth.settings_file` turns a compiled bundle into
  that settings file, and a test checks it against kgspin-interface's reader. CI on the experimental branch installs
  kgspin-interface's experimental commit 62bf42f6263c8f46913d9cb32618a6dc061b3afc for that test and makes it fail,
  not skip, when the reader is missing.
- The example bundles move to 6.3.49 by their version line. Their compiled files differ from 6.3.48's in
  `bundle_schema_version`, `identity.bundle_schema_version` and `compile_provenance.source_digest` (the digest of the
  instance text), and `financial` also gains `experimental_fields: [relationship_defaults.seat_choice.sentence_window]`
  (it declares a sentence window of width 0); nothing else moved. The lorem bundle (domain version 6.3.49.0-test.1)
  declares relationship fields on `holds_position_at`, `acquired`, `divested` and `offers`, growth on
  `COMMERCIAL_OFFERING` (made-up values) and a mentions record; `manifest.json` lists the new fields as `PENDING`. No
  lorem passage is added: what the engine writes for these fields is not built yet. The compiled shape table is v11
  (`relationships.<REL>.fields`, `mentions_record`, `experimental_fields`, all `core_status: pending`).
- `docs/authoring-a-bundle.md` gains "Experimental fields"; `references/schemas/README.md`, `README.md`,
  `examples/README.md` and `references/beds/lorem/README.md` name 6.3.49. `references/FILE-CHECKSUMS.json`,
  `references/schemas/PUBLIC-CHECKSUMS.json` and the stated hashes of the compiled examples are the new files'.

### Added

- Sixteen lorem passages, each with its ideal graph, tagged in `manifest.json`.
  - A legal designation written after a name and a comma (`references/beds/lorem/passages/DT02` to `DT05`): three
    controls where "Federal Savings Corporation" is the bank's designation, not an entity of its own: before ", as
    trustee" (DT02), directly before the verb the whole name governs (DT03), and at the sentence's end (DT04). A
    possessor written there ("Larkspan Corporation's board") is its own entity (DT05).
  - A passive subject written after "<Name>, " (SP01), where no relationship may be formed at confidence 0.
  - The clause licence at a noun anchor (`CL02` to `CL12`). An outer clause's subject (CL02) and a "by" that does
    not introduce the noun's agent (CL04) license no company. An agent phrase (CL05) and a possessor (CL06) license
    their company. A support verb before the noun licenses its subject (CL07, CL08). CL03, CL05, CL08 and CL09 to
    CL12 record known limits in their notes, scored as misses: a reaction verb's subject is licensed like a support
    verb's (CL03); "no" before the anchor is not in the bundle's negation list (CL09); a negated later verb (CL10)
    and an abandoned proposal (CL11) do not negate the anchor; and a "by" phrase is read as the noun's agent
    whichever noun it attaches to (CL12).
  - DT01's and CL01's notes now describe them as regression passages, and the new SP01's note describes it as one.
    `references/FILE-CHECKSUMS.json` lists the new files and the new hashes of `manifest.json` and the changed notes.
- Seven lorem passages for relationship negation (`references/beds/lorem/passages/NG01` to `NG07`), each with its ideal
  graph, tagged in `manifest.json`: a negated `acquired` anchor (NG01) and a negated `competes_with` anchor with the
  two-word cue `no longer` (NG02), where no relationship holds; a `not` outside the declared window of three tokens
  before the anchor (NG03) and a `not` after the anchor, on the side the entry does not declare (NG06), where the
  relationship holds; a negated `divested` anchor beside an un-negated one in the same sentence (NG04), where only the
  un-negated pair holds; E043's words without the negation (NG05); and a negated anchor in a relative clause after
  both names (NG07), where no relationship holds; its `passage.json` carries a `note` naming the known engine gap
  (the edge is admitted). `passage.json` may carry an optional `note` (the bed README says so). `relationships.acquired.negation` and
  `relationships.competes_with.negation` are now tagged. DT01 and CL01 record two possible engine defects as misses (a full name read as another name's
  designation tail; a true model relationship refused once a third company is admitted). OT03's text no longer calls
  its name "named once"; NG09 and NG10 drop claims their passages cannot carry. `references/FILE-CHECKSUMS.json` lists the new files and the
  new `manifest.json` sha256.
- Seven lorem passages for a negated relationship anchor written after both names: an un-negated anchor after both
  names, where the relationship holds (NG08); a negated anchor whose object is another name, which governs that later
  pair only, so the relationship before it holds (NG09); a negated anchor after another name, which does not reach
  back past it (NG10); a negated anchor in a relative clause whose object is the clause's gap, with another name later
  in the sentence, where no relationship holds (NG11); and a negated anchor whose object is a pronoun ("sold to a buyer
  that has not divested it"), where the relationship holds (NG12); a clause break between the later name and the
  negated anchor, where the relationship holds (NG13); and an adverb after the negated verb, a known limit (NG14). NG07's `note` now says the negated anchor governs
  the pair; its ideal graph is unchanged.
- Nine lorem passages for a trademark sign glued to the word before it: TM01, where a detector can propose the sign
  alone and no name may start at it ("® Index"); TM02, where names that end with a sign or carry one inside stay as
  written; TM03, where a possessive owner ("Larkspan Corporation's") is a name of its own and not the head of the
  index; TM04, where the first word of a sentence ("Today") is not taken into the name; TM05, a table row whose name
  stays whole; TM06 and TM07, a table row and a sentence opening on a name, recorded as known limits; TM08, a number
  inside a name; and TM09, quoted and bracketed names. All are tagged at
  `ontology.effective_lists.COMMERCIAL_OFFERING.anchors`.
- Four lorem passages for one name, one type per document: a leader's name written four times, one occurrence with
  the role and company (OT01); one name written four times with no cue (OT02); a leader's name written twice (OT03);
  and a lender's one-word name written once more as the ordinary word (OT04). Each ideal graph is the human reading of
  its passage. `relationships.holds_position_at.anchors`, `evidence_weights.COMPANY.gliner.value`,
  `evidence_weights.COMPANY.spacy.value`, `ontology.effective_lists.PERSON.confidence_floor`,
  `ontology.effective_lists.CORPORATE_LEADER.confidence_floor` and `ontology.effective_lists.COMPANY.confidence_floor`
  are now tagged. `references/FILE-CHECKSUMS.json` lists the new files and the new `manifest.json` sha256.

## [0.2.2] - 2026-12-17

The entries below were written as each change landed, so a sha256 an entry gives is the file's value right after
that change; a later entry may change the same file again. The files this release ships have these sha256:
`references/schemas/v6.3.48.yaml` f2913ed8862ffca3d5351a93a0925b35755c74126d7639852faf2230b699ca31;
`v6.3.48.surface.json` 59db24baa02cdb55639c1620d8562c1b74ffa829e806e92e31cf04f33d9a2218;
`v6.3.48.entry-grammar.json` b680dc05930e702d7f61109862ef928ca5e50715ba7108c2eba8198af8a4034c.
`references/schemas/PUBLIC-CHECKSUMS.json`, `references/flows/PUBLIC-CHECKSUMS.json` and
`references/FILE-CHECKSUMS.json` list every shipped file's sha256.

This release needs kgspin-core 0.3.3: the compiled examples name it, and the schema's seat-signal list includes
`sentence_distance`, which kgspin-core 0.3.2 does not have.

### Added

- The lorem bed, `references/beds/lorem/`: a made-up domain for engine testing, not for use. It holds the lorem
  bundle and its compiled form, its flow and genre, its master-data records, `manifest.json` (every field of the
  bundle and the passages that exercise it), and the test passages, each with the fields it exercises and an ideal
  graph written by hand. kgspin-core's engine-contract tests read it at a pinned commit.
- `references/masterdata/lorem/snapshots/`: the master-data snapshot pointer the lorem bundle names.
- `references/lexicon/wordnet-3.0/`: the WordNet 3.0 ordinary-word list, with its LICENSE and the sha256 of each
  file; the lorem check reads it by default.
- The sentence window, declared in the 6.3.48 schema in place: `relationship_defaults.seat_choice.sentence_window`
  (`anchor`, `cue_claim`, `model_proposal`: the sentences on each side of a hit whose candidates compete for its
  seats) with a per-predicate override `relationships.<REL_NAME>.seat_choice.sentence_window` (`anchor`, `cue_claim`),
  and the seat signal `sentence_distance` in the `seat_choice.weights` key domain, which prices it. Absent or 0 means
  the behaviour before it. The window is EXPERIMENTAL: off by default and not yet measured on real documents; the
  schema's field descriptions list its known limits. The finance example (`examples/financial.yaml`) declares it
  off, a width of 0 for each producer in `relationship_defaults.seat_choice`, and its output is unchanged. The 2Wiki
  examples do not declare it. The lorem bed sets it on three predicates (`acquired`, `divested`,
  `is_subsidiary_of`) for its window passages. The schema files' sha256 change (`v6.3.48.surface.json` gains two
  slots; the values this release ships are listed above); `v6.3.48.entry-grammar.json` names both in its
  provenance. `PUBLIC-CHECKSUMS.json` and the archive pin record the
  new hashes.

### Changed

- The `compile` and `dev` extras require `kgspin-core>=0.3.3,<0.4` (was `>=0.3.0,<0.4`): earlier engines do not
  have the `sentence_distance` seat signal the 6.3.48 schema now lists.
- `uv sync` installs kgspin-core 0.3.3, kgspin-errors 0.1.1 and kgspin-interface 0.59.1 at exact versions from PyPI
  (`[tool.uv] override-dependencies`); before, it took kgspin-core 0.3.2 from its git tag, whose install record names
  a commit, so a fresh compile did not match the shipped compiled files and `uv run pytest` failed. The release
  workflow and `tests/test_wheel_install.py` test with kgspin-core 0.3.3.
- `README.md`: the schema declares 261 fields (24 calibrated), not 259; the per-section table counts the two
  `sentence_window` fields.
- The four shipped bundles are compiled from their sources with kgspin-core 0.3.3, and a fresh compile of each is byte
  for byte its shipped compiled file; the expected-failure marks on the twowiki and twowiki-sr byte-identity checks
  are removed, with the test that described their differences. The three language packs'
  (`references/common/linguistic/en@7.0.0.yaml`, `global@1.0.0.yaml`, `en-defaults@1.1.0.yaml`) descriptions are
  reworded as plain descriptions; no list changed. New sha256: `en@7.0.0.yaml` `4a3d8bce…`, `global@1.0.0.yaml`
  `e952b81d…`, `en-defaults@1.1.0.yaml` `7a3e0da4…`; `examples/twowiki.compiled.json` `2a945b5d…`,
  `examples/twowiki-sr.compiled.json` `5e9724e4…`, `examples/financial.compiled.json` `94be966d…`
  (`references/beds/lorem/bundle/lorem.compiled.json` is unchanged). Against the files they replace, the compiled
  bundles differ only in `compile_provenance` and in the list records the engine drops at load
  (`<list>__origins`, `<list>__removed`); no value the engine reads changed.
- Two maps take their keys from a named list in the 6.3.48 schema, edited in place: a type written
  `map <KEY> in key_lists.<list> -> <VALUE>` admits exactly the members of the schema's new `key_lists.<list>`, and
  the linter (exit 1) and the compiler (exit 2) refuse any other key (`key.undeclared`). `seat_choice.weights`
  (under `relationship_defaults.seat_choice` and `relationships.<REL_NAME>.seat_choice`) takes
  `key_lists.seat_signals`, kgspin-core's seat signals; `ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.evidence_weights` takes
  `key_lists.evidence_families`, kgspin-core's evidence families. A test compares each list with the installed
  kgspin-core. An evidence-weight cell now lists the keys kgspin-core reads, one record or the other: a number
  0-1, `{value, lineage?, normalization?, subtype_prior?}`, or `{table}` alone; any other key, or `table` beside
  `value`, is refused. Every shipped bundle lints and compiles as before, to the same bytes. The sha256 change:
  `v6.3.48.yaml` is now df7d3d6fe16a1c3eb82534d47a5c9c522d95e5b3dedf3f636594772dca4ea112;
  `v6.3.48.entry-grammar.json` (which names it in its provenance) is now
  c1a3df7644701d2ad3365ff7ce86df8bb7985feaee8385ea600430a5434c3031; `v6.3.48.surface.json` is unchanged.
  `PUBLIC-CHECKSUMS.json` and the archive pin record them.
- A record whose keys the schema's type lists is closed wherever it sits, and the compiler (exit 2) and the linter
  (exit 1) refuse a key it does not list: a `map {a?, b}` field, each record of a `list of {a, b?} records`, and each
  mapping value of a `map <KEY> -> ...` whose value side lists one record (for example the `{value}` cell of a
  `seat_choice.weights` signal). Records the schema described only in words are now listed in its own notation, with
  the keys the compiler and kgspin-core read: `relationships.<REL_NAME>.positive_examples` and `.negative_examples`
  (`{subject, object, note?}`), `relationships.<REL_NAME>.contradictors` (`{tokens}`; the `source` key the text named
  is read by nothing and is no longer declared), and `scenarios.questions` (`{text, multi_hop?}`);
  `embedded_master_factors.by_genre` drops a version note from its type. Every shipped bundle lints and compiles as
  before, to the same bytes. The sha256 change: `v6.3.48.yaml` is now
  c7fded83ef9766e14dbf1875fdd0818d60ca4e5fa730e294e5fc4fbbab5e3b9f; `v6.3.48.entry-grammar.json` (which names it in
  its provenance) is now 3f7a707390c07ea453e9b960771c04247af29fd85865d36f188f7c23e42dec84.
- The 6.3.48 schema's `relationships.<REL_NAME>.relation_model` texts no longer describe the removed `glirel`
  backend: `backend` lists `relex` only, and `model` and `revision` say that the default revision goes with the
  default model only; another model must name its revision (or `revision: null`), and kgspin-core refuses the bundle
  at load otherwise. No field was added and no other text changed. The schema files' sha256 change again:
  `v6.3.48.yaml` is now 9f694bc5b704806a7583733c3632fcaba666df79d0e87ca420eff56fe8ade46c;
  `v6.3.48.surface.json` is unchanged; `v6.3.48.entry-grammar.json` names the new hash in its provenance.
  `PUBLIC-CHECKSUMS.json`, the archive pin and `references/FILE-CHECKSUMS.json` record the new hashes.
- The schema files in `references/schemas/` and the flows in `references/flows/` are maintained in this
  repository; changes are made here by pull request, and `PUBLIC-CHECKSUMS.json` in each folder keeps each file's
  sha256 so a reader can verify the files. Only documentation and provenance text changed: comments, two
  documentation strings of `v6.3.48.yaml` (the `surface_why` of
  `evidence_family_defaults.sibling.applies_when.type_source` and the `description` of `entry_adornments`), the
  provenance fields of `v6.3.48.surface.json`, `v6.3.48.entry-grammar.json` and its source declaration
  (`schema-src/entry-grammar.schema.json`), and the first comment line of each flow. No field, type or default of
  the schema changed, and every flow parses to the same content. The usage sidecar schema
  (`references/schemas/ea-sidecar-v1.json`) names its source declaration and that file's sha256 under `x-source`.
  The sha256 change again: `v6.3.48.yaml` is now
  b9974cf8636914d7ced680a57ab80a10eeda714fa418b3effca24a91491ae09a;
  `v6.3.48.surface.json` is now bf2cc1b3492da7b7799e832d3bcbc910fcbd56e855345fd32260090628d1d849;
  `v6.3.48.entry-grammar.json` (which names both in its provenance) is now
  fbc75cc76cbd58d5d56b212fd873d3fc15f6c5b72e03ed0097e9b4b26d981d89; `ea-sidecar-v1.json` is now
  006bbd6b7e4413636f4f9405d503520b9f4391334efe348d7d15535b0acadf4f. The flows:
  `agentic_analyst` c29e8c617c3c629453a991f2cca5a0127efb75941e586a39628c2bfc10720a27;
  `agentic_flash` fc557568a3d42ec436a609512fdcc292e0c6fb0ae9c5e5953bce8df3c70d03fa;
  `discovery_balanced` 7173933a4a236f7cbb996c5faa5dbd671d5261a7802fc51bb9d7248dab63d954;
  `discovery_deep` 09f2d88d5299066c465c2f998dcb1906e56b5806aae058773a99d95956f04736;
  `discovery_rapid` 3122e20606d39e06cd520ce3066d492d21145a3d2434199e63cb68cf8760e15e;
  `fan_out_balanced` 2bc9ae029fb1063bd6a85074400ca422082c40e0ddd9b8d5a3fb9975fd7d5cce;
  `fan_out_deep` dcc5606ec3573a7a9e655e2a6dab98238e830979a6938bd9d3d48c73a7808af1;
  `fan_out_rapid` 07da72c90f8d6aea1df8e1f6cb1cdc5714758ff4093b363834ce44c2d1b5ca23.
  `PUBLIC-CHECKSUMS.json` and the archive pin record the new hashes.
- Comments in `v6.3.48.yaml` and in the `clinical_trial`, `news_article` and `sec_filing` genre files now name
  only modules and checks in this repository; no value changed. The genre files' sha256: `clinical_trial`
  1ee25065ec95b9c46e8852e523f551ad850caff42ea6251fafe2e65931ecd4e4; `news_article`
  ad22bff54d08f6779f58dee9928108fd0bb4acb7b0d4c2665b636d636e6ba38c; `sec_filing`
  53524902f32b8dfdba705695a7a81c7fb12a4b5971809e3efd513c6ab4eb958d. `normalizers-grandfathered.yaml` (each
  row's `genre_sha256`) and `references/FILE-CHECKSUMS.json` record them.
- `references/contracts/core-evidence-families.json` records the new sha256 of kgspin-core's evidence-family
  file; family, detector and relationship-source names are unchanged.

- The compiler and test names no longer carry the schema number. `scripts/v63/` is now `scripts/compiler/` (in the
  wheel, `kgspin_blueprint.scripts.compiler`), and `scripts/v63/compile_v63.py` is now `scripts/compiler/compile.py`
  (`python -m scripts.compiler.compile`; `kgspin-blueprint compile` is unchanged). `kgspin-blueprint env` prints
  `KGSPIN_GENRES_DIR` and `KGSPIN_FLOWS_DIR` in place of `KGSPIN_V63_GENRES_DIR` and `KGSPIN_V63_FLOWS_DIR`. The
  test fixture is `tests/fixtures/conformant-bundle.yaml`, and the test files are named for what they test. There
  are no aliases for the old names. The schema files, the bundle files and the compiled output are unchanged.
- The genre, flow and bundle files no longer carry the schema number in their names; only the schema files under
  `references/schemas/` do. A genre is `references/genres/<name>.GENRE.yaml` (was `<name>.GENRE-v6.3.yaml`), a flow
  is `references/flows/<name>.FLOW.yaml` (was `<name>.FLOW-v6.3.yaml`), and an example bundle is
  `examples/<name>.yaml` with `examples/<name>.compiled.json` (was `<name>.v6.3.48.yaml` and
  `<name>.v6.3.48.compiled.json`); the lorem bed's bundle, flow and genre follow the same pattern. Each file states
  the schema it was written for in its own version field (`identity.genre_schema_version`,
  `identity.pipeline_schema_version`, `identity.bundle_schema_version`). `genre_path`, `flow_path`,
  `example_bundle` and the compiler find the new names; there are no aliases for the old ones. The file contents and
  the compiled bundles are byte-for-byte unchanged, apart from two comments in the lorem bed's flow and genre that
  name another file; the checksum files and the lorem manifest record the new names.
- The uv overrides name kgspin-core 0.3.2, kgspin-errors 0.1.1 and kgspin-interface 0.59.1.
- The header comments of `references/normalizers.yaml` and `references/normalizers-grandfathered.yaml`, and the
  `_what` note of `references/contracts/core-evidence-families.json`, name the modules under `scripts/compiler/`;
  `references/FILE-CHECKSUMS.json` records the three files' new sha256. No other field of those files changed.
- A `master_data` reference must pin its snapshot by hash (`master/<domain>/<set>@sha256-<64 hex>`), and the
  linter now refuses `@current` (and any other tag) exactly as the compiler does, with the same code and text,
  `validator.master_data.version`. The compiler's own `compile.master_data.current_unset` refusal is gone.
- A bundle that declares a version this package has no schema file for (for example 6.3.49 or 7.0.0) is refused
  by the compiler (exit 2) and the linter (exit 1) with its own message, `compile.schema_version.unknown` /
  `lint.schema_version.unknown`, naming the version and the versions available, instead of
  `compile.key.undeclared`. A version below 6.3.48 keeps the `schema_version.older` refusal.
- Text that described removed tools no longer does: comments and documentation strings of `v6.3.48.yaml` (the
  amendment check, the migration tool, the retired-key module, the evidence-family generator, test files that are
  not shipped, and `scripts/v63/` paths, now `scripts/compiler/`), the copies of those strings in
  `v6.3.48.surface.json` and `v6.3.48.entry-grammar.json` (whose `provenance.readers` now name `scripts/compiler/`),
  the `master_data` description (`@current` is refused), comments of the `clinical_trial`, `news_article` and
  `sec_filing` genre files, the `ingest.note` of `arxiv_paper`, the header comments of `references/normalizers.yaml`
  and `references/normalizers-grandfathered.yaml`, the `_what` and `_why_not_read_live` notes of
  `references/contracts/core-evidence-families.json`, and the lorem bed manifest's `generator`. No field, type,
  default or allowed value changed, and the four shipped bundles compile to the same bytes. The sha256 change:
  `v6.3.48.yaml` is now d44ec3b47d793f1f43bb75d59004512cb1cc4c6923884ca1d3c5fba7fae7f247;
  `v6.3.48.surface.json` is now 59db24baa02cdb55639c1620d8562c1b74ffa829e806e92e31cf04f33d9a2218;
  `v6.3.48.entry-grammar.json` (which names both in its provenance) is now
  968a48c92ef871695b76d9bc0178c7cf8ad7170a0543826e0d5ee00a536b8d99; the genre files `clinical_trial`
  9f4e9e3f3e7faf541c531064490379d03064ec2d45876695af32c455dcc65803, `news_article`
  a61fb653d57672f241bd7e76a9b97c13643edb396f17e757b4d65150ce40b906, `sec_filing`
  65c3acf360e188b881f9905367e9cea669e4f627ac3e8e407ff0d57588d1a541 and `arxiv_paper`
  310c8a2cda8ce82ba4bf3d8dcbccee60165308a7c76124e6c69b78f922bb3501. `PUBLIC-CHECKSUMS.json`, the archive pin,
  `normalizers-grandfathered.yaml` (each row's `genre_sha256`) and `references/FILE-CHECKSUMS.json` record them.
- Documentation text in the 6.3.48 schema, edited in place: the entry-adornment `grounding:` notes no longer cite
  line numbers of an unpublished schema file, the `session` and `ported_leaves` examples use neutral session ids,
  and the measurement notes of `relationship_floor_defaults` and `evidence_family_defaults` describe the filings they
  were measured on instead of naming them. No field, type or value changed, and every shipped bundle compiles to the
  same bytes. In `references/ner_models.yaml` the reserved parent's note is keyed `note:` (nothing reads it) and an
  override reason drops a date. The sha256 change (`v6.3.48.yaml` changes again below, under Fixed):
  `ea-sidecar-v1.json` is now a25302719ba2ca938ae5dbcc3e7893f149161061bbd95575c785d187424f46f6 (its source's wording changed, and it names
  the source's new sha256); `references/ner_models.yaml` is now
  1a3ea3dcf670b2ee7e3db77d8b3d76b935f9932397687460da8dbe558289e850. `PUBLIC-CHECKSUMS.json`, the archive pin and
  `references/FILE-CHECKSUMS.json` record them.
- A compile whose carry assertions fail (the compiled artifact would not hold what the bundle declares) is refused
  like any other stage: exit 2, the failed assertions and a `REFUSING to compile` line, and nothing written. Before,
  it wrote the artifact and exited 1. The assertions run before the file is written.
- `lint` and `compile` read every YAML text with one loader, PyYAML's pure-Python safe loader, whatever way PyYAML
  was built, and parse each distinct text they read once per process (the bundle, the schema and the language packs
  the blueprint itself reads; kept by the sha256 of the exact text, so a changed text is parsed again; each reader
  gets its own copy; a text that does not parse is parsed afresh each time). The packs kgspin-core's list layer reads
  are parsed by kgspin-core. Any YAML syntax error, a byte that is not UTF-8 text and an unpaired surrogate escape
  are refused by both commands (`lint` exit 1, `compile` exit 2, nothing written) with the parser's line and column;
  a suggested quoting repair is printed only when the repaired text parses.
- CI installs kgspin-core from a wheel built at the pinned commit rather than from the git URL, so the install
  records no commit and a fresh compile matches the shipped compiled files; CI and the release tests install
  CPU-only torch in kgspin-core's range (`>=2.11,<2.16`) first.

### Removed

- `lint --schema <file>` and `compile --require-engine <commit>`. The linter checked a bundle against the named schema
  while the compile stages it runs used the schema the bundle declares, and only the compiler could require an
  engine commit. Both commands now read the same inputs and take no option the other lacks: the schema is the version
  the bundle declares, and the engine is the installed kgspin-core (or the checkout a `KGSPIN_BLUEPRINT_CORE_PINS`
  pin file names), recorded in `compile_provenance.engine`.

The package is now the compiler and the linter of a 6.3.48 bundle and nothing else. Tests check that every shipped
bundle compiles and lints, that a fresh compile is the shipped compiled file (`tests/test_shipped_bundles.py`), and
what the two commands refuse. Files this release changed are listed under `Changed`, each with its new sha256 where
a checksum file records it; the four shipped bundles compile to their shipped compiled files byte for byte.

- The migration tool (`scripts/compiler/migration.py`), the retired-key module (`deprecations.py`) and the
  later-version check (`later_slots.py`). A retired key is refused as an undeclared key, at any depth, by the
  compiler (`compile.check: ... key.undeclared`, exit 2) and the linter (`key.undeclared`, exit 1); the message no longer adds a hint naming its
  replacement. The two slots the schema still declares but lists as retired in its `legacy_key_index:`
  (`identity.linguistic_pack`, `identity.linguistic_packs`) are refused the same way, with the version that retired
  them. The alias and key-value-template rules moved to `scripts/compiler/load_rules.py`.
- The master-data tools (`scripts/masterdata/`). The compiler still checks a pinned `master_data` reference against
  its snapshot pointer under `references/masterdata/` and records the pointer's sha256 in
  `compile_provenance.master_snapshots`; a reference to `@current` is now refused (it was resolved through a
  promotion record this package does not carry). The compiler options `--master-snapshot` and `--masterdata-root`
  are gone.
- The lorem bed's manifest builder (`scripts/beds/`), the bed-manifest, code-reads and phenomena-tag tools, and the
  compiler's check that a bundle field has a bed-manifest entry.
- The R&D emitter (`rd_emit.py`), the emitter registry (`emitters.py`), the legal-form and Faker title generators
  (`legal_form_packs.py`, `faker_titles.py`), `patterns.py`, `aggregation.py`, `ingest.py`, `section_classes.py`,
  `normalizer_registry.py`, and the command lines of `surface.py`, `ner_models.py` and the evidence-family receipt
  (now `scripts/compiler/evidence_families.py`, which only reads the shipped receipt).
- The compiler options `--arm-of`, `--emitter`, `--emitter-receipt` and `--rd-pack-block`, and the `compiled_at`,
  arm, emitter and R&D records they wrote into `compile_provenance`.
- The amendment check (`scripts/compiler/surface.py`) and the compiler option `--against`. It compared a bundle with
  an earlier copy of itself (a `--against` file, or the committed copy at git `HEAD`) and refused moves of
  non-tunable fields without a stamp; it was a development-workflow check, not a rule about a bundle. With it went the
  `compile_instance` argument `amendment_predecessor` (`compile_instance` now takes the instance path only), the
  compiler's refusal of a "wrong mechanism" against the committed copy, and the schema dictionary's reading of the
  `surface`, `tuning_mode`, `bootstrap`, `surface_overrides`, `failure_modes` and `read_events` field annotations
  (still in the schema file as documentation; no code reads them). The one rule about the bundle itself, the shape of
  `identity.provenance.session`, is unchanged and now lives in the linter (`scripts/compiler/conformance.py`).
- `scripts/compiler/pack_list.py` (nothing called it).
- Every code branch for a bundle below schema 6.3.48. Both commands refuse such a bundle first, so none of them ran:
  the version checks in the anchor-birth, zero-determiner, self-reference-case, model-label, co-member, cue-fold,
  seeding-floor, NER-model, surface-policy, embedded-master, null-prior, relationship-collapse, cue-reach, list-vote
  and hierarchy rules, in the bind, role and cue checks, and in the compiler's carry checks; the linter's checks that
  ran only when the schema file declared a slot; the retired `co_member_invariant` handling; and the per-version
  artifact formats (`artifact_format` is 4).
- The linter's genre and language-pack checks (the package ships no genre or pack dictionary they could read) and
  its registry enum check (no caller supplied a registry).
- `jsonschema` is a development dependency only; the package no longer needs it.

### Fixed

- A bundle with a value of the wrong kind (a string or a number where the schema declares keys, a list where it
  declares one value, a mapping where it declares a list) is refused cleanly by both commands, never with a Python
  traceback: the linter's walk reports `shape.mismatch` at the first wrong node, naming the dotted path, what the
  schema declares there and what the bundle holds (`lint` exit 1, `compile` exit 2, nothing written), and the later
  checks do not run on a document that failed it. The kind of each field of a record the schema types
  (`{value: float 0-1, lineage?: ...}`) is checked the same way, and so is each field of a record the schema shows
  only by example (`ner_models.models`). Before, 52 such mutations of the shipped bundles crashed both commands, and
  some (for example `vocabulary: x`, or a string in place of an entity type) compiled. A bundle that is not YAML is
  refused (`will not load` / `compile.load`), and an exception no stage expected is refused with one
  `internal.error` line naming the stage. A `protagonist.self_reference` entry written as a bare string now
  compiles, as the entry grammar allows. A null where the schema declares keys (`relationships.<name>: null`, an
  entity type written `COMPANY: null`) is refused the same way: to declare nothing, leave the key out.
- A record or a map value the schema types is checked against its type, by one rule for every such slot: a record's
  required keys (those written without `?`) must be present, and each field and each map value must fit its declared
  type (a number in its range, a word in its enum, a URI where one is declared). Both commands refuse a value that
  does not with `value.invalid`, naming the path and the declared type. For example an evidence-weight cell
  `{lineage: measured}` (no `value`), `{}`, `{table: "not a uri"}`, a bare string, `{value: 2.0}` or
  `{lineage: guess}`, and a seat-choice weight `role: -1` or `role: "high"`, all compiled before and are now
  refused, as the engine refuses them when it reads the bundle.
- Each value rule is the engine's: a record's required keys and each value's type, range and enum are what
  kgspin-core's reader of that node requires, and a form that reader accepts is accepted. Where the 6.3.48 schema
  text was stricter than the engine, its declaration is corrected: a `model_label_drop` row is a number or
  `{value, lineage?}` (a weight at most 1, as every calibrated cell is; 0 or below casts no vote); a relationship's
  `evidence_weights` cell may be a bare number and its lineage is optional; `null_prior.weight` and
  `list_vote.min_margin` take an optional lineage, and `min_margin` a bare number; a `sentence_window` width may be
  written `{value: n}`; a `contradictors` entry may be a bare string. Lineages are `bootstrap | universal_row |
  measured` wherever the engine reads those three. A table reference is checked by the engine's own URI grammar. A
  `model_label_drop` row above 1 compiled before and is now refused. A number is an integer or a float: the engine
  turns a numeric string or a boolean into a number in a few places, and both commands still refuse those.
- A null under an optional key is that key being absent, in both commands and in the compiled bundle: a key the
  schema declares by name, an optional (`?`) record field, an entry of a map whose keys the author chooses and a
  single-value entry of a `<WILDCARD>` slot (for example `relationships.<name>.formation: null`,
  `relationship_defaults: null`, `model_label_drop.<LABEL>: null`). Such a bundle compiles to the same bytes as the
  bundle without the key. A null where a value is required, where a mapping is required (`relationships.<name>`,
  an entity type) or as a list element is refused. Before, several of these were refused although the engine reads
  them.
- An anchors, stoplist or other sugar-list entry whose `tokens` (or the entry itself) is not a string, a list of
  strings or a `{ref}` map is refused; before, it compiled and the entry was dropped.
- The 6.3.48 schema's sha256 is now f2913ed8862ffca3d5351a93a0925b35755c74126d7639852faf2230b699ca31 and `v6.3.48.entry-grammar.json` (which names it) is now
  b680dc05930e702d7f61109862ef928ca5e50715ba7108c2eba8198af8a4034c; `PUBLIC-CHECKSUMS.json`, the archive pin and the entry grammar record them. Every shipped bundle
  compiles to the same bytes.
- The compiler and the linter refuse the same bundles. The compiler runs the linter's whole check first (every key,
  every value type the schema states in a form the check reads, every document-level rule) and refuses (`compile.check`, exit 2) on any `ERROR` it finds,
  quoting each finding as the linter prints it; before, it checked keys only, so a value of the wrong shape (for
  example `positive_examples: ["x"]`, a bare string where a `{subject, object}` record belongs) compiled. The linter runs the
  compiler's later stages without writing anything and reports what they refuse as an `ERROR` (exit 1); before, it
  passed what core's list layer refuses (for example a malformed `ner_models.dependency_roles`,
  `vocabulary.clause_punctuation`, `vocabulary.past_participle`, `vocabulary.relative_pronoun` or
  `vocabulary.corporate_legal_forms` entry), a `confidence_floor` map the compiler refuses, and an omitted evidence
  family. A `WARN` stays a warning in both.
- The compiler refuses a key the schema does not declare at any depth of the bundle, not only at the top level
  (`compile.check: ... key.undeclared`, exit 2, naming the full key path and the schema version). Before, such a key below the
  top level (an unknown key under a relationship, under `relationship_defaults.seat_choice`, in an anchor entry, or a
  removed key such as `equivalents`) compiled with exit 0 and was dropped or carried silently. The compiler and the
  linter now run one check for this rule, so they name the same keys with the same text. Open maps are read from the schema: a `<WILDCARD>` slot, whose key must fit its key domain, and a
  `map <KEY> -> <VALUE>` slot. A `map {a?, b?}` record is closed to the keys it lists, and an entry of an anchors,
  keywords, stoplist, suppress, negation or self_reference list may carry `tokens`, `use` and the adornments the
  schema's `entry_adornments` header lists for that list.
- The linter reports a retired, renamed or killed key as an `ERROR` (`key.undeclared`), not
  as a `LEGACY` note that did not fail the lint. A key starting with `_` is no longer skipped: it is an undeclared key
  like any other. A wildcard key domain now requires a leading letter (`lower_snake` and uppercase names).
- A `cues.threshold` of 0 is refused by the compiler and the linter, as a negative one already was: a sentence
  carrying no cue sums to 0, so a threshold of 0 claimed every sentence. kgspin-core refuses it at load too.
- A `cues.threshold` of nan, or above 100 (infinity included), is refused by the compiler and the linter, as
  kgspin-core refuses it at load.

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

[0.2.2]: https://github.com/kgspin/kgspin-blueprint/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/kgspin/kgspin-blueprint/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/kgspin/kgspin-blueprint/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kgspin/kgspin-blueprint/releases/tag/v0.1.0
