# `references/schemas/`: the bundle schema

| File | What |
|---|---|
| `v6.3.57.yaml` | The bundle schema, version 6.3.57: every field a bundle may declare, its type, default, allowed values and documentation, and which fields are experimental. A bundle names it with `identity.bundle_schema_version: 6.3.57`. |
| `v6.3.57.surface.json` | The same fields as a flat list, one record per field path, with the field's surface (what kind of value it is and who sets it); `experimental` lists the experimental fields, and each one's record says so. |
| `v6.3.57.entry-grammar.json` | The grammar of list entries, `{ref}` references and includes, and the reference lists each pack contributes. |
| `v6.3.54.yaml`, `v6.3.54.surface.json`, `v6.3.54.entry-grammar.json` | The same three files at version 6.3.54, kept as history. |
| `PUBLIC-CHECKSUMS.json` | The sha256 of each of the schema files above and of `ea-sidecar-v1.json`. |
| `ea-sidecar-v1.json` | Not a bundle schema: the JSON Schema of the per-run usage sidecar a consumer may write beside a run. It is outside the bundle and outside its hash. |

These files are the schema of record. Changes are made here by pull request, and the three files of a version are changed
together so they agree. `PUBLIC-CHECKSUMS.json` lets a reader verify the files.

**Versions.** 6.3.57 is the current schema and the schema floor. The four precision blocks (`generic_endpoint_sieve`,
`licensing_cue`, `assertion`, `citation_shape_sieve`) lose their `enabled` switch: their lists and costs are the only
settings, every one is required, and an empty list or a cost of 0 is the lever that does nothing.
`licensing_cue.cue_window_tokens`, which no shipped flow read, is gone. What is a fact of the language is written in
`relationship_defaults.precision` alone: `assertion`, `citation_shape_sieve`, and `inversion_cues`, `contrast_weight` and
`clause_separators` of `licensing_cue`. A relationship may still write its own `generic_noun_lexicon` and its own `weight`,
`refuse_cross_clause`, `require_cue_in_clause` and `bare_and_is_a_boundary`. A removed key, and a bundle-wide key on a
relationship, are refused by name. The schema's header says how a 6.3.56 bundle moves.

6.3.56 made one field of 6.3.55 a setting a bundle must
write, `relationships.<REL>.formation.list_unit_claim`, because the engine reads it from there on: a cue that heads a list of names
claims the list. Until now the engine refused a bundle that wrote it, and `type_signature` armed the list and the pairs
of a sentence together. Now each has its own switch: `list_unit_claim` the list, `type_signature` the pairs, either
alone, both, or neither. No field is added or removed and no other field changes. A 6.3.55 bundle moves to
6.3.56 by its version line and one line in each relationship, `list_unit_claim` with the value its `type_signature` has. It
then extracts as before.

6.3.55 marked every setting the engine reads `required`: it stands in the bundle, and one that is left out is refused at
compile and at load, by its path. `bootstrap` states the value to
start from, which `python -m scripts.compiler.fill` writes. A list is written too, `[]` where there is nothing in it, and
so are three numbers the engine once held: the `window` of a type's negation entry, the `birth_max_tokens` of an anchor with
`birth: true`, and `span_completion_max_extension_tokens`. Three starting values moved: the floor for a relation model's
proposal (0.5 to 0.4, for every relationship alike), the weight of the `gliner` family (0.7 to 0.8) and the summed floor
`confidence_floor.mass` (0.3 to 0.2). The bundle no longer names a model: `ner_models` keeps `label_map`, `merge` and
`dependency_roles`, `relation_model` loses `backend`, `model` and `revision`, and the flow names both. `tuned_with` is new:
a tuning tool's record of the models that ran, and of the models those read. `document_name_matching` is new on an entity type: which spellings of its
names are one entity inside one document, how much of a shorter name must match (`min_matched_tokens`, `min_full_words`),
and what that entity is named; a type without it merges nothing. Six `vocabulary` fields are new with it: `name_titles`,
`initial_patterns`, `joined_initials_patterns` and `generation_suffixes`, which its steps read, and `person_name_patterns` and
`family_name_position`, which other readers of a person's name do. And
`ner_models.dependency_roles` gains `coordinator` and `punctuation`. `relationship_defaults.precision` is new: the precision
levers written once for the bundle, where a relationship's own `precision` writes only the keys in which it differs; their
three lists take a language pack's list by `{ref}`, and an entry of `reject_pattern` is a pattern record. `entry_matching` is
new: how the words of each kind of token list are compared with the text (`match`, `case`, the side of a negation cue), one
required line per kind; no entry writes these. A type's `stoplist` is three lists, `whole_surface`, `compositional` and
`last_word`, and `every_anchor` and `every_negation` state once what every entry of a list has. The entry keys that nothing
read are gone. A
6.3.54 bundle moves to 6.3.55 by its version line and `fill`, its stoplists regrouped and the entry keys above taken out by hand.

