# Example bundles: 2WikiMultiHopQA and finance (10-K)

| File | What |
|---|---|
| `twowiki.v6.3.48.yaml` | The bundle instance, at schema 6.3.48. |
| `twowiki.v6.3.48.compiled.json` | The compiled bundle the engine loads (sha256 `773125b12488c315f47121498b212856537e58f15b47b2f4a235c174bafeac7f`). This is the bundle the 2WikiMultiHopQA benchmark ran. |
| `twowiki-sr.v6.3.48.yaml` | The same bundle with twelve self-reference words (see below). |
| `twowiki-sr.v6.3.48.compiled.json` | Its compiled bundle, compiled from the YAML beside it with kgspin-core 0.3.0. |
| `finance-10k.v6.3.48.yaml` | The finance bundle instance, at schema 6.3.48 (see below). |
| `finance-10k.v6.3.48.compiled.json` | Its compiled bundle, compiled from the YAML beside it with kgspin-core 0.3.0. |

The instance declares 9 entity types under the parent labels of its NER model and 26 relationships, each with a
definition, its subject and object types and its direction. It declares no anchors, cues or master data, and its
evidence weights are starting values (`lineage: bootstrap`). Two of its model labels are worded for this corpus:
GPE is labelled "city or town" and NORP's nationality type "nationality". Its `relationship_defaults.seat_choice`
block holds the schema's default seat-choice weights, as the benchmarked bundle does.

**The two files are not a byte-for-byte pair.** The shipped instance reproduces the shipped bundle through a
recompile, with these differences:

- `compile_provenance.source_digest`, the digest of the instance text. The benchmarked bundle was compiled before
  internal derivation notes (`identity.provenance`) were removed from the instance for publication. No value the
  compile reads was changed.
- `compile_provenance.engine`, which a compile against the installed kgspin-core adds: the engine's package, version
  and commit.
- The compiled list records the engine writes beside each list (`<list>__origins`, `<list>__removed`). kgspin-core
  0.3.0 writes them beside every list under the types and relationships; the engine that compiled the benchmarked
  bundle wrote fewer.

Measured on 2026-12-02 with kgspin-core 0.3.0 (commit 9cfb1e5a) installed: those are the only differences (228
parsed leaves: the digest, the engine record, and 226 list records).

To use the example, load `twowiki.v6.3.48.compiled.json` with kgspin-core, or compile the instance:

```bash
python -m scripts.v63.compile_v63 --instance examples/twowiki.v6.3.48.yaml --output /tmp/twowiki/bundle.json
```

## The self-reference variant: `twowiki-sr`

`twowiki-sr.v6.3.48.yaml` is `twowiki.v6.3.48.yaml` with one addition: `protagonist.self_reference` declares twelve
words (`he`, `she`, `his`, `her`, `him`, `the film`, `the album`, `the song`, `the band`, `the series`, `the novel`,
`the company`) that resolve, as a whole surface, to the passage's subject, so a sentence such as "She directed it"
can join an edge to the person the passage is about. Nothing else differs. The words resolve only when the run is
given each passage's subject: pass the passage's title as its main entity (and any short alias of it); a passage run
without a subject has nothing for the words to resolve to, and they are left as they are.

Its compiled bundle was compiled from this YAML through the default path; against the bundle the benchmark ran for
this variant (sha256 `eec4d2becbb6837a97096ae062df1a12180dd68712884c76efcec028abe78fe5`) it differs only in
`compile_provenance` (`source_digest`, `engine`) and the compiled list records, as described above for the first
example.

## The finance example: `finance-10k`

`finance-10k.v6.3.48.yaml` is the finance bundle, fitted on public SEC 10-K filings. It declares 4 entity types
(`COMPANY` under ORG, `PERSON` and `CORPORATE_LEADER` under PERSON, `COMMERCIAL_OFFERING` under PRODUCT) and 6
relationships (`holds_position_at`, `is_subsidiary_of`, `acquired`, `divested`, `offers`, `competes_with`), each with
its definition and its subject and object types, and carries the anchors, cues and seat-choice settings it was run
with. Its `protagonist.self_reference` words (`we`, `our`, `company`, `registrant` and four more) resolve to the filer,
so a run resolves them only when it is given each filing's filer as its main entity.

It expects documents of the `sec_filing` type (`references/genres/sec_filing.GENRE-v6.3.yaml`) and was run with the
four flows `discovery_rapid`, `discovery_deep`, `fan_out_rapid` and `fan_out_deep` from `references/flows/`.

The example names in its definitions (`positive_examples`, `negative_examples`) are company, person and product names
as they appear in public 10-K filings.

**The two files are not a byte-for-byte pair with the bundle that was run.** The shipped instance reproduces it only
through a recompile. Against that bundle (sha256 `bda1e330e759bdec86cface7381ea956b51b5b3f208c409f2ed03473b5ff140b`),
the shipped compiled bundle (sha256 `3b6cb52701442598546e254ab45f78438a156d808d2fb8a66fec4f3207b29c60`) differs in:

- `compile_provenance.source_digest` and `compile_provenance.engine`, as described above for the 2Wiki example;
- the compiled list records (`<list>__origins`), 90 of them, as described above;
- `relationships.acquired.contradictors[0].source`, an internal note on where the contradictor tokens came from,
  removed from the instance with `identity.provenance`. The engine reads only a contradictor's `tokens`.

No value the engine reads was changed. To use it, load `finance-10k.v6.3.48.compiled.json` with kgspin-core, or
compile the instance:

```bash
python -m scripts.v63.compile_v63 --instance examples/finance-10k.v6.3.48.yaml --output /tmp/finance-10k/bundle.json
```

## Third-party values in the compiled examples

A compiled bundle carries the lists of the language packs it includes. The compiled examples therefore carry
legal-form values derived from the ISO 20275 Entity Legal Forms code list v1.6 published by GLEIF (CC0-1.0), filtered
with WordNet 3.0 (the WordNet 3.0 License), and title and suffix values derived from Faker 40.36.0 (MIT).
The credits and licence texts are in the repository's `NOTICE`.

