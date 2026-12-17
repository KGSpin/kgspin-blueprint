# `references/schemas/`: the bundle schema

| File | What |
|---|---|
| `v6.3.48.yaml` | The bundle schema, version 6.3.48: every field a bundle may declare, its type, default, allowed values and documentation. A bundle names it with `identity.bundle_schema_version: 6.3.48`. |
| `v6.3.48.surface.json` | The same fields as a flat list, one record per field path, with the field's surface (what kind of value it is and who sets it). |
| `v6.3.48.entry-grammar.json` | The grammar of list entries, `{ref}` references and includes, and the reference lists each pack contributes. |
| `PUBLIC-CHECKSUMS.json` | The sha256 of each of the three files above and of `ea-sidecar-v1.json`. |
| `ea-sidecar-v1.json` | Not a bundle schema: the JSON Schema of the per-run usage sidecar a consumer may write beside a run. It is outside the bundle and outside its hash. |

These files are the schema of record. Changes are made here by pull request, and the three schema files are changed
together so they agree. `PUBLIC-CHECKSUMS.json` lets a reader verify the files.

**Versions.** 6.3.48 is the first public schema of record. This release re-issued it with documentation text changed
(rulings and notes, and the relation-model texts, which no longer describe the removed `glirel` backend) and one
optional field added, `seat_choice.sentence_window` with the `sentence_distance` seat signal that prices it (absent
means the behaviour before it; the field is experimental, and its description lists its known limits); no other field, type or default changed, and the file hashes differ from those
shipped in 0.2.0 (`CHANGELOG.md` gives both). From this release on, a published schema version's files are never edited: a
change is a new version in new files, and `PUBLIC-CHECKSUMS.json` and a test hold every file to its declared hash. A
bundle at an older version is never read against a newer schema: the compiler and the linter refuse it, and it is
rebuilt on the current schema.
