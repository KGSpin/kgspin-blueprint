"""The v6.3 migration map — the single resolution authority for legacy keys.

APPLIED 2026-08-29 against the RATIFIED v6.3 set. The map was
held back until a schema ratified ("the map follows a ratified
schema rather than leading it"); the package ratified 2026-08-29, so the
queue is applied here.

WHAT A MAP ENTRY IS FOR. Someone opens a bundle written against an older schema,
or writes a key from memory, and the compiler must not merely reject it — it
must say where the thing WENT. The gate: "declaring a killed key must fail
compile naming its disposition, never fail silently." Every entry therefore
carries a destination or the ruling that deleted it, and every entry is a test
case: tests/test_v63_migration_kills.py generates one loud-failure test per
entry FROM THIS DATA, so a kill recorded without a test is not possible.

SOURCES, all ratified (the v6.3 design record; not part of this repository):
  domain-bundle.SCHEMA-v6.3.1.yaml   the KILLED footer
  linguistic-pack.SCHEMA-v6.3.yaml   the REMOVED FROM THE PACK footer
  anchor-object.SPEC-v6.3.md         "Retired by this construct"
  MODEL.md sect. 7                   kills and governance

DISPOSITIONS
  killed          the key is gone; content has a destination or a deleting ruling
  renamed         same content, new name (the old name must fail loudly)
  folded          content folded into a containing object
  dissolved       the list is gone; its content recomposed elsewhere
  moved           same content, different artifact
  emptied         the key survives in the SCHEMA; the instance carries nothing
  pending_registry   parked: destination is the capability registry, which does
                  not exist yet (nothing lost, nothing blocked)
  engine_hardcoded_vocabulary   never authored anywhere — lives in engine source
                  (the engine-hardcoded class; a different test shape, see the class note)
"""

from __future__ import annotations

import copy as _copy
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Entry:
    key: str
    artifact: str            # domain_bundle | linguistic_pack | pipeline | genre | engine_source
    disposition: str
    destination: str | None
    why: str
    ruling: str
    scope: str = "field"     # field | section | list | content | mechanism
    flags: tuple[str, ...] = field(default=())
    aliases: tuple[str, ...] = field(default=())
    # A wrapper whose children re-attach AT THE SAME LEVEL when it dissolves.
    # The walker keeps descending through one of these, so an author is told
    # about everything inside the dead wrapper, not just the wrapper.
    transparent: bool = False

    @property
    def loud_failure(self) -> str:
        """The message a compiler owes an author who declares this key."""
        where = self.destination or "nowhere — it was deleted"
        return f"`{self.key}` is {self.disposition} in v6.3. It went to: {where}. ({self.ruling})"


