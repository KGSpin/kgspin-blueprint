# Authoring a bundle

A bundle is one YAML file, an *instance* of the bundle schema. This guide covers the shape of an instance at schema
6.3.48 and how to check it. The field-by-field reference is the schema, `references/schemas/v6.3.48.yaml`, which
carries the full documentation of every field.

Start from the example, `examples/twowiki.v6.3.48.yaml`, and change it.

## The shape of an instance

```yaml
include:
- include: linguistic/en-defaults@1.1.0     # the word lists the bundle reads, by reference to a language pack
identity:
  bundle_schema_version: 6.3.48             # the schema the file conforms to
  name: <bundle name>
  domain: <domain>
  domain_version: 6.3.48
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

## Rules worth knowing before you start

- **Class vocabulary only in lists.** Keyword lists, stoplists and anchors carry words that describe a class
  ("company", "manufacturer"), never the name of one instance ("Apple Inc.", a ticker or a registry id).
- **Lowercase self-reference tokens.** `self_reference` entries are written in lowercase ASCII ("the company").
- **No environment interpolation.** What the YAML says is what the engine reads.

## Checking an instance

Lint it against the schema it declares:

```bash
python -m scripts.v63.conformance <instance>.yaml
```

Then compile it (see [compilation.md](compilation.md)); the compiler runs its own checks and refuses with a message
naming the field. The tests in `tests/` check the packs, the schema files and the validators.
