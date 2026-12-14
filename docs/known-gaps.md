# Known gaps

Checks the linter and the compiler do not make yet. Each is open for contributors.

## Undeclared relationship type

**A relationship that names an entity type the bundle does not declare is accepted.**

Change `relationships.directed_by.subject_types` in `examples/twowiki.v6.3.48.yaml` from `[WORK_OF_ART]` to
`[MOVIE]`, a type the bundle does not declare. `python -m scripts.v63.conformance` reports no error, and the
compiler's checks do not refuse it. The relationship can then never form, and nothing says so.

What a fix looks like: the linter compares each relationship's `subject_types` and `object_types` with the types
declared under `ontology`, and reports an undeclared one with the relationship, the seat and the type. This is a
cross-reference inside one bundle, not a shape check.

## Borrowed cue

**A cue under a relationship it does not mean is accepted.**

Add `cues: {threshold: 0.5, tokens: [{token: married, weight: 1.0}, {token: spouse, weight: 1.0}]}` under
`relationships.directed_by`. The words belong to `spouse_of`, but the linter reports no error: the block has the
declared shape, and nothing compares a cue's words with the relationship it sits under.

What a fix looks like: at least a warning when a cue word appears in another relationship's `definition` or
`model_label` and in none of its own. A full check of meaning is not a linter's job; a hint that a cue looks
borrowed from another relationship is.