# ---------------------------------------------------------------------------
# A. DOMAIN BUNDLE — the KILLED footer of domain-bundle.SCHEMA-v6.3.1.yaml
# ---------------------------------------------------------------------------
DOMAIN_BUNDLE: list[Entry] = [
    Entry(
        "stoplist", "domain_bundle", "killed",
        "three destinations by content: language-generic entries -> the linguistic "
        "pack; type-scoped entries -> ontology.<SPACY_TYPE>.stoplist or "
        "ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.stoplist; accumulated false-positive "
        "ENTITIES -> the suppressed-entity registry (PRD)",
        "A domain-global suppression list mixes three different facts — a language "
        "fact, a type fact, and an accumulated observation about one corpus — under "
        "one name, so none of them can be reviewed on its own terms.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer", scope="section",
    ),
    Entry(
        "relationships.<REL>.equivalents", "domain_bundle", "killed",
        "the rel's `anchors:` — alias phrases ARE rel-evidence tokens",
        "Predicate aliasing laundered drift: an undeclared predicate entered by "
        "resembling a declared one. Schema enforcement now drops-or-flags undeclared "
        "predicates, and the recall the aliases carried is preserved as evidence.",
        "the alias-phrase ruling + the KILLED footer",
    ),
    Entry(
        "relationships.<REL>.negative_patterns", "domain_bundle", "killed",
        "the rel's `negation:` entries, bound to the anchor match they modify",
        "A standalone negative phrase (\"formerly served as\") has no anchor to "
        "negate, so it fires or misses on its own text. A negation cue binds to the "
        "anchor with a position and a window.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer",
    ),
    Entry(
        "relationships.<REL>.direction", "domain_bundle", "killed",
        "`protagonist_role: subject | object | either`",
        "The direction enum expressed the wrong thing. What the field was used for "
        "is which side the protagonist takes — production's registrant_role maps to "
        "the new field directly, with no information loss.",
        "the protagonist_role field description",
    ),
    Entry(
        "relationships.<REL>.subject_patterns", "domain_bundle", "killed",
        "ontology keywords/anchors BY JUSTIFICATION where genuinely type-evidencing; "
        "the rest dropped",
        "Endpoint matching is the ENTITY layer's job. A rel-side pattern that "
        "recognises an endpoint is type evidence written in the wrong place.",
        "the pattern-list ruling + the KILLED footer",
    ),
    Entry(
        "relationships.<REL>.object_patterns", "domain_bundle", "killed",
        "as subject_patterns",
        "Same ruling, same reason: the entity layer owns endpoint recognition.",
        "the pattern-list ruling + the KILLED footer",
    ),
    Entry(
        "relationships.<REL>.enumeration_fan_out", "domain_bundle", "killed",
        None,
        "PRESENT in the v6.2 draft, ABSENT from the ratified v6.3.1 dictionary, and "
        "named in no kill footer. The map records it here so the drop is at least "
        "visible; the disposition itself is NOT ours to write.",
        "UNRULED — no disposition was recorded; the drop is flagged for a decision",
        flags=("UNRULED-DROP",),
    ),
    Entry(
        "gazetteer", "domain_bundle", "killed",
        "product-level MASTER DATA — and the 92 curated surfaces migrate BEFORE the "
        "mechanism is removed, so offering recall is carried by master-data-driven "
        "evidence at every point in the code round",
        "The list was farmed without consultation or completeness and held "
        "confidence-1.0 force authority. Organic surface growth returns only as a "
        "deliberately designed, governed feature — proposed INTO master data, never "
        "forcing authority.",
        "MODEL.md sect. 7 (the named danger)", scope="mechanism",
    ),
    Entry(
        "vocabulary", "domain_bundle", "killed",
        "the pack (language-generic) or the type/rel entries (domain-specific)",
        "A bundle-level vocabulary section is a home for lists that belong to "
        "something — a type, a rel, or the language.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer", scope="section",
    ),
    Entry(
        "vocabulary.honorifics_extension", "domain_bundle", "killed",
        "an ordinary mixed list: a pack ref beside domain literals in the same entry list",
        "Mixed lists ARE extension. A field whose only job is 'the same as that "
        "list, plus these' is the construct restating itself. The name existed in "
        "BOTH the bundle and the pack (the pack read of 2026-08-28 killed it there "
        "on the same reasoning); one ruling, recorded once.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer + the language-pack review",
        aliases=("honorifics_extension",),
    ),
    Entry(
        "vocabulary.self_reference_tokens", "domain_bundle", "renamed",
        "protagonist.self_reference (entries, use=resolve, referent=protagonist)",
        "Self-reference resolves TO the protagonist, so it lives in the protagonist "
        "block; and it is an anchor-object list like every other token list.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer + protagonist.self_reference",
    ),
    Entry(
        "ontology.<TYPE>.subtypes", "domain_bundle", "killed",
        "flat domain types under the shared spaCy parent",
        "TWO TIERS is the entire hierarchy. Within-family re-typing is typing "
        "arithmetic — evidence, observation, re-entry — never schema.",
        "the two-tier type rule; MODEL.md sect. 3",
    ),
    Entry(
        "ontology.<TYPE>.subtypes.<S>.promotion", "domain_bundle", "killed",
        "the evidence algebra: office anchors and rel-endpoint evidence are markers "
        "the observation point adjudicates",
        "A promotion edge is a hardcoded verdict. The same behaviour ('Mr. Smith, "
        "advisor' stays PERSON; 'serves as CEO' promotes) falls out of markers and "
        "thresholds, where it is visible in the ledger.",
        "MODEL.md sect. 3 (NO promotion edges)",
    ),
    Entry(
        "parent_weight", "domain_bundle", "folded",
        "ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.evidence_weights — it is the spaCy ROW "
        "of that map",
        "One family's reliability had a field of its own because spaCy was the only "
        "family anyone weighted. Generalising the map made the special case a row.",
        "domain-bundle.SCHEMA-v6.3.1 evidence_weights description",
    ),
    Entry(
        "type_parent", "domain_bundle", "killed",
        "ontology.<SPACY_TYPE> — ancestry is expressed by POSITION; the flat parent "
        "map is compiler-derived",
        "Superseded by the two-tier ancestry. A separate map restates the tree.",
        "MODEL.md sect. 7", scope="section",
    ),
    Entry(
        "spacy_ner_map", "domain_bundle", "killed",
        "ontology.<SPACY_TYPE> (as type_parent)",
        "A separate NER-to-domain map restated the ancestry the ontology tree "
        "already expresses by position, and could disagree with it.",
        "MODEL.md sect. 7", scope="section",
    ),
    Entry(
        "recognizer_alignment", "domain_bundle", "killed",
        "ontology.<SPACY_TYPE> (as type_parent)",
        "A third name for the same ancestry fact. Three maps of one relationship "
        "is three chances to disagree about it.",
        "MODEL.md sect. 7", scope="section",
    ),
    Entry(
        "subtype_eligibility", "domain_bundle", "killed", None,
        "Superseded by the two-tier rule; there are no subtypes to be eligible for.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "canonical_acronyms", "domain_bundle", "killed", None,
        "Empty ([]) in every bundle ever produced.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "extraction_exclusion_rules", "domain_bundle", "killed",
        "agentic.pre_prompt (its content may seed the guardrail prose)",
        "Archived-era agentic prose; the guardrail slots are where domain prose "
        "reaches a model now.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "entity_canonical_map", "domain_bundle", "killed",
        "master data (alias-within-type identity)",
        "Never valued in any bundle. Identity is master data's job.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "protagonist_binding", "domain_bundle", "killed",
        "the protagonist: block",
        "Never valued; superseded by one protagonist block.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "features", "domain_bundle", "killed",
        "engine/compiler knowledge; per-section toggles live in sections.<S>.features",
        "Which features a bundle's content feeds is engine knowledge, not something "
        "a bundle declares about itself.",
        "MODEL.md sect. 7", scope="section",
    ),
    Entry(
        "spine_role", "domain_bundle", "killed", None,
        "Named in the v6.3.1 kill footer with domain_native; no content to carry.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer",
    ),
    Entry(
        "domain_native", "domain_bundle", "killed", None,
        "Named in the v6.3.1 kill footer with spine_role; no content to carry.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer",
    ),
    Entry(
        "typing_sources", "domain_bundle", "moved",
        "the pipeline file (r3.2)",
        "Which sources type an entity is a pipeline's schedule, not a domain fact.",
        "MODEL.md sect. 7 + r3.2",
    ),
    Entry(
        "prompt_content", "domain_bundle", "killed",
        "pipeline files carry templates; the bundle carries definitions plus the two "
        "agentic guardrail slots",
        "Templates are pipeline objects on the placeholder contract; a bundle "
        "contributes injected VALUES, never whole prompts.",
        "MODEL.md sect. 5 + sect. 7",
    ),
    Entry(
        "descriptor_blocklist", "domain_bundle", "killed",
        "a stoplist entry adorned `match: exact`",
        "The old blocklist IS that adornment. Keeping both names would give one "
        "behaviour two spellings — and 'Common Stock' stays visible as what it is.",
        "anchor-object.SPEC-v6.3.md sugar table",
    ),
    Entry(
        "type_signature_targets", "domain_bundle", "killed",
        "pack `vocabulary/brand_symbols`, referenced from the anchors that use it",
        "One of three homes for ™/®/©. The single home retires the triplication.",
        "anchor-object.SPEC-v6.3.md, Retired by this construct",
    ),
    Entry(
        "common_noun_roles", "domain_bundle", "killed",
        "pack `vocabulary/office_titles`",
        "Promoted: the union of CORPORATE_LEADER.keywords and common_noun_roles, "
        "deduped, is one language-level list with declared consumers.",
        "anchor-object.SPEC-v6.3.md + the ratified pack",
    ),
    Entry(
        "known_organizations", "domain_bundle", "killed",
        "master data (named organisations are instance tokens, never vocabulary)",
        "Proper nouns never live in a generic vocabulary. The no-instance-tokens "
        "edict is the rule this key broke by construction.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer",
    ),
    Entry(
        "domain_ontology", "domain_bundle", "killed",
        "ontology: — twelve per-key dispositions recorded in the v6.3 design review",
        "The wrapper was a container for things that belong to types.",
        "domain-bundle.SCHEMA-v6.3.1 KILLED footer", scope="section",
    ),
    Entry(
        "contract", "domain_bundle", "killed",
        "nothing — the wrapper dissolves; its children sit at the level they describe",
        "Logical placement everywhere. A contract/tuning split described who was "
        "allowed to edit, which is the rubric's job, not the file's shape.",
        "MODEL.md sect. 7 (tuning wrappers) + the KILLED footer", scope="section",
        transparent=True,
    ),
    Entry(
        "tuning", "domain_bundle", "killed",
        "nothing — the wrapper dissolves; reach is the rubric's URI paths",
        "Same ruling as `contract`. No tunable flags in schemas (MODEL sect. 6).",
        "MODEL.md sect. 6 + sect. 7", scope="section", transparent=True,
    ),
    Entry(
        "sections.<S>.tuning", "domain_bundle", "killed", None,
        "NO section-level tuning or gold — the data-scarcity ruling. Sections carry "
        "ent-independent feature toggles and nothing else.",
        "domain-bundle.SCHEMA-v6.3.1 sections description",
    ),
    Entry(
        "sieve_role_types", "domain_bundle", "killed",
        "sections.<S>.features (the seam it died into)",
        "Recorded in the v6.2 draft's sections note; carried forward so the key "
        "resolves rather than 404s.",
        "domain-bundle.SCHEMA-DRAFT sections note",
    ),
    # ---- production key names (the serving bundle's own spellings) ---------
    # The kill footers name the v6.2-DRAFT spellings; the serving bundle uses
    # different ones for the same content, and a reader arrives with the
    # spelling in front of them. Added 2026-08-29 after the production-coverage
    # check (below) measured the gap the footer-coverage check could not see.
    Entry(
        "relationship_patterns", "domain_bundle", "renamed",
        "relationships: — a map keyed by rel name, not a list of pattern objects",
        "The name described the mechanism (patterns) rather than the thing "
        "(relationships), and the list form gave the same rel two spellings "
        "depending on its index.",
        "domain-bundle.SCHEMA-v6.3.1 relationships section", scope="section",
    ),
    Entry(
        "types", "domain_bundle", "renamed",
        "ontology: — keyed by spaCy parent, with domain types nested under it",
        "The v6.3 ontology expresses ancestry by POSITION, so the container is "
        "the tree rather than a flat list of types.",
        "domain-bundle.SCHEMA-v6.3.1 ontology section", scope="section",
    ),
    Entry(
        "anchor_keywords", "domain_bundle", "folded",
        "relationships.<REL>.anchors — its `keywords` become anchor entries; its "
        "`subject_patterns`/`object_patterns` are separately killed; its "
        "`confidence` becomes signal_strength; `enabled` has no successor",
        "One object held four unrelated things: rel evidence tokens, endpoint "
        "recognition, a prior, and a feature flag. Each goes where it belongs.",
        "the pattern-list ruling + domain-bundle.SCHEMA-v6.3.1 relationships.anchors",
    ),
    Entry(
        "source_entity_types", "domain_bundle", "renamed",
        "relationships.<REL>.subject_types",
        "Subject/object is the relation's own vocabulary; source/target was the "
        "graph library's.",
        "domain-bundle.SCHEMA-v6.3.1 subject_types",
    ),
    Entry(
        "target_entity_types", "domain_bundle", "renamed",
        "relationships.<REL>.object_types",
        "The other half of the same rename: an endpoint's role in the RELATION "
        "is subject or object, and calling it a target described how a graph "
        "library stored the edge rather than what the sentence said.",
        "domain-bundle.SCHEMA-v6.3.1 object_types",
    ),
    Entry(
        "semantic_definition", "domain_bundle", "renamed",
        "definition (on the type or the rel that owns it)",
        "Every definition in the bundle is semantic; the qualifier distinguished "
        "nothing.",
        "domain-bundle.SCHEMA-v6.3.1 definition",
    ),
    Entry(
        "positive_examples", "domain_bundle", "renamed",
        "examples.positive — on the type or the rel that owns them",
        "Compile input nests with what it describes (positives seed the "
        "centroid). The flat name could not say whose examples they were.",
        "domain-bundle.SCHEMA-v6.3.1 examples",
    ),
    Entry(
        "negative_examples", "domain_bundle", "renamed",
        "examples.negative — on the type or the rel that owns them",
        "As positive_examples (negatives calibrate the threshold). These are "
        "near-miss SENTENCES and stay sentences; they are not negation cues and "
        "do not migrate to `negation:`.",
        "domain-bundle.SCHEMA-v6.3.1 examples",
    ),
    Entry(
        "relationship_direction_metadata", "domain_bundle", "folded",
        "relationships.<REL>.protagonist_role — production's `registrant_role` "
        "maps to it directly",
        "The block existed to say which side the registrant took. That is one "
        "field on the rel, and the old direction enum expressed the wrong thing.",
        "the protagonist_role ruling", scope="section",
    ),
    Entry(
        "domain_ontology.pattern_negatives", "domain_bundle", "pending_ruling",
        None,
        "BLOCKED (2026-08-29). The ratified disposition for "
        "standalone rel negative phrases sends them to `negation:` cues bound to "
        "anchors. Production's field under that disposition contains no negation "
        "vocabulary at all — 0 of its 20 entries carry any ratified or queued cue "
        "— they are near-miss example sentences. The disposition as ratified "
        "cannot be applied to this content, and choosing a different one is a "
        "ruling, not a migration.",
        "PENDING — raised for a decision",
        scope="content", flags=("BLOCKED",),
        aliases=("pattern_negatives",),
    ),
    Entry(
        "orchestration.strategy", "domain_bundle", "killed", None,
        "Removed 2026-06 as a dead field. "
        "It appeared in BOTH the bundle and the pipeline file and is recorded once: "
        "ordering validity now derives from each capability's registry contract "
        ", never from a named strategy, so neither artifact has a home for it.",
        "removed as a dead field",
    ),
]