6.3.54 added one value to 6.3.53: `match: last_word` on an entry of a type's
stoplist, which refuses that type to a name ending in one of the entry's words ("Class D Badge", where `badge` is
listed) and says nothing of a name that holds the word elsewhere. The name may still take another type. It also
corrected the `failure_modes` of eleven fields, which named the wrong direction (raising a penalty cures a false
relationship, not a missing one). The descriptions of `relationships.<REL>.contradictors` and of an anchor's
`case: sensitive` now say what the engine does. No field was added or removed and no default changed; a bundle moved to
6.3.54 by its version line.

6.3.53 added two optional experimental weights to 6.3.52:
`relationships.<REL>.precision.licensing_cue.weight` and `relationships.<REL>.formation.clause_licence_weight`, what a
reading that fails the licensing window or the clause licence loses. Absent, the failed reading is worth 0. A bundle
moved to 6.3.53 by its version line.

6.3.52 gave two edge producers their own names. `construction` is an edge
read off how two names are written together (a possessive, a name written as another's modifier, a maker inside its
product's name), which was filed under `anchor`; `agentic_proposal` is an edge an LLM asserted, which was filed under
`model_proposal`. A per-source `relationships.<REL>.confidence_floor` map and a `relationships.<REL>.evidence_weights`
map each name every producer, so a 6.3.51 bundle adds the two cells: `construction` at its `anchor` value and
`agentic_proposal` at its `model_proposal` value, which moves no floor and no weight. It also declared four settings of
`relationships.<REL>.precision.licensing_cue` the engine already read (`refuse_cross_clause`, `require_cue_in_clause`,
`clause_separators`, `bare_and_is_a_boundary`), all optional and experimental. No other field, type or default changed.
A bundle moved to 6.3.52 by its version line and the two cells. The compiler and the linter refuse a bundle older than
the schema floor.

6.3.51 added one experimental field to 6.3.50, the timeline:
`relationships.<REL>.timeline: {family, marks}` says which thing a relationship speaks of and whether stating it means
that thing holds, begins or ends (`state`, `start`, `end`). It is optional, set once by a person, carried unchanged into the
compiled bundle for a consumer, and read by no extraction step. No other field, type or default changed. A bundle moved
to 6.3.51 by its version line.

6.3.50 changed one thing from 6.3.49: the possessor's seat. The new
`relationships.<REL>.formation.possessor_seat` (`subject` or `object`), beside the possessive marker, is read by every
possessive the engine reads (the possessive/attributive fixed point and the verb frame's `possessive` signal; `object`
reverses the edge; absent, the possessive says nothing). Declaring it arms no weighted seat choice. It is required
where `formation.possessive_is_rel_marker` is true: the compiler, the linter and kgspin-core refuse the marker
without it (6.3.49's compiler warned), and the marker no longer needs `subject_coreference`, whose type list now
limits who may be the possessor on either seat (a subset of that seat's types; an empty possessor set is refused).
`seat_choice.possessive_seat`, which 6.3.45-6.3.49 read for the verb frame's signal, is removed and refused. No other
field, type or default changed. A bundle moves to 6.3.50 by its version line once it declares the seat its armed
marker needs and moves any `seat_choice.possessive_seat` to `formation.possessor_seat` (dropping `none`).

6.3.49 adds experimental fields to 6.3.48, the first public schema of record:
a slot marked `experimental: true` (the relationship fields, the mentions record switch and master growth), and the
sentence window and its `sentence_distance` weight, which 6.3.48's text already called experimental, now carry the
same marker (see `docs/authoring-a-bundle.md`). No other field 6.3.48 declared changed. A bundle compiles to the bytes
it compiled to at 6.3.48 except its two version stamps, the digest of its own text, and `experimental_fields`, which
lists the experimental fields it writes. A bundle
moves to 6.3.49 by its version line; 6.3.48's files are not shipped (they remain in this repository's history), and
the compiler and the linter refuse a 6.3.48 bundle as older.

6.3.48 was the first public schema of record. An earlier release re-issued it with documentation text changed
(rulings and notes, and the relation-model texts, which no longer describe the removed `glirel` backend) and one
optional field added, `seat_choice.sentence_window` with the `sentence_distance` seat signal that prices it (absent
means the behaviour before it; the field is experimental, and its description lists its known limits); no other field, type or default changed, and the file hashes differ from those
shipped in 0.2.0 (`CHANGELOG.md` gives both). From that release on, a published schema version's files are never edited: a
change is a new version in new files, and `PUBLIC-CHECKSUMS.json` and a test hold every file to its declared hash. A
bundle at an older version is never read against a newer schema: the compiler and the linter refuse it, and it is
rebuilt on the current schema.
