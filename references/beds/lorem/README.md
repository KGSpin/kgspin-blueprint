# The lorem bed: the engine's test passages

**For engine testing, not for use.** The lorem bundle is a made-up domain whose types and relationships are
named for the engine mechanism each one exercises, not for anything in the world. Start a real domain from
`examples/`, not from here.

kgspin-core's wiring check (`python -m kgspin_core.wiring_check`, in kgspin-core) reads this folder at a pinned
blueprint version, and runs two checks:

- **Lorem passages.** Each passage is extracted alone, with the lorem bundle and the lorem flow (or the flow
  variant it names). The graph is compared with the baseline graph core recorded for it, and scored against the
  passage's ideal graph below.
- **Field coverage.** Every field of the schema of record that the engine reads either has a passage here tagged at
  it (the bundle sets it and the passage names it), a read site in core, and a call path from a step of the lorem
  flow to that read site, or is on kgspin-core's accepted list (`tests/wiring_check/field-coverage-known-gaps.json` in
  kgspin-core) with a class and a reason. The check does not read the ideal graphs: a passage tagged at a field shows
  that the field is exercised, not that a fact depends on it.

## Layout

```
bundle/lorem.yaml                    the lorem bundle instance, at schema 6.3.57
bundle/lorem.compiled.json           its compiled form, the bytes the tests load
flow/lorem_deep.FLOW.yaml            the flow a passage runs on: discovery_deep with graduation floor 0 and
                                     signature blocks read as sentences (a
                                     passage naming a flow variant runs on that instead)
flow/variants/<name>.FLOW.yaml       EXPERIMENTAL: another flow a passage may run on in place of lorem_deep, for a
                                     mechanism only that flow's steps reach (lorem_fan_out: fan_out_deep, and
                                     lorem_rapid and lorem_fan_out_rapid: discovery_rapid and fan_out_rapid,
                                     which run no name detector, each with the same two changes; lorem_deep_master_two:
                                     lorem_deep asking for two agreeing families before a master-data vote counts for
                                     a name cut out of a longer one); kgspin-core's runner can also run every passage on it
genre/lorem.GENRE.yaml               the passages' document form (sec_filing's layout signals), unless a passage names another
master-data.json                     the made-up master-data records the passages name (maintained by hand)
manifest.json                        every field of the bundle -> the passages that exercise it
passages/<id>/passage.txt            a passage: one to three made-up sentences (LD01: a long document)
passages/<id>/passage.json           the bundle fields it exercises, its main entity if it has one (`main_entity`, and
                                     `main_entity_aliases`, a list of its other names), an
                                     optional `note` (a known gap the passage records), an optional
                                     `bundle_variant` (EXPERIMENTAL: the variant bundle it runs on) and an
                                     optional `flow_variant` (EXPERIMENTAL: the flow variant it runs on), an
                                     optional `genre` (EXPERIMENTAL: a genre of record it runs as, for a setting written
                                     per genre), and
                                     optional `readings` (EXPERIMENTAL: the readings it is there to show, each a flow,
                                     a relationship and the reason that must have formed it; kgspin-core's runner
                                     fails a passage that does not show one)
bundle/variants/<name>.yaml          EXPERIMENTAL: an overlay on lorem.yaml for a setting the shared bundle leaves
                                     off, or for another value of it, holding only the keys that differ (mentions-record:
                                     mentions_record.enabled). A setting stays written: `none`, `false` or an empty list says off;
                                     starting-numbers holds the schema's starting numbers; a key set to null is read as absent,
                                     which only an optional key may be.
                                     kgspin-core's lorem runner merges it onto lorem.yaml (maps merge key by key; any
                                     other value, a list included, replaces) and compiles the result with this
                                     repository's compiler into its work folder; no compiled variant is committed
passages/<id>/ideal.json             the graph it should produce
```

`references/masterdata/lorem/snapshots/` holds the master-data snapshot pointer the bundle's `master_data` URIs name.
It describes `master-data.json` with kgspin-interface's snapshot model: one source per set the bundle names
(`master/lorem/company`, `master/lorem/commercial_offering`), each holding one entity per distinct record id of its
type (`entity_count`) and the `master_set_export_hash` of that set; `content_hash` is `sha256_hex` of the records;
the id is `MasterSnapshot.seal`'s. Both files are kept by hand: no script in this repository writes them. The
compiler checks each pinned `master_data` URI against its pointer and records the pointer's sha256 in the compiled
bundle (`compile_provenance.master_snapshots`). The bundle names an offering master set (`master/lorem/commercial_offering`) that holds no records, and the
ALPHA and BETA records belong to no set in the pointer.

## Identifiers

- A **field id** in `passage.json` and `manifest.json` is the bundle read path the compiler uses
  (`relationships.divested.contradictors`); each manifest entry also gives its **schema field**, the slot path as the
  schema's surface export writes it (`relationships/<REL_NAME>/contradictors`). kgspin-core's coverage check counts
  schema fields, and credits a passage only to the schema field it is tagged at: a cue token's weight is
  `relationships/<REL_NAME>/cues/tokens/weight`, and an anchor's `bind` is tagged at its leaves
  (`relationships.<REL>.anchors[<i>].bind.subject`, `.object`, `.role_types`).
- A **passage id** is the folder name; its full id is the bed path `references/beds/lorem/passages/<id>`.

## The ideal graph