# ---------------------------------------------------------------------------
# B. LINGUISTIC PACK — the REMOVED FROM THE PACK footer
# ---------------------------------------------------------------------------
LINGUISTIC_PACK: list[Entry] = [
    Entry(
        "exchange_names", "linguistic_pack", "moved",
        "the master-data family; the ticker mechanic references master data",
        "Proper nouns never live in a language file. Ten exchange names are "
        "instance tokens wearing a vocabulary's clothes.",
        "the v6.3 semantic cleanup of the language pack", scope="list",
    ),
    Entry(
        "self_reference_commons", "linguistic_pack", "dissolved",
        "the DOMAIN's protagonist.self_reference — the financial bundle already "
        "carries all 17 source phrases, so nothing was re-authored",
        "Self-reference follows the domain (a standing rule): what a filing "
        "calls itself is a fact about that domain's texts, not about English.",
        "the v6.3 semantic cleanup of the language pack", scope="list",
    ),
    Entry(
        "overlap_words", "linguistic_pack", "dissolved",
        "refs to function_words + corporate_legal_suffixes, composed AT THE "
        "SIMILARITY FEATURE — the pack never stores a composition",
        "Which lists a feature ignores is that feature's policy. Nine be-verbs and "
        "prepositions folded into function_words; zero extras survived.",
        "the v6.3 semantic cleanup of the language pack", scope="list",
    ),
    Entry(
        "cross_chunk_stoplist", "linguistic_pack", "dissolved",
        "the barred-set COMPOSITION moves to the cross-chunk mechanism's registry "
        "config; residual literals were headed for word_classes/anaphora_tokens "
        "and then dropped entirely (see anaphora_tokens below)",
        "Same rule as overlap_words: a composition is mechanism policy.",
        "the v6.3 semantic cleanup of the language pack", scope="list",
        flags=("NAMES-A-DEAD-LIST",),
    ),
    Entry(
        "generic_nouns", "linguistic_pack", "renamed",
        "class_nouns — and then removed entirely; see the class_nouns entry",
        "First renamed for accuracy (class-denoting nouns), then removed under a "
        "later ruling the same day. Both steps are recorded because a reader "
        "chasing `generic_nouns` needs the whole trail, not its first hop.",
        "the v6.3 semantic cleanup of the language pack, then the lean-start removal of class_nouns", scope="list",
    ),
    Entry(
        "class_nouns", "linguistic_pack", "killed",
        "DOMAIN type stoplists, on demonstrated leakage (lean start: the list is "
        "declared absent, and entries return one at a time with evidence)",
        "An enumerated subset selected by extraction leakage is a suppression list "
        "wearing a linguistics costume: the per-token fact is English, but THE LIST "
        "is policy. All 16 dropped. word_classes retains only closed-class grammar "
        "facts.",
        "lean start: a suppression list is not a language fact (supersedes the earlier sector-noun pack ruling, which "
        "predated the rubric)", scope="list",
    ),
    Entry(
        "anaphora_tokens", "linguistic_pack", "emptied",
        "the key survives in the SCHEMA; the instance carries nothing",
        "All 29 residuals were role/measurement/document words mislabelled as "
        "anaphora — compensation-era. Entries return only by demonstrated leakage.",
        "the lean-start cut", scope="content",
    ),
    Entry(
        "modality_markers", "linguistic_pack", "emptied",
        "the key survives in the SCHEMA; content enters by proposal when it exists",
        "No production content and no engine hardcodes to promote. Instances carry "
        "content; absence means none (chosen-values doctrine).",
        "lean start: content enters by proposal", scope="content",
    ),
    Entry(
        "quantifiers", "linguistic_pack", "emptied",
        "the key survives in the SCHEMA; content enters by proposal when it exists",
        "No production content and no engine hardcodes to promote. A quantifier "
        "list invented to fill the key would be vocabulary with no evidence "
        "behind it — exactly what lean start refuses.",
        "lean start: content enters by proposal", scope="content",
    ),
    Entry(
        "min_entity_length", "linguistic_pack", "moved",
        "an engine default; pipelines override it if they choose",
        "A filter threshold is system policy, not a language fact.",
        "the v6.3 semantic cleanup of the language pack",
    ),
    Entry(
        "tokenization", "linguistic_pack", "dissolved",
        "function_words moved to word_classes; min_entity_length left the pack",
        "The section held one word-class fact and one policy threshold. Neither "
        "belonged under a consumer's name.",
        "the v6.3 semantic cleanup of the language pack", scope="section",
    ),
    Entry(
        "suppression", "linguistic_pack", "dissolved",
        "its lists were renamed, recomposed or removed individually",
        "A section named for what a consumer DOES with the lists is consumer-speak "
        "in a file of language facts.",
        "the v6.3 semantic cleanup of the language pack", scope="section",
    ),
    Entry(
        "similarity", "linguistic_pack", "dissolved",
        "the similarity feature's ignore-set composition",
        "As `suppression`: a consumer's name over a language fact.",
        "the v6.3 semantic cleanup of the language pack", scope="section",
    ),
    Entry(
        "assertion_cues", "linguistic_pack", "renamed",
        "semantics: with negation_markers / modality_markers / quantifiers",
        "'Cue' is consumer-speak; the fact names are what a grammar would print.",
        "the v6.3 semantic cleanup of the language pack", scope="section",
    ),
    Entry(
        "statute_citation_shapes", "linguistic_pack", "renamed",
        "vocabulary/statute_terms",
        "The tokens are the fact; the SHAPE is the mechanic that consumes them, and "
        "lives with the mechanic.",
        "the v6.3 semantic cleanup of the language pack",
    ),
    Entry(
        "general_abbreviations", "linguistic_pack", "renamed",
        "vocabulary/abbreviations (merged with multi_dot_abbreviations)",
        "The split was by surface form — the tokenizer's implementation detail "
        "leaking into data. 'general_' was a non-name, the same disease as "
        "generic_nouns.",
        "the review of the pack's abbreviation lists: one abbreviation fact, one list",
    ),
    Entry(
        "multi_dot_abbreviations", "linguistic_pack", "renamed",
        "vocabulary/abbreviations (merged with general_abbreviations)",
        "The other half of the same merge: one abbreviation fact, one list. The "
        "dot-count split described how the tokenizer matched, not what the "
        "tokens are.",
        "the review of the pack's abbreviation lists: one abbreviation fact, one list",
    ),
    Entry(
        "stoplist.stoplist", "linguistic_pack", "killed",
        "nothing — the pack carries no universal stoplist",
        "The duality was resolved by killing the pack-level list outright; "
        "suppression is a domain decision.",
        "MODEL.md sect. 7 (pack universal stoplist)",
    ),
    Entry(
        "stopwords", "linguistic_pack", "killed", None,
        "The shape-bucket name was killed with the universal stoplist.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "antonym_pairs", "linguistic_pack", "moved",
        "relationships.<REL>.excludes in the domain bundle",
        "Which two relations cannot both hold is a fact about those relations.",
        "the language-pack review", scope="list",
    ),
    Entry(
        "stoplist_by_type", "linguistic_pack", "moved",
        "ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.stoplist",
        "A per-type list in a domain-agnostic pack has no type vocabulary to key on.",
        "the language-pack review", scope="list",
    ),
    Entry(
        "named pack anchor rules", "linguistic_pack", "killed",
        "vocabularies (the pack) + mechanics (engine capabilities) + the "
        "ratification record (provenance) — all nine rules",
        "A rule body in yaml is matching logic in a data file. Vocabulary, "
        "mechanism and provenance are three different things and now have three "
        "homes.",
        "anchor-object.SPEC-v6.3.md, Retired by this construct", scope="mechanism",
        aliases=(
            "anchor_rules", "copyright_leading", "registered_trademark",
            "trademark_trailing", "honorific_adjacency", "appositive_title",
            "ticker_parenthetical", "charter_capture", "legal_suffix_strip",
            "statute_veto",
        ),
    ),
    Entry(
        "subtype_refinement", "linguistic_pack", "killed",
        "a ref to corporate_legal_suffixes (the restated regex dies)",
        "The suffix regex was a second copy of a pack list, written as a pattern.",
        "anchor-object.SPEC-v6.3.md, Retired by this construct",
    ),
    Entry(
        "serves_genre", "linguistic_pack", "killed", None,
        "Genre tags on anchors are killed with the genre-tagging idea; the genre "
        "registry points outward and does not tag vocabulary.",
        "MODEL.md sect. 7",
    ),
    Entry(
        "section", "linguistic_pack", "killed", None,
        "`section:`/`layer:` annotations restated a field's position, which is "
        "banned outright: hierarchy-first means position IS the statement.",
        "MODEL.md sect. 2 + sect. 7",
    ),
    Entry(
        "layer", "linguistic_pack", "killed", None,
        "As `section:` — an annotation restating position.",
        "MODEL.md sect. 2 + sect. 7",
    ),
]

