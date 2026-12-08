# `references/schemas/`: the bundle schema

| File | What |
|---|---|
| `v6.3.48.yaml` | The bundle schema, version 6.3.48: every field a bundle may declare, its type, default, allowed values and documentation. A bundle names it with `identity.bundle_schema_version: 6.3.48`. |
| `v6.3.48.surface.json` | The same fields as a flat list, one record per field path, with the field's surface (what kind of value it is and who sets it). |
| `v6.3.48.entry-grammar.json` | The grammar of list entries, `{ref}` references and includes, and the reference lists each pack contributes. |
| `PUBLIC-CHECKSUMS.json` | The sha256 of each of the three files above. |
| `ea-sidecar-v1.json` | Not a bundle schema: the JSON Schema of the per-run usage sidecar a consumer may write beside a run. It is outside the bundle and outside its hash. |

The three schema files are generated together from one dictionary, so they always agree.

**Versions.** A schema version, once published, is never edited: a change is a new version in a new file. A bundle
at an older version is migrated forward, never read against a newer schema.