`ideal.json` (format `kgspin-lorem-ideal/2`) states what the passage should produce, as facts. Every item names
the passages it is read from (`passages`, a non-empty list of passage ids, each a passage of the item's graded unit).
A passage is extracted and graded alone, so its graded unit is that one passage and every item names it; a
resolution read across several passages would name them all. An item with no passage is refused, by kgspin-core's
reader and by `tests/test_lorem_bed_gold.py`.

| key | each entry is one fact |
|---|---|
| `entities` | an admitted entity with this `name` and `type` (`also` lists other accepted spellings) |
| `entities[].aliases` | each spelling is one fact: the entity carries it (`document_name_matching` joined it; an entity named by its fullest words, which the text may write nowhere, is found by any alias); with the list, one more fact: the entity carries no other (`[]`: it has one spelling) |
| `relationships` | an admitted relationship `subject` -`predicate`-> `object` |
| `absent_entities` | no admitted entity with this `name` |
| `absent_relationships` | no such relationship |
| `no_other_relationships` | an object holding only `passages`: one fact, the graph holds no relationship beyond `relationships` |
| `relationships[].fields` | EXPERIMENTAL. Each entry is one fact: the edge carries this field entry (`field` and `value`, or `status: unparsed` and `raw`); with the list, one more fact: the edge carries no other field entry |
| `mentions` | EXPERIMENTAL. Each entry is one fact: the mentions record holds a mention with this `label` and `text` |

Names compare without case, spacing, a leading "the", or the marks ™ ® © ℠. The score is facts satisfied out of
facts stated; it is reported before and after a change and never fails a check by itself.

**A repeat agrees.** Within one graded unit a relationship is stated once. Where it is stated more than once (to
show preponderance, or because the repeat is the mechanism a passage tests), every statement carries the same values
(date, tense, version, amount, title): a careful reader then reads one value per field, whichever statement is read.
In the ideal graph, rows of one relationship carry the same `fields`, a relationship carries at most one value per
field, and no relationship is both stated and stated absent; `tests/test_lorem_bed_gold.py` fails otherwise.
Passages graded apart may state one relationship with different values (each is its own document).

## Changing the bed

1. Add or edit a passage folder (all three files), and its entries in `manifest.json`.
2. If the bundle instance changed, from the repository root: `kgspin-blueprint compile --instance
   references/beds/lorem/bundle/lorem.yaml --output references/beds/lorem/bundle/lorem.compiled.json`.
3. If `master-data.json` changed: rewrite the snapshot pointer under `references/masterdata/lorem/snapshots/` (its
   id names the file), put its id in the bundle's `master_data` URIs, and compile again.
4. `pytest tests/test_shipped_bundles.py` checks the bundle compiles and lints, and that a fresh compile is the
   shipped compiled file.

kgspin-core then bumps its pin (`tests/wiring_check/blueprint.pin`) and re-records the affected baselines in one pull
request.

## What the set is

The passages are made-up text, one to three sentences each, but for LD01: about ninety sentences and ninety
filler names around five plain statements, so that a limit which binds only on a long document fails here. Each names
the bundle fields it exercises
(`passage.json`) and has an ideal graph written by hand for the wiring check; some are negative controls,
whose ideal graph states that no relationship is found. The relationship-field passages (RF01 to RF70) and the mentions-record passage (MR01) state no document
date unless their `passage.json` gives one (`document_date`, RF02 and RF31), so a tense they expect is one the
sentence itself states or, with a document date, one its dates give. A past verb form alone gives none. The name passages (NM01 to NM86) say which
spellings of a name are one entity: the lorem bundle joins companies' and offerings' spellings and no person's, and the
`names-*` variants add a person's record, take one key step away, or change a minimum or the naming rule. NM49 runs as a news article, whose own record
(`document_name_matching_by_genre`) replaces the base one. NM51 to NM55 show known limits: their expected graph is what the
rule gives, not what a reader would say, and their note says so. NM57 to NM59 are on the evidence of a joined name.
NM60 to NM72 are on a list word (`list_delimiters`) inside a name: no shorter name joins a longer one across it, and two names
it joins are two entities. NM73 says so of companies, and NM74 has a title that names two places as the control. NM75 to
NM78 are on an ampersand, which parts two legal names and stays inside one company's name; NM75, on two people, shows a
known limit of the fan-out flows. NM79 to NM82
are on the name behind two connectives ("Deputy Governor of the <Name>"). NM83 to NM86 are on people behind titles: a list
of them, and a company behind "of", are cut into their names, and a title alone is no person. The
compound-name passages (CR01 to CR12) say when
"<Maker> <Product>" is one name and when it is two; the `compound-*` variants change the product type's `surface_policy`,
the relationship that joins the two types, or the evidence. The passages CU01 to CU05 are on the precision levers written once
for every relationship: one contrast phrase switched off, a relationship's own generic words in place of the shared ones, and the
citation shape. The passages MT01 to MT05 are on a main entity the text writes
with a title in front, where the person types keep titles in their names (`titles-kept-main-entity`), with controls that
have no title. The passages AP01 to AP05 are on a noun in apposition ("<A>, the <B> subsidiary, ..."), which says what the
first company is and opens no list, with lists as controls. The passages LU02 to LU06 are on the two switches
`formation.list_unit_claim` and `formation.type_signature`: one sentence under each of the four combinations (the `rivals-*`
variants, and the shared bundle for neither) and a control. LU03 and LU04 show what
pairing costs, and their notes say so. The passages LU07 to LU14 are on where a list ends: with the member its first joining
word brings in, so the subject of a second statement ("..., and <D> opened the doors") is no member. LU13 shows a known
limit, a list written with two joining words.
PS50 to PS52 are on a possessive before a title and a name
("<Company>'s Chairman <Name>"): the title makes no second person. On the fan-out flows PS51, whose title has two words,
shows a known limit: the person is not found. The passages AS02 to AS90 are on what a sentence says of its own statement: it is denied or only supposed
(there is no such relationship), over or still to come (there is one, and its `tense` says which). Seven of them show known
limits, and their notes say so. The bundle is a made-up domain for engine
testing; its identity block marks it as a test bundle.