# ---------------------------------------------------------------------------
# C. PIPELINE / ALGEBRA
# ---------------------------------------------------------------------------
PIPELINE: list[Entry] = [
    Entry(
        "abstention.NONE", "pipeline", "killed",
        "admission — entityhood verdicts belong there, not to an observation point",
        "NONE conflated 'this is not any of my types' with 'this is not an entity'. "
        "The second question is admission's, and answering it at observation let a "
        "typing decision quietly delete an entity.",
        "MODEL.md sect. 4 (NONE is dead)",
    ),
    Entry(
        "consumes", "pipeline", "killed",
        "the engine capability registry's I/O contracts",
        "A pipeline file is CONFIG THE ENGINE EXECUTES. Restating each step's I/O "
        "in the file duplicates the registry and drifts from it.",
        "strip consumes/emits from all eight flows",
    ),
    Entry(
        "emits", "pipeline", "killed",
        "the engine capability registry's I/O contracts",
        "The same duplication in the other direction: a step's outputs are its "
        "capability contract, and a file restating them can drift from the "
        "engine that actually produces them.",
        "strip consumes/emits from all eight flows",
    ),

    # -- The formation knobs had TWO HOMES; the flow-wide one is gone --
    #
    # These three were declared 2026-09-02 on `trigger_extraction_step` — a
    # FLOW-WIDE home — while the domain bundle grew a PER-PREDICATE home for the same
    # three behaviours in v6.3.2. Both were declared, nothing said which won, and no
    # gate in this repo could compare them: the pipeline gate judges pipeline files
    # against the pipeline dictionary, the bundle gate judges bundles against the
    # bundle dictionary. The engine picked; the declaration did not.
    #
    # [discovery, fan_out]` is why the per-predicate home is the survivor: the
    # flow-wide knob was discovery-family only and never reached the fan-out binder.
    #
    # TWO OF THE THREE CHANGE SPELLING. A removal matched on NAME would have left two
    # of three behind — the WINDOW-TOKENS-NAME-COLLISION defect one level up — so the
    # destinations below are the domain's spellings, not these.
    Entry(
        "trigger_extraction_step.subject_specificity_gate", "pipeline", "moved",
        "relationships.<REL_NAME>.formation.subject_gate (domain bundle, per predicate)",
        "A flow-wide boolean and a per-predicate field declared the same behaviour "
        "under two names in two artifacts, and nothing declared which one wins. The "
        "per-predicate home survives because it reaches both families; this one "
        "reached the discovery family only.",
        "one home per behaviour: core's per-predicate read landed",
        aliases=("subject_specificity_gate",),
        flags=("TWO-HOMES", "SPELLING-CHANGES-AT-THE-DESTINATION"),
    ),
    Entry(
        "trigger_extraction_step.subject_synthesis_from_self_reference", "pipeline", "moved",
        "relationships.<REL_NAME>.formation.subject_coreference: protagonist "
        "(domain bundle, per predicate)",
        "Same two-homes defect as `subject_specificity_gate`, and the VALUE changes "
        "with the name: the destination names WHO the coreferent subject is, and "
        "`protagonist` is the only referent the v6.3 spine resolves without a "
        "coreference model on the wire. Core REFUSES `enabled` there at artifact load.",
        "one home per behaviour: core's per-predicate read landed",
        aliases=("subject_synthesis_from_self_reference",),
        flags=("TWO-HOMES", "SPELLING-CHANGES-AT-THE-DESTINATION", "VALUE-CHANGES-TOO"),
    ),
    Entry(
        "trigger_extraction_step.object_typing_by_role", "pipeline", "moved",
        "relationships.<REL_NAME>.formation.object_typing_by_role "
        "(domain bundle, per predicate)",
        "Same two-homes defect, and the only one of the three spelled identically in "
        "both artifacts — which is exactly why a removal matched on name would have "
        "reported success having removed one third of the problem.",
        "one home per behaviour: core's per-predicate read landed",
        flags=("TWO-HOMES", "SAME-SPELLING-BOTH-HOMES"),
    ),

    #
    # SCOPED BY FULL KEY, DELIBERATELY. Two of these four leaf names are ALIVE on
    # `birth_slugs.policy` — `max_candidates_per_role` and `top_k` — so an answer given
    # on the bare leaf would tell an author of a perfectly legal birth cap that their
    # key was renamed or deleted. That is the WINDOW-TOKENS-NAME-COLLISION defect
    # re-created inside the error message. `Entry.loud_failure` renders `self.key`, so
    # a lookup arriving by leaf still reads an answer that names `bind_relationships`.
    Entry(
        "bind_relationships.policy.max_candidates_per_role", "pipeline", "renamed",
        "bind_relationships.policy.max_occurrences_per_role (same value, same seam)",
        "It gates a DIFFERENT POPULATION from the `birth_slugs` cap of the same name: "
        "birth_slugs caps candidates BORN per sentence (what legacy "
        "FanOutConfig.max_candidates_per_role = 50 was calibrated against); the binder "
        "caps OCCURRENCES of already-born candidates inside one anchor's window. One "
        "legacy constant under one name at two seams. Core REFUSES the old spelling on "
        "the binder rather than reading it — no dual read, per the ruling.",
        "one legacy name at two seams is split by renaming the binder's cap; no dual read",
        flags=("LEAF-ALIVE-ELSEWHERE: birth_slugs.policy.max_candidates_per_role",),
    ),
    Entry(
        "bind_relationships.policy.type_compat_dominant_ratio", "pipeline", "killed",
        None,
        "Declared with legacy provenance (ScoringConfig.type_compat_dominant_ratio) "
        "and NOTHING in core `src/` ever read it. A declared-and-inert value reads as "
        "a lever that has been considered, which is worse than no declaration. If the "
        "need reappears it comes back WITH A READER — the derivation and its "
        "caller land together or neither does.",
        "a declared value that nothing reads is deleted; it returns with a reader",
    ),
    Entry(
        "bind_relationships.policy.promotion.top_k", "pipeline", "killed",
        None,
        "Declared with legacy provenance (ScoringConfig.promotion_top_k) and NOTHING "
        "in core `src/` ever read it. Re-adding the declaration alone would recreate "
        "exactly the declared-and-inert state that got it deleted; it returns with a "
        "reader or not at all.",
        "a declared value that nothing reads is deleted; it returns with a reader",
        flags=("LEAF-ALIVE-ELSEWHERE: birth_slugs.policy.top_k",),
    ),
    Entry(
        "bind_relationships.policy.promotion.min_prior", "pipeline", "killed",
        None,
        "Declared with legacy provenance (ScoringConfig.promotion_min_prior) and "
        "NOTHING in core `src/` ever read it. Deleted with its sibling `top_k`, which "
        "emptied the `promotion:` block, so the block went too — when the last key "
        "leaves a block, the key leaves with it.",
        "a declared value that nothing reads is deleted; an emptied block goes with it",
    ),
]

# ---------------------------------------------------------------------------
# D. THE ENGINE-HARDCODED CLASS — vocabularies that live in ENGINE SOURCE
# ---------------------------------------------------------------------------
ENGINE_HARDCODED: list[Entry] = [
    Entry(
        "q_head_negation_keywords", "engine_source", "engine_hardcoded_vocabulary",
        "language-generic subset -> pack semantics/negation_markers (DONE: 7 cues "
        "in the ratified pack); rel-specific tokens -> the owning rel's `negation:` "
        "entries at instance migration; the hardcode itself -> deleted in the code "
        "round",
        "Per-relationship negation vocabulary hardcoded in core's q_head validator. "
        "It has no bundle field, so it appears in no census of bundle keys and in no "
        "migration map built from one.",
        "engine-hardcoded vocabularies", scope="content",
    ),
    Entry(
        "entity_type_sieve_literals", "engine_source", "engine_hardcoded_vocabulary",
        "the two marks -> pack vocabulary/brand_symbols (DONE); the eight agency "
        "literals -> NOT the pack (instance tokens; regulator handling is the row-9 "
        "disposition) — they die with the hardcode; the ability to emit types "
        "outside the bundle vocabulary -> the defect itself, replaced by the "
        "vocabulary filter",
        "Constructed bare on a live discovery path and able to emit types outside "
        "the bundle vocabulary.",
        "engine-hardcoded vocabularies", scope="content",
    ),
]

# ---------------------------------------------------------------------------
# E. PARKED — destination is the capability registry, which does not exist yet
# ---------------------------------------------------------------------------
PENDING_REGISTRY: list[Entry] = [
    Entry(
        "similarity ignore-set composition", "linguistic_pack", "pending_registry",
        "the similarity feature's registry-declared default: refs to "
        "word_classes/function_words + vocabulary/corporate_legal_suffixes",
        "Parked, not lost: the composition has a declared destination, and the "
        "pack is already clean of it.",
        "the capability registry requirements", scope="content",
    ),
    Entry(
        "cross-chunk barred-set composition", "linguistic_pack", "pending_registry",
        "the cross-chunk carry mechanism's registry-declared default",
        "The registry requirement states the composition as office_titles + class_nouns + anaphora_tokens "
        "— but class_nouns was removed entirely and anaphora_tokens is empty, both "
        "AFTER that requirement was written. The composition cannot be declared as stated.",
        "the capability registry requirements, superseded in part by the lean-start cut", scope="content",
        flags=("NAMES-A-DEAD-LIST",),
    ),
]

