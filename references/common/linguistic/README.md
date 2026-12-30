# `references/common/linguistic/`: the language packs

A bundle reads its word lists from these packs, by reference: `include: linguistic/en-defaults@1.1.0` in an instance,
or a `{ref}` into a named list. Each file is `<pack>@<version>.yaml`, holding typed named lists (`lists:`) and, for a
defaults file, the list fields it sets (`fields:`).

| File | What |
|---|---|
| `global@1.0.0.yaml` | `corporate_legal_forms`: one record per normalised legal form (NFC, final period removed, casefolded), with its matching decision (`case: exact \| fold`, `enabled`, `disabled_reason`) and its tags (ELF codes, languages, jurisdictions). Built from the GLEIF Entity Legal Forms list v1.6 (ISO 20275, CC0). Also `honorifics` with its `titles` and `suffixes` (from Faker 40.36.0), and `citation_patterns`: the shapes of a citation in a text ("et al."), which is Latin and written so in papers of many languages. |
| `en@7.0.0.yaml` | The English lists (44): office titles, company cue words, determiners, pronouns, function words and other closed word classes, the contrast phrases (`contrast_markers`: "rather than", "instead of", "without"), the words that deny a statement (`negation_markers`) or only suppose it (`speculation_markers`), name and written-form patterns, how a person's name is written (`name_titles`, `person_name_patterns`, `initial_patterns`, `joined_initials_patterns`, `generation_suffixes`, `family_name_position`), and the seat-grammar lists (`dependency_roles`, `clause_punctuation`, `word_order`, `possessive_clitics`). |
| `en-defaults@1.1.0.yaml` | Sets every list field the 6.3.55 schema declares to its reference into `global@1.0.0` and `en@7.0.0`. Include it to start from the defaults. |

**Data, not rules.** The packs carry language facts (forms, titles, closed word classes). A bundle chooses which
lists it reads; nothing in a pack names a company, a product or a person.

**One list whose order counts.** `possessive_clitics`: the engine's models read a clitic in the first form the list
holds with its letters, whichever apostrophe the text writes, so `'s` stands before `’s` and `’S` before `'S`.

The third-party sources the packs were built from are credited in the repository's `NOTICE`.