ALL: list[Entry] = (
    DOMAIN_BUNDLE + LINGUISTIC_PACK + PIPELINE + ENGINE_HARDCODED + PENDING_REGISTRY
)


def by_key() -> dict[str, Entry]:
    """Lookup by the last path segment AND the full key, so a compiler can match
    either a bare key it found in a file or a fully-qualified path."""
    index: dict[str, Entry] = {}
    for entry in ALL:
        index.setdefault(entry.key, entry)
        leaf = entry.key.rsplit(".", 1)[-1]
        index.setdefault(leaf, entry)
        for alias in entry.aliases:
            index.setdefault(alias, entry)
    return index


def collisions() -> dict[str, list[str]]:
    """Leaf names claimed by more than one entry.

    `tuning` is both the dead wrapper and the dead section-level field; a reader
    arriving with the bare word could mean either, so the gate names both rather
    than picking one and sounding certain.
    """
    seen: dict[str, list[str]] = {}
    for entry in ALL:
        seen.setdefault(entry.key.rsplit(".", 1)[-1], []).append(entry.key)
    return {leaf: keys for leaf, keys in seen.items() if len(keys) > 1}


def killed_keys() -> dict[str, Entry]:
    """Keys whose appearance in an authored file must fail loudly."""
    return {
        key: entry
        for key, entry in by_key().items()
        if entry.disposition != "engine_hardcoded_vocabulary"
    }


# ---------------------------------------------------------------------------
# COVERAGE — does the map actually cover what the ratified files killed?
# ---------------------------------------------------------------------------
# A migration map is only an authority if it is COMPLETE. Nothing guarantees
# that by inspection: the kill lists are footers in four files, written over
# three days, and the map is hand-assembled from them. So the map checks itself
# against its own sources — every snake_case identifier named in a KILLED /
# REMOVED footer must resolve here. This is the check that catches the author,
# and it has caught the author before.

import re as _re
from pathlib import Path as _Path

FOOTER_MARKERS = ("KILLED", "REMOVED FROM THE PACK", "Retired by this construct")
_IDENT = _re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")

# Words that look like keys but are prose or destinations, not killed keys.
NOT_KEYS = frozenset({
    "domain_bundle", "linguistic_pack", "entry_list", "lower_snake", "two_tier",
    "match_expansion", "ignore_in_similarity", "word_boundary", "whole_surface",
    "require_proper_modifier", "capture_patterns", "self_reference", "master_data",
    "evidence_weights", "hub_eligible", "domain_version", "bundle_schema_version",
    "pack_schema_version", "protagonist_role", "relation_kind", "signal_strength",
    "extraction_hints", "subject_types", "object_types", "declaration_type",
    "negation_markers", "modality_markers", "quantifiers", "function_words",
    "anaphora_tokens", "class_nouns", "office_titles", "brand_symbols",
    "corporate_legal_suffixes", "corporate_name_components", "corporate_suffixes",
    "statute_terms", "pre_prompt", "post_prompt", "domain_field_definitions",
    "domain_schema", "domain_pre_prompt", "domain_post_prompt", "persona_prompt",
    "auto_entertainment", "cross_hub", "min_rel_support", "k_truncation",
    "keep_distribution", "min_independent_sources", "quorum_min_families",
    "strictly_improving", "derived_markers", "birth_seeded", "full_vocab",
    "identity_confirmed_entropy_lock", "engine_release", "display_name",
    "layout_signals", "eligible_domains", "processed_by", "example_key",
    "issued_only", "compiled_at", "derivation_ref", "authored_by",
    "scoring_scope", "threshold_hierarchy", "image_to_text", "xbrl_processing",
    "signature_block", "is_employed_by", "holds_position_at", "leader_md",
    "normalized_surface_and_section", "coalesce_slugs", "rel_scan",
    "scan_relationship_signals", "bind_relationships", "self_reference_defaults",
    "genre_schema_version", "pipeline_schema_version", "linguistic_pack_version",
    # Destinations named inside a removal footer, not keys being removed.
    "word_classes", "master_data_family", "engine_default",
    # The 2026-09-07 pipeline footer names three SURVIVORS
    # as context: `trigger_extraction_step` is the container the three knobs left
    # (it keeps `colon_list_continuation`); `birth_slugs` is the step whose cap of
    # the same name is explicitly UNCHANGED; `engine_constants` is the
    # section of core's capability registry the colon-list row cap went to. Naming the survivor is how a footer says what did NOT move.
    "trigger_extraction_step", "birth_slugs", "engine_constants",
    # `bind_contract` is the v6.3.6 dictionary HEADER holding the closed kind
    # vocabulary for the restored `anchors[].bind` slot. It appears in the
    # v6.3.6 kill footer as the DESTINATION of a superseded key
    # (`subject_patterns`/`object_patterns` -> `bind`, whose kinds are named
    # there), which is the "prose or destinations" case this set exists for. A
    # live header key reported as an unresolved KILLED key is the scanner
    # reading a footer's answer as its question.
    "bind_contract",
})


def footer_keys(design_dir: str | _Path) -> dict[str, list[str]]:
    """Every snake_case identifier named in a kill/removal footer, by file."""
    out: dict[str, list[str]] = {}
    for path in sorted(_Path(design_dir).glob("*.yaml")) + sorted(
        _Path(design_dir).glob("*.md")
    ):
        text = path.read_text(encoding="utf-8")
        chunks = []
        for marker in FOOTER_MARKERS:
            idx = text.find(marker)
            while idx != -1:
                chunks.append(text[idx : idx + 2500])
                idx = text.find(marker, idx + 1)
        found = sorted({m for chunk in chunks for m in _IDENT.findall(chunk)})
        found = [f for f in found if f not in NOT_KEYS]
        if found:
            out[path.name] = found
    return out


def coverage_gaps(design_dir: str | _Path) -> list[tuple[str, str]]:
    """(file, key) for every footer-named key the map does not resolve."""
    index = by_key()
    gaps = []
    for name, keys in footer_keys(design_dir).items():
        for key in keys:
            if key not in index:
                gaps.append((name, key))
    return gaps


# ---------------------------------------------------------------------------
# PRODUCTION COVERAGE — a second, different question from footer coverage
# ---------------------------------------------------------------------------
# `coverage_gaps()` asks: does the map resolve every key the ratified KILL
# FOOTERS name? It answered yes from the first day.
#
# That is not the question a migrating author has. They arrive with the key
# spellings in the SERVING BUNDLE, and those are not the footers' spellings —
# the footers name v6.2-draft fields (`negative_patterns`), production carries
# its own (`pattern_negatives`, `anchor_keywords`, `source_entity_types`). The
# first check cannot see that gap by construction, and reported zero while 42 of
# 53 top-level production keys resolved nowhere.
#
# So: measure the second question too, and RATCHET it. The number is allowed to
# fall; it is not allowed to rise quietly.

def production_gaps(top_level_keys, declared: set[str]) -> list[str]:
    """Top-level serving-bundle keys that neither the dictionary nor the map
    resolves. Top-level only: a reader arrives with a section name, and a
    per-leaf entry for every knob inside a killed container would be noise
    standing in for the container's own disposition."""
    index = by_key()
    return [k for k in top_level_keys if k not in declared and k not in index]


# ---------------------------------------------------------------------------
# VERSION STEPS — rewriting an INSTANCE from one v6.3 version to the next
# ---------------------------------------------------------------------------
# The map above answers "where did this key GO" for a reader. This section does
# the other half of the same job: it rewrites the FILE. A deprecation that a
# human has to apply by hand is a deprecation that lands differently in every
# instance it touches, and `references/bundles/domains/**` is a declared
# generated path precisely so that no hand does it.
#
#
# WHAT A STEP IS ALLOWED TO CHANGE, and it is checked rather than intended:
#
#   * the deprecated keys the target version declares — removed;
#   * `identity.bundle_schema_version` and `identity.domain_version` — bumped;
#   * `identity.provenance` — rewritten to name this step and its input digest.
#
# ANYTHING ELSE IS A REFUSAL. Not a warning: a key strip is a SCHEMA migration and
# not bundle-content authoring, and the line between the two is exactly this
# assertion (a token, a threshold or a list only ever changes in
# the workflow that MEASURED it, which this is not). `changed_leaves()` compares
# the emitted document against the input leaf by leaf, so "no content moved" is a
# checked property of every emission and not a sentence in a dev report.

import hashlib as _hashlib

from . import deprecations as _deprecations
from . import loader as _loader


class MigrationError(RuntimeError):
    """A migration step that cannot proceed. Named, with the rule that stopped it."""


@dataclass(frozen=True)
class VersionStep:
    """One hop on the v6.3 line, `frm` -> `to`."""
    frm: str
    to: str
    why: str
    ruling: str


#: Every instance-migration hop this package can perform, oldest first.
#:
#: Schema 6.3.48 is the first public schema: this package migrates bundles from 6.3.48 onward, and an older
#: bundle is rebuilt on the current schema. No hop from 6.3.48 exists yet, so the table is empty; a later
#: schema version adds its step here, with the rule it applies.
#: The `yaml.safe_dump` line width a step emits at. 100 rather than the library
#: default because it is the width the LANDED v6.3.3 instance was written at, so
#: re-dumping it reproduces its own bytes and the migration diff contains only the
#: lines the receipt names. See the layout-faithfulness note in `apply_step`.
DUMP_WIDTH = 100


VERSION_STEPS: tuple[VersionStep, ...] = ()

#: The first schema version this package migrates from, and what it says about an older bundle.
FIRST_MIGRATABLE = (6, 3, 48)
OLDER_BUNDLE = ("this package migrates bundles from schema 6.3.48 onward; an older bundle is rebuilt on the "
                "current schema")

#: From 6.3.47 a bundle names no pack: the pin list is replaced by an include list, which is content a step may not choose.
INCLUDE_VERSION = (6, 3, 47)


def _move_to_paths(before: dict, after: dict, renames: list, name: str) -> list[str]:
    """Write every top-level key a `move_to_path` rename moved at its dotted destination (6.3.48: `dependency_roles`
    -> `ner_models.dependency_roles`), unchanged and in place, and return `old -> new` for each. REFUSES when the
    destination's parent is absent (a step does not author a model declaration) or the destination is already set to
    another value (two places, two contents: which one is meant is the author's call, not the step's)."""
    out: list[str] = []
    for r in renames:
        if r.conversion != "move_to_path" or r.key not in before or not r.applies_at("/" + r.key):
            continue
        *parents, leaf = r.now.split(".")
        node = after
        for k in parents:
            node = node.get(k) if isinstance(node, dict) else None
            if not isinstance(node, dict):
                raise MigrationError(f"{name}: `{r.key}` moves to `{r.now}`, and the instance declares no "
                                     f"`{'.'.join(parents)}` mapping to hold it; a step does not author one")
        if leaf in node and node[leaf] != before[r.key]:
            raise MigrationError(f"{name}: `{r.key}` (top level) and `{r.now}` are both set and differ; the step "
                                 "does not choose between them")
        node[leaf] = _copy.deepcopy(before[r.key])
        out.append(f"{r.key} -> {r.now}")
    return out


def _version_tuple(version: str) -> tuple[int, ...]:
    return tuple(int(x) for x in str(version).split(".") if x.isdigit())


def _version_at_least(version: str, floor: str) -> bool:
    def parts(raw: str) -> tuple[int, ...]:
        return tuple(int(x) for x in str(raw).split(".") if x.isdigit())
    return parts(version) >= parts(floor)


def _declares_bootstrap_edit(version: str, archive_dir=None) -> bool:
    """Does the archived dictionary for `version` declare the stamp field?

    ASKED OF THE DICTIONARY rather than assumed from a version number. The field
    entered on v6.3.5, and a hard-coded floor here would be a second opinion about
    the schema living in the migration — the exact arrangement the deprecation
    list was moved OUT of this module to avoid.
    """
    from . import dictionary as _dictionary
    archive = _deprecations.archive_for(version, archive_dir or _deprecations.ARCHIVE)
    if not archive.is_file():
        return False
    root = _dictionary.load(archive)
    return any(n.path == ("identity", "provenance", "bootstrap_edit")
               for n in root.walk())


def step_to(version: str) -> VersionStep:
    """The step that lands on `version`. Raises if there is none; for a version at or below 6.3.48 the message says
    that an older bundle is rebuilt on the current schema."""
    if _version_tuple(version) == FIRST_MIGRATABLE:
        raise MigrationError(f"nothing to migrate to v{version}: 6.3.48 is the first public schema, so a bundle at "
                             "6.3.48 is already on it and no step lands there")
    if _version_tuple(version) < FIRST_MIGRATABLE:
        raise MigrationError(f"no step lands on v{version}: {OLDER_BUNDLE}")
    for step in VERSION_STEPS:
        if step.to == str(version):
            return step
    known = ", ".join(s.to for s in VERSION_STEPS)
    declared = f"it declares steps onto {known}" if known else "it declares no step after 6.3.48 yet"
    raise MigrationError(
        f"no migration step lands on v{version}: {declared}. A step is declared in `VERSION_STEPS` with what it "
        "changes and why; it is not improvised at the command line.")


def _leaves(node: object, path: tuple[str, ...] = ()) -> dict[str, object]:
    """Every scalar leaf of a document, keyed by its dotted path.

    List members are indexed (`anchors.0.position`), because a reordered list is a
    content change and a set comparison would call it equal.
    """
    out: dict[str, object] = {}
    if isinstance(node, dict):
        for key, value in node.items():
            out.update(_leaves(value, path + (str(key),)))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            out.update(_leaves(value, path + (str(i),)))
    else:
        out[".".join(path)] = node
    return out


def changed_leaves(before: object, after: object) -> list[str]:
    """Dotted paths whose value moved, appeared or vanished between two documents."""
    old, new = _leaves(before), _leaves(after)
    moved = {p for p in set(old) & set(new) if old[p] != new[p]}
    return sorted(moved | (set(old) ^ set(new)))


def _strip(node: object, entries: list, path: tuple[str, ...],
           removed: list[str], renames: list | None = None,
           converted: list[str] | None = None) -> object:
    """`node` with every RETIRED key handled, recording where each was.

    Two dispositions in one walk, because they are decided per key and a second
    pass would have to re-derive which keys the first one had already moved:

      DEPRECATED  the key is removed. There is nowhere for the content to go.
      RENAMED     the key is removed, and — where the entry declares a
                  `conversion:` — its VALUE is written under the new name if the
                  new name is not already there. If it IS already there, the new
                  name WINS and the old key is simply dropped: the whole point of
                  the ruling is that one spelling is authoritative, so a migration
                  that preferred the retired one would be undoing the ruling it is
                  implementing. Recorded as `stripped`, not `converted`, so the
                  receipt distinguishes "rewritten" from "dropped as duplicate".

    A rename with NO declared conversion is still REMOVED and is NOT rewritten:
    that is what "the emitting generator writes the new name" means, and inventing
    a value for it here would be authoring content.
    """
    renames = renames or []
    converted = converted if converted is not None else []
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            where = "/".join(path + (str(key),))
            dotted = ".".join(path + (str(key),))
            hit = next((e for e in entries
                        if str(key) == e.key and e.applies_at("/" + where)), None)
            if hit is not None:
                removed.append(dotted)
                continue
            moved = next((r for r in renames
                          if str(key) == r.key and r.applies_at("/" + where)), None)
            if moved is not None:
                if moved.conversion == "scalar_to_one_element_list" and \
                        moved.now not in node:
                    out[moved.now] = [value]
                    converted.append(f"{dotted} -> "
                                     + ".".join(path + (moved.now,)))
                elif moved.conversion == "move_to_path":
                    # moved, not stripped: the caller writes the value at `moved.now` (`_move_to_paths`)
                    pass
                else:
                    removed.append(dotted)
                continue
            out[key] = _strip(value, entries, path + (str(key),), removed,
                              renames, converted)
        return out
    if isinstance(node, list):
        return [_strip(v, entries, path + (str(i),), removed, renames, converted)
                for i, v in enumerate(node)]
    return node


@dataclass
class StepResult:
    """What a step produced, and everything a reviewer needs to check it."""
    document: dict
    step: VersionStep
    stripped: list[str]
    input_sha256: str
    output_sha256: str
    yaml_text: str
    deprecated_keys: tuple[str, ...]
    #: `old.path -> new.path` for every site a declared rename REWROTE. Kept apart
    #: from `stripped` because they are different claims about the content: a
    #: strip says a value is gone, a conversion says the same value is now
    #: somewhere else, and a receipt that reported both as "removed" would let a
    #: rewrite pass for a deletion.
    converted: tuple[str, ...] = ()
    renamed_keys: tuple[str, ...] = ()
    #: Did re-dumping the INPUT reproduce the input's own bytes? When true, every
    #: line of the emitted diff is a change the receipt names.
    layout_faithful: bool = True
    #: `identity.domain_version` either side. Recorded apart from the schema
    #: version because the two are different claims — which archived dictionary
    #: the file conforms to, and which landed directory it compiles into — and a
    #: receipt that named only one let a reader assume the other moved with it.
    domain_version_before: str = ""
    domain_version_after: str = ""


PROVENANCE_NOTE = (
    "Emitted by `python -m scripts.v63.migration` (VersionStep {frm} -> {to}) from "
    "the LANDED {source} (sha256 {input_sha}). A SCHEMA MIGRATION, not content "
    "authoring: the step removed the {n_keys} key(s) v{to} deprecates "
    "({keys}) — {n_stripped} site(s) — {renamed}bumped `bundle_schema_version` and "
    "`domain_version`, and rewrote this note. Every other leaf of the document is "
    "byte-equal to the input, asserted by `migration.changed_leaves` before the "
    "file was written (no token, threshold or list moves outside "
    "the workflow that measured it). Ruling: {ruling}"
)

#: What a migration step writes into `identity.provenance.bootstrap_edit` (schema
#: v6.3.5). A version hop MOVES non-TUNABLE slots by design — it bumps
#: `bundle_schema_version` and `domain_version`, both BOOTSTRAP_ONLY — so a step
#: that did not stamp its own emission would produce a file the surface gate then
#: refused to land, and the two mechanisms would be at war over the same
#: sanctioned act. It stamps the RULING, which is what the stamp is for.
BOOTSTRAP_EDIT_NOTE = (
    "schema migration v{frm} -> v{to}, `scripts.v63.migration` VersionStep. "
    "Ruling: {ruling}"
)


def apply_step(source, step: VersionStep, *,
               archive_dir=None, domain_version: str | None = None) -> StepResult:
    """Rewrite the instance at `source` onto `step.to`.

    REFUSES rather than emitting when the input does not declare `step.frm`, when
    the target version declares no deprecations (a step with nothing to do is a
    step pointed at the wrong version), or when any leaf outside the three
    permitted ones moved.

    `domain_version` is the RULING for an instance whose domain version does not
    track its schema version (the finance line after financial-v6.3.14: domain
    6.3.18 on schema 6.3.14). Omitted, the step keeps the original contract — the
    input's `domain_version` must equal `step.frm` and becomes `step.to`, so every
    archived hop reproduces its landed output. Given, the input's domain version
    may be anything, and the new one must be strictly later than it and no earlier
    than `step.to`: a domain version that went backwards, or fell below the schema
    it now conforms to, would name a landed directory that already means something
    else.
    """
    import yaml as _yaml

    source = _Path(source)
    raw = source.read_bytes()
    input_sha = _hashlib.sha256(raw).hexdigest()

    result = _loader.load_repaired(source)
    if result.repairs:
        raise MigrationError(
            f"{source.name} needs {len(result.repairs)} quoting repair(s) to "
            "parse. A migration that silently normalises its input is a content "
            "change wearing a version bump: "
            + "; ".join(r.describe() for r in result.repairs))
    before = result.data
    if not isinstance(before, dict):
        raise MigrationError(f"{source.name} did not load as a mapping")

    identity = before.get("identity") or {}
    declared = str(identity.get("bundle_schema_version")
                   or before.get("bundle_schema_version") or "")
    if _version_tuple(declared) < FIRST_MIGRATABLE or _version_tuple(step.frm) < FIRST_MIGRATABLE:
        raise MigrationError(f"{source.name} declares bundle_schema_version {declared!r}: {OLDER_BUNDLE}")
    if declared != step.frm:
        raise MigrationError(
            f"{source.name} declares bundle_schema_version {declared!r}; the "
            f"{step.frm} -> {step.to} step is for a v{step.frm} instance. Judging "
            "one version's file by another version's rules is how an undeclared "
            "key travels.")
    input_domain_version = str(identity.get("domain_version") or "")
    if domain_version is not None:
        domain_version = str(domain_version)
        if not (_version_tuple(domain_version) > _version_tuple(input_domain_version)
                and _version_tuple(domain_version) >= _version_tuple(step.to)):
            raise MigrationError(
                f"{source.name} has domain_version {input_domain_version!r}; the "
                f"ruled domain_version {domain_version!r} must be strictly later "
                f"than it and no earlier than the target schema {step.to}.")
    elif input_domain_version != step.frm:
        raise MigrationError(
            f"{source.name} has domain_version {input_domain_version!r} and "
            f"bundle_schema_version {declared!r}. This step bumps the two "
            "together because the landed compiled directory is named from "
            "`domain_version` (`land_compiled.expected_directory_name`); an "
            "instance whose domain version tracks something else needs a ruling, "
            "not a guess — pass it as `--domain-version`.")
    new_domain_version = domain_version if domain_version is not None else step.to

    kwargs = {} if archive_dir is None else {"archive_dir": archive_dir}
    entries = _deprecations.for_version(step.to, **kwargs)
    # ONLY the renames that declare a CONVERSION. A rename without one is
    # enforced by the gates (validate and compile both refuse the old name) but
    # is NOT rewritten here, and it must not be: `_strip` would remove the key
    # and write nothing in its place, which is a CONTENT DELETION dressed as a
    # version bump — the one thing a step may never do. It is
    # also what "the emitting generator writes the new name" means, which is the
    # disposition the v6.3.3 `window_tokens` rename was recorded with.
    #
    # Found by the v6.3.4 step's own reproduction test: including the
    # non-convertible rename changed the 6.3.3 -> 6.3.4 provenance note, so the
    # step stopped reproducing an instance that is already landed and committed.
    # A step's output is a function of its input and the version it targets, and
    # an ARCHIVED hop's output must not move because a LATER version taught the
    # mechanism a new trick.
    renames = [r for r in _deprecations.renames_for_version(step.to, **kwargs)
               if r.conversion and _version_at_least(step.to, r.since)]
    if not entries and not renames:
        raise MigrationError(
            f"v{step.to} declares no deprecated and no renamed keys (checked in its "
            f"archived dictionary). A rewrite step with nothing to rewrite has "
            "either lost its archive or is pointed at the wrong version; either way "
            "it must not emit a file that differs from its input only in a version "
            "string.")

    # THE 6.3.28 ALIAS GUARD. `symmetric` is the first deprecated key that was, one version earlier,
    # a legal way of STATING content (`direction`). Stripping it is content-free only where the
    # predicate states the direction a second time; otherwise the strip deletes the predicate's
    # direction and the output is refused by the compile (`validator.direction.missing`) — so the
    # step refuses first, naming the emitter that may write `direction`.
    if any(e.key == "symmetric" for e in entries):
        lone = sorted(name for name, spec in (before.get("relationships") or {}).items()
                      if isinstance(spec, dict) and "symmetric" in spec and "direction" not in spec)
        if lone:
            raise MigrationError(
                f"{source.name}: {len(lone)} predicate(s) state their direction ONLY through the "
                f"deprecated `symmetric` alias ({', '.join(lone)}). Stripping it would delete content. "
                "Write `direction` (true -> undirected, false -> directed) with "
                "`python -m scripts.v63.bootstrap_edit` first; the step then strips the redundant key.")

    # THE MASTER-REFERENCE GUARD. A `master_data` URI names a snapshot (`@sha256-<64 hex>` or `@current`); a
    # named version (`@v1`) is refused. Rewriting the tag would AUTHOR content (which snapshot?), the one thing a
    # step may never do, so the step refuses with the gate's own key and the instance keeps its version.
    from . import master_ref as _master_ref
    probe = {**before, "identity": {**identity, "bundle_schema_version": step.to}}
    refused = _master_ref.problems(probe)
    if refused:
        raise MigrationError(
            f"{source.name}: {len(refused)} master reference(s) the v{step.to} grammar refuses — "
            + "; ".join(refused) + ". A step does not choose a snapshot: name it by hash with "
            "`python -m scripts.v63.bootstrap_edit` (or stay on the earlier schema, which compiles forever).")

    stripped: list[str] = []
    converted: list[str] = []
    after = _strip(before, entries, (), stripped, renames, converted)
    moved_paths = _move_to_paths(before, after, renames, source.name)
    after["identity"]["bundle_schema_version"] = step.to
    after["identity"]["domain_version"] = new_domain_version
    keys = tuple(e.key for e in entries)
    renamed_keys = tuple(f"{r.key}->{r.now}" for r in renames)
    provenance = {
        "authored_by": PROVENANCE_NOTE.format(
            frm=step.frm, to=step.to, source=source.name, input_sha=input_sha[:16],
            n_keys=len(keys), keys=", ".join(f"`{k}`" for k in keys),
            n_stripped=len(stripped),
            renamed=(f"applied the {len(renames)} rename(s) it declares "
                     f"({', '.join('`' + k + '`' for k in renamed_keys)}) — "
                     f"{len(converted)} rewritten — " if renames else ""),
            ruling=step.ruling),
    }
    # The stamp, for the reason recorded on BOOTSTRAP_EDIT_NOTE. Written only when
    # the TARGET version declares the field, so a step onto an earlier version does
    # not emit a key that version has never heard of.
    if _declares_bootstrap_edit(step.to, archive_dir):
        provenance["bootstrap_edit"] = BOOTSTRAP_EDIT_NOTE.format(
            frm=step.frm, to=step.to, ruling=step.ruling)
    # only `authored_by` and `bootstrap_edit` are the step's own; every other provenance key is carried.
    carried = {k: v for k, v in (identity.get("provenance") or {}).items() if k not in provenance}
    provenance = {**provenance, **carried}
    after["identity"]["provenance"] = provenance

    permitted = {"identity.bundle_schema_version", "identity.domain_version"}
    # A CONVERSION moves a leaf, and it is the one move a step is allowed. Both
    # ENDS are permitted and both are taken from what the conversions actually
    # REPORTED — not from "anything under a renamed key's new name" — so a
    # conversion that wrote somewhere it did not report is still caught below.
    # The destination is indexed `.0` because the value lands as a ONE-ELEMENT
    # list and `_leaves` indexes list members; a conversion that produced two
    # elements would show up here as an unpermitted leaf, which is correct.
    for entry in converted:
        source_leaf, destination = entry.split(" -> ")
        permitted |= {source_leaf, f"{destination}.0"}
    # A `move_to_path` moves a whole subtree, unchanged (`_move_to_paths` checked the equality): every leaf under
    # either end is the move's, and nothing else is.
    move_prefixes = [end for pair in moved_paths for end in pair.split(" -> ")]
    converted.extend(moved_paths)
    moved = [p for p in changed_leaves(before, after)
             if p not in permitted
             and not p.startswith("identity.provenance")
             and not any(p == x or p.startswith(x + ".") for x in move_prefixes)
             # a stripped key may be a CONTAINER (6.3.37's `identity_resolution.families`): every leaf under it goes
             # with it, so a leaf is permitted when it IS a stripped path or lies beneath one
             and not any(p == x or p.startswith(x + ".") for x in stripped)]
    if moved:
        raise MigrationError(
            f"the {step.frm} -> {step.to} step changed {len(moved)} leaf/leaves it "
            "is not permitted to touch — a schema migration does not author "
            f"content: {moved[:10]}")

    def dump(document) -> str:
        return _yaml.safe_dump(document, sort_keys=False, allow_unicode=True,
                               width=DUMP_WIDTH, default_flow_style=False)

    # LAYOUT FAITHFULNESS, measured rather than hoped for. `changed_leaves` above
    # proves no CONTENT moved; this asks the different question a human reviewer
    # actually asks of the diff — did anything move that the receipt does not
    # mention. Re-dump the INPUT through the same dumper: if it comes back as the
    # input's own bytes, then every line of the emitted diff is a recorded change
    # and nothing else, and `git diff` is a usable review instrument on a 490-line
    # bundle. DUMP_WIDTH is set to the value that makes this true of the landed
    # v6.3.3 instance, found by measurement (100; 105 and 110 both re-wrap 24+
    # lines of `definition:` prose that no rule asked to move).
    #
    # NOT a refusal when it fails. Layout is not content, the content assertion is
    # separate and absolute, and an instance emitted by some future generator with
    # other dump options must still be migratable. It is REPORTED, in the receipt,
    # so a noisy diff is explained by the receipt instead of investigated.
    input_body = "".join(line for line in raw.decode("utf-8").splitlines(keepends=True)
                         if not line.startswith("#"))
    layout_faithful = dump(before) == input_body

    text = ("# financial bundle, migrated v{frm} -> v{to} by "
            "`python -m scripts.v63.migration`.\n"
            "# Do not hand-edit: `references/bundles/domains/**` is a declared "
            "generated path.\n").format(frm=step.frm, to=step.to)
    text += dump(after)

    # Reparse the BYTES that will be written. `changed_leaves` above compared two
    # in-memory documents; a dump that round-trips to something else would slip
    # past it, and the emitted file is what gets landed.
    reparsed = _yaml.safe_load(text)
    drift = [p for p in changed_leaves(after, reparsed)]
    if drift:
        raise MigrationError(
            "the emitted YAML does not reparse to the document that was checked: "
            f"{drift[:10]}")

    return StepResult(
        document=after, step=step, stripped=stripped, input_sha256=input_sha,
        domain_version_before=input_domain_version,
        domain_version_after=new_domain_version,
        output_sha256=_hashlib.sha256(text.encode("utf-8")).hexdigest(),
        yaml_text=text, deprecated_keys=keys, layout_faithful=layout_faithful,
        converted=tuple(converted), renamed_keys=renamed_keys,
    )


def receipt(result: StepResult, source, output) -> str:
    """The migration receipt: what went in, what came out, what was removed.

    A receipt that only says "migrated" is why the source_digest of a compiled
    artifact once moved with nothing anywhere to explain it. Digests both ends,
    and names every stripped site — including when there are none, because "the
    key was absent" and "the strip did not run" are otherwise the same record.
    """
    step = result.step
    lines = [
        f"# Migration receipt — v{step.frm} -> v{step.to}",
        "",
        f"    step             VersionStep({step.frm} -> {step.to})",
        f"    ruling           {step.ruling}",
        f"    input            {source}",
        f"    input sha256     {result.input_sha256}",
        f"    output           {output}",
        f"    output sha256    {result.output_sha256}",
        f"    identity.bundle_schema_version  {step.frm} -> {step.to}",
        f"    identity.domain_version         "
        f"{result.domain_version_before or step.frm} -> "
        f"{result.domain_version_after or step.to}",
        f"    deprecated keys  {', '.join(result.deprecated_keys) or '(none)'}"
        f"  ({len(result.deprecated_keys)} declared by v{step.to})",
        f"    renamed keys     {', '.join(result.renamed_keys) or '(none)'}"
        f"  ({len(result.renamed_keys)} declared by v{step.to})",
        f"    sites stripped   {len(result.stripped)}",
        f"    sites converted  {len(result.converted)}",
        f"    layout faithful  {'yes' if result.layout_faithful else 'NO'}"
        + ("  (re-dumping the input reproduces its own bytes, so every line of "
           "the diff\n                     below is a change this receipt names)"
           if result.layout_faithful else
           "  (the input was written with other dump options, so the diff\n"
           "                     also contains re-wrapped prose. Content is "
           "unaffected — that is\n                     asserted separately and "
           "absolutely by `changed_leaves`)"),
    ]
    by_name: dict[str, list[str]] = {}
    for path in result.stripped:
        by_name.setdefault(path.rsplit(".", 1)[-1], []).append(path)
    for key in result.deprecated_keys:
        hits = by_name.get(key, [])
        lines.append(f"      {key}: {len(hits)}"
                     + (f"  ({', '.join(hits)})" if hits
                        else "  (absent from the input — nothing to strip; the "
                             "validator refusal is proven on a planted instance)"))
    for pair in result.renamed_keys:
        old = pair.split("->")[0]
        dropped = by_name.get(old, [])
        rewritten = [c for c in result.converted
                     if c.rsplit(" -> ", 1)[0].rsplit(".", 1)[-1] == old]
        lines.append(
            f"      {pair}: {len(dropped)} dropped / {len(rewritten)} rewritten"
            + ("  (dropped where the input already carried the new name — the "
               "list is authoritative)" if dropped and not rewritten
               else f"  ({', '.join(rewritten)})" if rewritten
               else "  (absent from the input — nothing to rewrite)"))
    if result.converted:
        lines.append("")
        lines.append("    conversions written  " + str(len(result.converted))
                     + "  (a conversion is the ONE write a step may make; each")
        lines.append("                         destination is in the permitted set "
                     "by NAME, so a")
        lines.append("                         conversion that wrote anywhere else "
                     "is still refused)")
    lines += [
        "",
        "    other leaves changed  0  (asserted by `migration.changed_leaves`",
        "                             before the file was written; a schema",
        "                             migration does not author content)",
        f"    permitted changes     identity.bundle_schema_version -> {step.to},",
        f"                          identity.domain_version -> "
        f"{result.domain_version_after or step.to},",
        "                          identity.provenance (this step's note, and its",
        "                          `bootstrap_edit` stamp where the target version",
        "                          declares one)",
        "",
        f"    why  {step.why}",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(
        description="Rewrite a v6.3 domain instance onto a later v6.3 version.")
    ap.add_argument("--instance", required=True, type=_Path)
    ap.add_argument("--to", required=True,
                    help="the schema version to migrate onto, after 6.3.48 (this package migrates bundles from "
                         "6.3.48 onward)")
    ap.add_argument("--out", required=True, type=_Path)
    ap.add_argument("--domain-version",
                    help="the ruled identity.domain_version, for an instance whose "
                         "domain version does not track its schema version")
    ap.add_argument("--receipt", type=_Path,
                    help="where to write the migration receipt (also printed)")
    args = ap.parse_args(argv)

    try:
        step = step_to(args.to)
        result = apply_step(args.instance, step, domain_version=args.domain_version)
    except MigrationError as exc:
        print(f"REFUSING to migrate: {exc}")
        return 2

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(result.yaml_text, encoding="utf-8")
    text = receipt(result, args.instance, args.out)
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


MIGRATION_MOVED: dict[str, str] = {
    "linguistic_packs": "no pack pins: the pack copy leaves the bundle; its lists are the bundle's own typed list "
                        "fields (list_fields) and named includes",
    "identity.linguistic_packs": "no pack pins: the pin list becomes `include:`",
    "compile_provenance.pack_digests": "no pack is read; the list layer records list_fields origins",
    "compile_provenance.pack_receipt": "no pack is read",
    "compile_provenance.pack_receipt_sha256": "no pack is read",
    "compile_provenance.note": "the old compile's pack-copy note; the 6.3.48 compile writes its own provenance",
}


def key_paths(node, path: str = "", out: set | None = None) -> set[str]:
    """Every dict key path of a compiled bundle; list elements collapse to `[]`."""
    out = set() if out is None else out
    if isinstance(node, dict):
        for k, v in node.items():
            p = f"{path}.{k}" if path else str(k)
            out.add(p)
            key_paths(v, p, out)
    elif isinstance(node, list):
        for v in node:
            key_paths(v, path + "[]", out)
    return out


def _moved(path: str) -> str | None:
    bare = path.replace("[]", "")
    for prefix, why in MIGRATION_MOVED.items():
        if bare == prefix or bare.startswith(prefix + "."):
            return why
    return None


def key_preservation_problems(old: dict, new: dict) -> list[str]:
    """The old-shape bundle's key paths the migrated bundle lost, outside MIGRATION_MOVED (empty = preserved)."""
    return sorted(p for p in key_paths(old) - key_paths(new) if _moved(p) is None)
