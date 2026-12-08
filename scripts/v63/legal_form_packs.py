"""Generate the ADR-110 linguistic packs: per-language legal-form packs, en 7.0.0 and global 1.0.0 (candidates).

    python3 -I -m scripts.v63.legal_form_packs [--out DIR] [--log PATH] [--check]

Inputs (all tracked, all read-only):
  * references/common/linguistic/sources/elf-code-list-v1.6.csv      GLEIF ELF code list v1.6 (sha256 pinned)
  * references/common/linguistic/sources/company-cue-words.yaml      the company cue words (content; rule 3)
  * docs/sprints/sprint-adr110-legal-forms-20261113/curation/supplement-sources.yaml and
    curation/lists/supplement-candidates.tsv                        the tagged supplement (kept whole; CTO L4)
  * references/common/en-linguistic-v6.6.1.yaml                       the en base (blocks carried byte-for-byte,
    except the named edits in `en_pack`)

Outputs (deterministic: the same inputs give the same bytes):
  * <out>/<lang>-linguistic-v1.0.0.yaml for every ELF language but en; <out>/en-linguistic-v7.0.0.yaml;
    <out>/global-linguistic-v1.0.0.yaml. Default <out>: references/common/linguistic/candidates/ (UNRATIFIED).
  * the build log (default docs/sprints/sprint-adr110-legal-forms-20261113/artifacts/pack-build-log.md): every
    file's sha256, and every disabled entry with its reason.

THE LIST DECIDES (v2 rule 2; CTO ruling L4, 2026-11-13). Every ELF form and every supplement spelling is an
ENABLED entry, with exception rules fixed in advance: an entry whose key equals a company cue word is disabled
(R5: a word is in one block only), an entry whose key is empty is disabled ("empty key"), and an entry whose key is
one character is disabled ("single-character key"; CTO-20261113-b56, core's load refusal d). No evidence count,
audit, class list, override or held row decides an entry.

SPELLED-OUT NAMES (CTO-20261113-b29, the CEO's E1). Every active ELF row's local legal-form name is a form of that
row (`kind: name`), so `Limited Liability Company` and `LLC` reach the matcher alike, under the same rules, plus one
(CEO F7; CTO-20261113-b32): an entry made only of names whose spelling is an English WordNet 3.0 lemma is disabled,
"ordinary word: ambiguous in running text".

ONE KEY, IGNORING CASE AND PUNCTUATION (CEO ruling E1, ledger legal-forms-fold-case-and-punctuation-20261113; F2,
F5.6). The key is core's `surface.legal_forms.form_key`: NFC, casefolded, letters and digits only. `L.L.C.` = `LLC` =
`llc`; `Co., Ltd.` = `Co Ltd`. Spellings equal under the key are one entry; there is no `case` to choose.

HONORIFICS GET THE LEGAL-FORM TREATMENT (CEO F11, ledger honorifics-like-legal-forms-now-20261113; CTO F11a, b120).
Each language pack's `vocabulary.honorifics` (marked `consolidated_by: global`) holds that language's titles and
suffixes as records `{form, kind: title | suffix, source}`: English as today (the 50 values of en 6.6.1, a value is a
`suffix` when its key is the key of a Faker `en` `suffixes*` value), every other language from the pinned Faker
40.36.0 locale files (`scripts/v63/faker_titles.py`; an empty, declared block where Faker has none). Global 1.0.0
consolidates them into one `honorifics` record per (key, kind), every record enabled except: an empty or one-character
key, and the one-block rule against `company_cue_words`, the en `function_words` and the en `name_particles` (F11a
item 2). The WordNet test stays in F7's own scope (legal-form entries made only of full names; F11a item 5): it never
tests an honorific. A key in both `corporate_legal_forms` and `honorifics` stays enabled in both (F11 item 4).

`--check` regenerates into a temporary directory and fails if any committed candidate differs (the generator is
the product; the candidates are never edited by hand).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import tempfile
import unicodedata
from collections import defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SPRINT = ROOT / "docs" / "sprints" / "sprint-adr110-legal-forms-20261113"
CUR = SPRINT / "curation"
ELF = ROOT / "references" / "common" / "linguistic" / "sources" / "elf-code-list-v1.6.csv"
ELF_SHA = "c55edc421e49ce362457f772d6bfa41f5fc63ecaadea74db5735722625506ef4"
EN_BASE = ROOT / "references" / "common" / "en-linguistic-v6.6.1.yaml"
OUT = ROOT / "references" / "common" / "linguistic" / "candidates"
LOG = SPRINT / "artifacts" / "pack-build-log.md"
ELF_SOURCE = "gleif-elf-code-list@1.6"
LEGACY_SOURCE = "en-linguistic@6.6.1"
LANG_VERSION = "1.0.0"
EN_VERSION = "7.0.0"
GLOBAL_VERSION = "1.0.0"
SCHEMA = "7.0"
RETIRED = ("corporate_suffixes", "corporate_legal_suffixes")
CUE_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "company-cue-words.yaml"
#: The recorded disables of legal-form keys.
#: Content, read whole; each entry disables one key with its
#: recorded reason. No key list in code.
CEO_DISABLES_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "ceo-disables.yaml"
EMPTY_KEY_REASON = "empty key"
SINGLE_CHARACTER_REASON = "single-character key"
#: No hand list: the words are read from the pack.
FUNCTION_WORD_REASON = "function word: a word is in one block only"
ORDINARY_WORD_REASON = "ordinary word: ambiguous in running text"
WORDNET = ROOT / "references" / "common" / "linguistic" / "sources" / "wordnet-3.0"
WORDNET_MANIFEST_SHA = "70b39ac062ee60665c2bf6d507095f2832e1b212555b4090ef5a9b40ea37ace0"


def wordnet_lemmas() -> frozenset:
    """Every WordNet 3.0 lemma the vendored files hold (noun, verb, adjective), read whole, each file checked against
    the pinned manifest. Multi-word lemmas are joined by `_`."""
    import gzip
    raw = (WORDNET / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != WORDNET_MANIFEST_SHA:
        raise PackError("the vendored WordNet manifest moved")
    man = json.loads(raw)
    out = set()
    for pos, name in sorted(man["lemma_files"].items()):
        data = (WORDNET / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != man["files"][name]["sha256"]:
            raise PackError(f"the vendored WordNet file {name} differs from its manifest sha256")
        out |= {ln for ln in gzip.decompress(data).decode("utf-8").split("\n") if ln}
    return frozenset(out)


def ordinary_word(spelling: str, lemmas: frozenset) -> bool:
    """F7.2: the spelling's words, case-folded and joined by `_`, form a WordNet 3.0 lemma."""
    return "_".join(w.casefold() for w in unicodedata.normalize("NFC", spelling).split()) in lemmas
#: The en name particles (F11a item 2): moved whole from core, read from their content file.
NAME_PARTICLES_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "en-name-particles.yaml"
NAME_CONNECTIVES_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "en-name-connectives.yaml"
#: Two closed en word classes, language facts; each value cited in its source file.
INTERROGATIVES_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "en-interrogatives.yaml"
FUNCTION_VERBS_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "en-function-verbs.yaml"
#: values equal core's literals.
SEAT_GRAMMAR_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "en-seat-grammar.yaml"
SEAT_GRAMMAR_SECTIONS = ("semantics", "word_classes", "morphology")
HON_CUE_REASON = "company cue word: a word is in one block only"
HON_PARTICLE_REASON = "name particle: a word is in one block only"
HON_KINDS = ("title", "suffix")
R5_REASON = "company word, not a legal form; carried in company_cue_words (ADR-110 decision 5)"
ADR = "FLEET-ADR-110 (global and per-language linguistic packs; one sourced legal-form list)"


#: The en 6.6.1 base is carried byte-for-byte except these named edits (each is also listed in the build log and in
#: the pack's identity.provenance).
EN_EDITS = [
    "vocabulary.corporate_suffixes and vocabulary.corporate_legal_suffixes retired (ADR-110); vocabulary.legal_forms "
    "(consolidated by global) and vocabulary.company_cue_words added",
    "word_classes.indefinite_determiners: the literal YAML boolean `false` is the word `no`, written quoted (BUG-923)",
    "vocabulary.brand_symbols: the ASCII spellings (R), (TM) and (SM) join the four glyphs (CTO ruling G5)",
    "word_classes.anaphora_tokens: the English personal, possessive and reflexive pronouns, moved whole from "
    "references/contracts/self-reference-shape.yaml `pronouns` (v2 rule 3; CTO ruling G6)",
    "morphology.proper_noun_patterns, all_capitals_patterns, non_terminal_period_patterns, name_token_patterns: the "
    "written-form pattern blocks, from references/common/linguistic/sources/en-written-form-patterns.yaml (CEO ruling "
    "F1; CTO F5, F12 c07/c08)",
    "vocabulary.honorifics: the same 50 values as records {form, kind: title | suffix, source}, consolidated by "
    "global (CEO F11; CTO F11a); a value is a suffix when its key is a Faker en suffixes* key",
    "word_classes.name_particles: the 17 surname particles, moved whole from kgspin-core signature_blocks.py:107-110 "
    "@ c16a4ad5a via references/common/linguistic/sources/en-name-particles.yaml (CTO F11a item 2)",
    "word_classes.name_connectives: the words that may join the tokens of one name (of, and, for, the), moved from "
    "kgspin-core spine_bindings.py:1758,1762,1765 @ c16a4ad5a via references/common/linguistic/sources/"
    "en-name-connectives.yaml (CTO F12 item 1; c04)",
    "word_classes.interrogatives and word_classes.function_verbs (named by c52): two closed word classes (language facts), from the "
    "standard closed class, each value cited, via references/common/linguistic/sources/en-interrogatives.yaml "
    "and en-function-verbs.yaml (CTO-20261114-c48, c52)",
    "semantics.dependency_roles, semantics.clause_punctuation, semantics.word_order and "
    "word_classes.possessive_clitics: the parser and language facts kgspin-core's seat code hard-codes, values equal "
    "to its literals at 99ba3e4f7, each cited, via references/common/linguistic/sources/en-seat-grammar.yaml "
    "(CTO-20261118-b1, CEO \"A\")",
    "semantics.dependency_roles gains the groups core's seat readers read (auxiliary_passive ... name_part, determiner, "
    "and the part-of-speech *_tags groups), semantics.clause_punctuation gains clause_cut, appositive_delimiter and "
    "clause_insertion, and morphology.past_participle is added; values equal core's literals at 99ba3e4f7, each cited "
    "in en-seat-grammar.yaml (CTO-20261118-b3)",
    "morphology.relative_pronoun: the feature that marks a relative pronoun (PronType: Rel), equal to core's literals at "
    "99ba3e4f7, cited in en-seat-grammar.yaml (CTO-20261118-b5)",
]
PATTERN_SOURCE = ROOT / "references" / "common" / "linguistic" / "sources" / "en-written-form-patterns.yaml"


def pattern_blocks() -> dict:
    """The written-form pattern blocks, read whole from their content file and checked (scripts/v63/patterns.py)."""
    from . import patterns
    doc = yaml.safe_load(PATTERN_SOURCE.read_text(encoding="utf-8"))
    out = {}
    for name, body in (doc.get("blocks") or {}).items():
        bad = patterns.problems(name, body)
        if bad:
            raise PackError("; ".join(bad))
        out[name] = {"description": body["description"],
                     "consumers": ["kgspin-core surface.patterns.matches (read whole)", "blueprint lints (pack source)"],
                     "scope": "language_pack_only",
                     "entries": [{k: e[k] for k in patterns.FIELDS} for e in body["entries"]],
                     "provenance": f"{doc['source']}; references/common/linguistic/sources/{PATTERN_SOURCE.name}"}
    return out
BRAND_ASCII = ["(R)", "(TM)", "(SM)"]
SELF_REF_CONTRACT = ROOT / "references" / "contracts" / "self-reference-shape.yaml"


def _one(text: str, old: str, new: str, what: str) -> str:
    if text.count(old) != 1:
        raise PackError(f"en base edit `{what}`: expected one occurrence, found {text.count(old)}")
    return text.replace(old, new, 1)


def _span_edit(text: str, section: str, block: str, old: str, new: str) -> str:
    s, e = _block_spans(text, section)[block]
    return text[:s] + _one(text[s:e], old, new, f"{section}.{block}") + text[e:]


def contract_pronouns() -> list[str]:
    doc = yaml.safe_load(SELF_REF_CONTRACT.read_text(encoding="utf-8"))
    vals = [str(v) for v in doc["closed_classes"]["pronouns"]["values"]]
    if not vals:
        raise PackError("self-reference-shape.yaml closed_classes.pronouns.values is empty")
    return vals


def read_cue_words() -> list[str]:
    """The company cue words, read whole from their content file; each must come from en 6.6.1's retired block."""
    doc = yaml.safe_load(CUE_SOURCE.read_text(encoding="utf-8"))
    words = [str(w) for w in doc.get("values") or []]
    retired = set(yaml.load(EN_BASE.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["vocabulary"]
                  ["corporate_legal_suffixes"]["values"])
    stray = [w for w in words if w not in retired]
    if not words or stray:
        raise PackError(f"company-cue-words.yaml: values must be non-empty and come from en 6.6.1 "
                        f"corporate_legal_suffixes (not there: {stray})")
    return words


class PackError(Exception):
    pass


def read_ceo_disables() -> dict[str, dict]:
    """The recorded CEO disables, by key (core's form_key). Each entry names its block (corporate_legal_forms only),
    a non-empty reason and ledger id; a key may appear once."""
    doc = yaml.safe_load(CEO_DISABLES_SOURCE.read_text(encoding="utf-8")) or {}
    out = {}
    for e in doc.get("entries") or []:
        key = str(e.get("key") or "")
        if not key or key != norm_key(key):
            raise PackError(f"ceo-disables.yaml: key {key!r} is not a normalised key")
        if e.get("block") != "corporate_legal_forms":
            raise PackError(f"ceo-disables.yaml: {key}: block must be corporate_legal_forms, not {e.get('block')!r}")
        if not str(e.get("reason") or "").strip() or not str(e.get("ledger") or "").strip():
            raise PackError(f"ceo-disables.yaml: {key}: reason and ledger must be non-empty")
        if key in out:
            raise PackError(f"ceo-disables.yaml: {key} appears twice")
        out[key] = e
    return out


def read_name_connectives() -> list[str]:
    doc = yaml.safe_load(NAME_CONNECTIVES_SOURCE.read_text(encoding="utf-8"))
    raw = doc.get("values") or []
    if not raw or any(not isinstance(v, str) or not v.strip() for v in raw):
        raise PackError("en-name-connectives.yaml: values must be a non-empty list of strings")
    return [str(v) for v in raw]


def read_cited_word_class(path: Path) -> list[str]:
    """A closed word class read whole from its source file: `values` a non-empty list of distinct strings, and every
    value cited in `citations` (value -> source), no citation for a value that is not there."""
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw = doc.get("values") or []
    cites = doc.get("citations") or {}
    if not raw or any(not isinstance(v, str) or not v.strip() for v in raw) or len(set(raw)) != len(raw):
        raise PackError(f"{path.name}: values must be a non-empty list of distinct strings")
    if set(cites) != set(raw) or any(not str(c).strip() for c in cites.values()):
        raise PackError(f"{path.name}: every value needs one non-empty citation, and only values are cited "
                        f"(uncited: {sorted(set(raw) - set(cites))}; stray: {sorted(set(cites) - set(raw))})")
    return [str(v) for v in raw]


def read_seat_grammar() -> dict[str, dict[str, dict]]:
    """The seat-grammar blocks, read whole from their content file, by section. Each block: a `section` of
    SEAT_GRAMMAR_SECTIONS, a non-empty `description`, `values` a non-empty list of distinct strings or a map
    CLASS -> such a list, and every value (flat) or class (classed) cited in `cites`, nothing else cited."""
    doc = yaml.safe_load(SEAT_GRAMMAR_SOURCE.read_text(encoding="utf-8"))
    out: dict[str, dict[str, dict]] = {s: {} for s in SEAT_GRAMMAR_SECTIONS}

    def strings(where: str, lst) -> list[str]:
        if not isinstance(lst, list) or not lst or any(not isinstance(v, str) or v == "" for v in lst) \
                or len(set(lst)) != len(lst):
            raise PackError(f"{SEAT_GRAMMAR_SOURCE.name}: {where} must be a non-empty list of distinct strings")
        return list(lst)

    for name, body in (doc.get("blocks") or {}).items():
        sec = body.get("section")
        if sec not in SEAT_GRAMMAR_SECTIONS:
            raise PackError(f"{SEAT_GRAMMAR_SOURCE.name}: {name}: section must be one of {SEAT_GRAMMAR_SECTIONS}")
        if not str(body.get("description") or "").strip():
            raise PackError(f"{SEAT_GRAMMAR_SOURCE.name}: {name}: description must be non-empty")
        vals = body.get("values")
        if isinstance(vals, dict):
            values = {str(c): strings(f"{name}.values.{c}", lst) for c, lst in vals.items()}
        else:
            values = strings(f"{name}.values", vals)
        cites = body.get("cites") or {}
        keys = list(values) if isinstance(values, dict) else values
        if set(cites) != set(keys) or any(not str(c).strip() for c in cites.values()):
            raise PackError(f"{SEAT_GRAMMAR_SOURCE.name}: {name}: every {'class' if isinstance(values, dict) else 'value'}"
                            f" needs one non-empty citation (uncited: {sorted(set(keys) - set(cites))}; stray: "
                            f"{sorted(set(cites) - set(keys))})")
        if any(name in blocks for blocks in out.values()):
            raise PackError(f"{SEAT_GRAMMAR_SOURCE.name}: {name} appears twice")
        consumers = body.get("consumers")
        if not isinstance(consumers, list) or not consumers or any(not str(c).strip() for c in consumers):
            raise PackError(f"{SEAT_GRAMMAR_SOURCE.name}: {name}: consumers must be a non-empty list of strings")
        out[sec][name] = {
            "description": " ".join(str(body["description"]).split()),
            "consumers": [str(c) for c in consumers],
            "values": values,
            "provenance": f"{' '.join(str(doc['design']).split())}; each "
                          f"{'class' if isinstance(values, dict) else 'value'} cited in "
                          f"references/common/linguistic/sources/{SEAT_GRAMMAR_SOURCE.name}."}
    return out


def read_name_particles() -> list[str]:
    doc = yaml.safe_load(NAME_PARTICLES_SOURCE.read_text(encoding="utf-8"))
    vals = [str(v) for v in doc.get("values") or []]
    if not vals or any(not isinstance(v, str) for v in doc.get("values")):
        raise PackError("en-name-particles.yaml: values must be a non-empty list of strings")
    return vals


def honorific_entries() -> dict[str, list[dict]]:
    """lang -> honorific records {form, kind, source} (CEO F11; CTO F11a). en: today's 50 values, in order, each a
    `suffix` when its key is the key of a Faker `en` suffixes* value, else a `title`; other languages: Faker."""
    from . import faker_titles
    try:
        faker = faker_titles.by_language()
    except faker_titles.FakerSourceError as exc:
        raise PackError(str(exc)) from exc
    en_suffix_keys = {norm_key(e["form"]) for e in faker.pop("en", []) if e["kind"] == "suffix"}
    base = yaml.load(EN_BASE.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["vocabulary"]["honorifics"]["values"]
    out = {"en": [{"form": nfc(v), "kind": "suffix" if norm_key(v) in en_suffix_keys else "title",
                   "source": LEGACY_SOURCE} for v in base]}
    for lang, entries in faker.items():
        out[lang] = [{"form": nfc(e["form"]), "kind": e["kind"], "source": e["source"]} for e in entries]
    return out


def honorifics_block(lang: str, entries: list) -> dict:
    from . import faker_titles
    src = (f"{LEGACY_SOURCE} vocabulary.honorifics (English as today; kind from {faker_titles.FAKER_SOURCE} en)"
           if lang == "en" else
           f"{faker_titles.FAKER_SOURCE} person locale files (MIT; references/common/linguistic/sources/faker-40.36.0/)"
           if entries else f"none found in {faker_titles.FAKER_SOURCE} (no person locale for `{lang}`)")
    return {"description": f"Person titles (written before a name) and suffixes (post-nominal: generational or a "
                           f"degree) of language `{lang}`. Data only; policy lives in the global pack.",
            "consolidated_by": "global",
            "consumers": ["global-linguistic honorifics (consolidation)"],
            "source": src,
            "entries": list(entries)}


def norm_key(form: str) -> str:
    """The legal-form key: kgspin-core `surface.legal_forms.form_key`, written the same way (NFC, casefold, then the
    letters and digits). Core's function is the one of record; a test pins the two together on every spelling."""
    return "".join(c for c in unicodedata.normalize("NFC", str(form)).casefold() if c.isalnum())


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s.strip())


def split_forms(cell: str) -> list[str]:
    return [nfc(x) for x in (cell or "").split(";") if x.strip()]


def dump(doc: dict) -> str:
    return yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=120, default_flow_style=False)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- inputs

def read_elf():
    raw = ELF.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ELF_SHA:
        raise PackError("the vendored ELF CSV moved")
    rows = []
    for r in csv.DictReader(raw.decode("utf-8-sig").splitlines()):
        if r["ELF Status ACTV/INAC"] != "ACTV" or not r["Language Code (ISO 639-1)"].strip():
            continue  # inactive rows are excluded by source status; 8888/9999 (no language) are skipped placeholders
        local = split_forms(r["Abbreviations Local language"])
        translit = [f for f in split_forms(r["Abbreviations transliterated"]) if f not in local]
        sub = r["Country sub-division code (ISO 3166-2)"].strip() or None
        name = nfc(r["Entity Legal Form name Local name"])
        spelled = [{"form": name, "kind": "name"}] if name and name not in local and name not in translit else []
        rows.append({"lang": r["Language Code (ISO 639-1)"].strip(), "elf_code": r["ELF Code"].strip(),
                     "country": r["Country Code (ISO 3166-1)"].strip(), "subdivision": sub,
                     "jurisdiction": sub or r["Country Code (ISO 3166-1)"].strip(),
                     "name": nfc(r["Entity Legal Form name Local name"]) or None,
                     "name_transliterated": nfc(r["Entity Legal Form name Transliterated name (per ISO 01-140-10)"]) or None,
                     "forms": ([{"form": f, "kind": "local"} for f in local]
                               + [{"form": f, "kind": "transliterated"} for f in translit] + spelled),
                     "source": [ELF_SOURCE]})
    return rows


def read_supplement():
    """The tagged supplement, whole (CTO L4): its sources and jurisdictions, and its candidate spellings."""
    sources = yaml.safe_load((CUR / "supplement-sources.yaml").read_text(encoding="utf-8"))
    supp = []
    for line in (CUR / "lists" / "supplement-candidates.tsv").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            form, lang, note = line.split("\t")
            supp.append((nfc(form), lang))
    return sources, supp


def en_legacy_tokens():
    v = yaml.load(EN_BASE.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["vocabulary"]
    return [nfc(t) for b in RETIRED for t in v[b]["values"]]


# ---------------------------------------------------------------- language packs

def language_entries(elf_rows, sources, supp, cue_words):
    """lang -> sorted entries. Supplements, and legacy spellings with no ELF/supplement home, become supplement
    entries so that the global union is recomputable from the language packs alone."""
    by_lang = defaultdict(list)
    for r in elf_rows:
        by_lang[r["lang"]].append({k: r[k] for k in ("elf_code", "country", "subdivision", "jurisdiction", "name",
                                                       "name_transliterated", "forms", "source")})
    juris = sources.get("jurisdictions") or {}
    # The sources file is keyed by the v1 key spelling; it is read by the legal-form key (E1), so a source lookup
    # never depends on how the file spells its keys.
    src = {norm_key(k): v for k, v in (sources.get("supplements") or {}).items()}
    present = {norm_key(f["form"]) for es in by_lang.values() for e in es for f in e["forms"]}
    cue = {norm_key(w) for w in cue_words}

    def supplement(form, lang, source):
        j = juris.get(form) or []
        by_lang[lang].append({"elf_code": None, "country": j[0] if len(j) == 1 else None, "subdivision": None,
                              "jurisdiction": ",".join(j) if j else None, "name": None, "name_transliterated": None,
                              "forms": [{"form": form, "kind": "supplement"}], "source": source})
        present.add(norm_key(form))

    spelling_src = sources.get("spelling_sources") or {}
    legacy_spellings = set(en_legacy_tokens())
    for form, lang in supp:
        if norm_key(form) in present:
            continue  # ELF (or an earlier supplement) already carries this spelling under the key (E1: a duplicate)
        k = norm_key(form)
        if k in src:
            s = list(src[k]["source"])
        elif form in spelling_src:
            s = list(spelling_src[form])
        elif form.rstrip(".") in legacy_spellings or form in legacy_spellings:
            s = [LEGACY_SOURCE]
        else:
            raise PackError(f"supplement spelling {form!r} has no source (supplement-sources.yaml)")
        supplement(form, lang, s)
    for t in en_legacy_tokens():
        if norm_key(t) in cue or norm_key(t) in present:
            continue
        supplement(t, "en", [LEGACY_SOURCE])
    for lang in by_lang:
        by_lang[lang].sort(key=lambda e: (e["elf_code"] is None, e["elf_code"] or "", e["country"] or "",
                                          e["forms"][0]["form"] if e["forms"] else ""))
    return dict(by_lang)


def legal_forms_block(lang: str, entries: list) -> dict:
    return {"description": f"Legal forms of language `{lang}`: one record per active ELF code (ISO 20275) plus "
                           "sourced supplements. Jurisdictional data only; policy lives in the global pack.",
            "consolidated_by": "global",
            "consumers": ["global-linguistic corporate_legal_forms (consolidation)"],
            "source": f"{ELF_SOURCE} (CC0; references/common/linguistic/sources/) + sourced supplements",
            "entries": entries}


def language_pack(lang: str, entries: list, honorifics: list = ()) -> str:
    doc = {"identity": {"pack_schema_version": SCHEMA, "name": f"{lang}-linguistic", "version": LANG_VERSION,
                        "kind": "language", "language": lang,
                        "description": f"Legal forms of language `{lang}` from ISO 20275 (GLEIF ELF v1.6), and its "
                                       "person titles and suffixes.",
                        "provenance": {"generator": "scripts/v63/legal_form_packs.py",
                                       "sources": [ELF_SOURCE, "the tagged supplement", "faker@40.36.0 (honorifics)"],
                                       "design": ADR}},
           "_status": "CANDIDATE - NOT RATIFIED (ADR-110 Task 4). Lands only through scripts/ratify_pack_block.py "
                      "--pack-release against a CTO signature.",
           "_conforms_to": "linguistic-pack.SCHEMA-v7.0.yaml",
           "vocabulary": {"legal_forms": legal_forms_block(lang, entries),
                          "honorifics": honorifics_block(lang, list(honorifics))}}
    return dump(doc)


# ---------------------------------------------------------------- en 7.0.0 (text surgery on 6.6.1)

def _block_spans(text: str, section: str) -> dict[str, tuple[int, int]]:
    lines = text.splitlines(keepends=True)
    starts, pos, in_sec, sec_end = {}, 0, False, None
    offsets = []
    for ln in lines:
        offsets.append(pos)
        pos += len(ln)
    order = []
    for i, ln in enumerate(lines):
        if re.match(r"^[A-Za-z_]", ln):
            if in_sec:
                sec_end = i
                break
            in_sec = ln.startswith(section + ":")
            continue
        if in_sec:
            m = re.match(r"^  ([a-z_]+):", ln)
            if m:
                order.append((m.group(1), i))
    if sec_end is None:
        sec_end = len(lines)
    spans = {}
    for j, (name, i) in enumerate(order):
        end = order[j + 1][1] if j + 1 < len(order) else sec_end
        spans[name] = (offsets[i], offsets[end] if end < len(lines) else pos)
    spans["__end__"] = (offsets[sec_end] if sec_end < len(lines) else pos,) * 2
    return spans


def en_pack(entries: list, cue_words: list[str], honorifics: list = ()) -> str:
    base = EN_BASE.read_text(encoding="utf-8")
    spans = _block_spans(base, "vocabulary")
    for b in RETIRED + ("honorifics",):
        if b not in spans:
            raise PackError(f"en 6.6.1 has no vocabulary.{b}")
    # the honorifics block is re-written as records (F11), so its 6.6.1 span is cut with the retired two
    cut = sorted((spans[b] for b in RETIRED + ("honorifics",)), reverse=True)
    text = base
    for s, e in cut:
        text = text[:s] + text[e:]
    new_blocks = {"company_cue_words": {
        "description": "Words that make a candidate a COMPANY but are not legal forms (ADR-110 decision 5).",
        "consumers": ["COMPANY typing (typing only: never a strip set, fold or cut; an anchor sourced from this "
                      "list is surface: keep)"],
        "values": list(cue_words),
        "provenance": "MOVED from vocabulary.corporate_legal_suffixes (en-linguistic 6.6.1) by FLEET-ADR-110 "
                      "decision 5."},
        "legal_forms": legal_forms_block("en", entries),
        "honorifics": honorifics_block("en", list(honorifics))}
    blob = "".join("  " + ln if ln.strip() else ln for ln in dump(new_blocks).splitlines(keepends=True))
    end = _block_spans(text, "vocabulary")["__end__"][0]
    text = text[:end] + blob + text[end:]
    text = text.replace("  pack_schema_version: '6.3'\n  name: en-linguistic\n  version: 6.6.1\n",
                        f"  pack_schema_version: '{SCHEMA}'\n  name: en-linguistic\n  version: {EN_VERSION}\n"
                        "  kind: language\n  language: en\n", 1)
    text = text.replace("  description: Universal English vocabularies shared across every domain bundle.\n",
                        "  description: Universal English vocabularies shared across every domain bundle.\n"
                        "  provenance:\n    generator: scripts/v63/legal_form_packs.py\n"
                        "    base: en-linguistic 6.6.1 block-for-block, minus vocabulary.corporate_suffixes and "
                        "vocabulary.corporate_legal_suffixes (retired), plus vocabulary.legal_forms (consolidated by "
                        "global) and vocabulary.company_cue_words\n"
                        f"    design: {ADR}\n", 1)
    # `no` was written bare and loads as boolean false.
    text = _span_edit(text, "word_classes", "indefinite_determiners", "\n    - false\n", "\n    - 'no'\n")
    # G5: ASCII brand marks, after the four glyphs.
    text = _span_edit(text, "vocabulary", "brand_symbols", "\n    - \u2120\n",
                      "\n    - \u2120\n" + "".join(f"    - {t}\n" for t in BRAND_ASCII))
    # G6 / rule 3: anaphora_tokens, at the end of word_classes.
    ana = {"anaphora_tokens": {
        "description": "Words that point without naming: the English personal, possessive and reflexive pronouns.",
        "consumers": ["self-reference contract (`pronouns` class)", "self-reference words (core)"],
        "values": contract_pronouns(),
        "provenance": "MOVED whole from references/contracts/self-reference-shape.yaml closed_classes.pronouns (v2 rule 3)."},
        "name_particles": {
        "description": "Surname particles written inside a personal name (van, de, von, bin ...).",
        "consumers": ["global-linguistic honorifics (one-block rule: a particle is not an honorific; CTO F11a)",
                      "signature-block name lines (core; `_NAME_PARTICLES` is the reader of record until core reads "
                      "this block)"],
        "values": read_name_particles(),
        "provenance": "MOVED whole from kgspin-core src/kgspin_core/execution/signature_blocks.py:107-110 @ c16a4ad5a "
                      "(references/common/linguistic/sources/en-name-particles.yaml)."},
        "name_connectives": {
        "description": "Words that may join the tokens of one name (\"Bank of America\", \"Fund for the Arts\").",
        "consumers": ["proper-noun name run (core held row C5: birth_slugs, the trailing and split connectives; read "
                      "whole)"],
        "values": read_name_connectives(),
        "provenance": "MOVED, words only, from kgspin-core src/kgspin_core/flow/spine_bindings.py:1758,1762,1765 @ "
                      "c16a4ad5a (references/common/linguistic/sources/en-name-connectives.yaml); `&` stays a "
                      "punctuation constant in core (CTO-20261114-c04)."},
        "interrogatives": {
        "description": "The English interrogative (wh-) words that open a question (what, which, who ...).",
        "consumers": ["demo graph-RAG retrieval (stop words; read whole)"],
        "values": read_cited_word_class(INTERROGATIVES_SOURCE),
        "provenance": "Language fact (CTO-20261114-c48): the Penn Treebank "
                      "wh-word tags; each value cited in references/common/linguistic/sources/en-interrogatives.yaml."},
        "function_verbs": {
        "description": "Auxiliary and modal verbs other than the passive BE forms in auxiliaries: do, does, did, "
                       "have, has, had, can, could, may, might, must, shall, should, will, would (CTO-20261114-c52).",
        "consumers": ["demo graph-RAG retrieval (stop words; read whole)"],
        "values": read_cited_word_class(FUNCTION_VERBS_SOURCE),
        "provenance": "Language fact (CTO-20261114-c48): the standard closed "
                      "class (Huddleston & Pullum 2002, ch. 3; Penn Treebank MD); each value cited in "
                      "references/common/linguistic/sources/en-function-verbs.yaml."}}
    seat = read_seat_grammar()
    ana.update(seat["word_classes"])
    blob = "".join("  " + ln if ln.strip() else ln for ln in dump(ana).splitlines(keepends=True))
    end = _block_spans(text, "word_classes")["__end__"][0]
    text = text[:end] + blob + text[end:]
    # the seat-grammar blocks, at the end of semantics.
    blob = "".join("  " + ln if ln.strip() else ln for ln in dump(seat["semantics"]).splitlines(keepends=True))
    end = _block_spans(text, "semantics")["__end__"][0]
    text = text[:end] + blob + text[end:]
    # F1: the written-form pattern blocks, at the end of morphology.
    blob = "".join("  " + ln if ln.strip() else ln
                   for ln in dump({**pattern_blocks(), **seat["morphology"]}).splitlines(keepends=True))
    end = _block_spans(text, "morphology")["__end__"][0]
    text = text[:end] + blob + text[end:]
    text = _one(text, f"    design: {ADR}\n",
                f"    design: {ADR}\n    edits:\n" + "".join(f"    - {json.dumps(x, ensure_ascii=False)}\n"
                                                         for x in EN_EDITS), "provenance edits")
    head_end = text.index("\nvocabulary:")
    head = re.sub(r"(?ms)^_status:.*?(?=^_conforms_to:)",
                  "_status: CANDIDATE - NOT RATIFIED (ADR-110 Task 4). Lands only through scripts/ratify_pack_block.py "
                  "--pack-release against a CTO signature.\n", text[:head_end + 1])
    head = re.sub(r"(?m)^_conforms_to:.*$", "_conforms_to: linguistic-pack.SCHEMA-v7.0.yaml", head)
    return head + text[head_end + 1:]


# ---------------------------------------------------------------- global 1.0.0

def consolidate(lang_entries: dict) -> dict[str, dict]:
    """key -> merged tags, recomputed from the language packs' legal_forms (the compile's refusal-5 recomputation
    uses exactly this function on the pinned imports)."""
    out: dict[str, dict] = {}
    for lang in sorted(lang_entries):
        for e in lang_entries[lang]:
            for f in e["forms"]:
                k = norm_key(f["form"])
                m = out.setdefault(k, {"spellings": defaultdict(int), "elf_codes": set(), "languages": set(),
                                       "jurisdictions": set(), "source": set(), "kinds": set()})
                m["kinds"].add(f["kind"])
                m["spellings"][f["form"]] += 1 if e["elf_code"] else 0
                m["spellings"].setdefault(f["form"], 0)
                if e["elf_code"]:
                    m["elf_codes"].add(e["elf_code"])
                m["languages"].add(lang)
                for j in (e["jurisdiction"] or "").split(","):
                    if j:
                        m["jurisdictions"].add(j)
                m["source"].update(e["source"])
    return out


def consolidate_honorifics(lang_hon: dict) -> dict[tuple[str, str], dict]:
    """(key, kind) -> merged spellings, languages and sources, recomputed from the language packs' honorifics (the
    compile's recomputation check uses exactly this function on the pinned imports)."""
    out: dict[tuple[str, str], dict] = {}
    for lang in sorted(lang_hon):
        for e in lang_hon[lang]:
            k = (norm_key(e["form"]), e["kind"])
            m = out.setdefault(k, {"spellings": defaultdict(int), "languages": set(), "source": set()})
            m["spellings"][e["form"]] += 1
            m["languages"].add(lang)
            m["source"].add(e["source"].split(":")[0] if e["source"].startswith("faker@") else e["source"])
    return out


def honorific_reason(key: str, cue: set, fwords: set, particles: set):
    return (EMPTY_KEY_REASON if not key else SINGLE_CHARACTER_REASON if len(key) == 1
            else HON_CUE_REASON if key in cue else FUNCTION_WORD_REASON if key in fwords
            else HON_PARTICLE_REASON if key in particles else None)


def global_honorifics(lang_hon: dict, cue_words, function_words, particles) -> tuple[list[dict], list[dict]]:
    cons = consolidate_honorifics(lang_hon)
    cue = {norm_key(w) for w in cue_words}
    fwords = {norm_key(w) for w in function_words}
    parts = {norm_key(w) for w in particles}
    entries, disabled = [], []
    for (key, kind) in sorted(cons, key=lambda kk: (canonical(cons[kk]["spellings"]), HON_KINDS.index(kk[1]))):
        m = cons[(key, kind)]
        form = canonical(m["spellings"])
        reason = honorific_reason(key, cue, fwords, parts)
        e = {"key": key, "kind": kind, "form": form, "aliases": sorted(s for s in m["spellings"] if s != form),
             "enabled": reason is None}
        if reason:
            e["disabled_reason"] = reason
            disabled.append({"key": key, "kind": kind, "form": form, "reason": reason,
                             "languages": sorted(m["languages"])})
        e.update({"languages": sorted(m["languages"]), "source": sorted(m["source"]), "source_kind": "published"})
        entries.append(e)
    return entries, disabled


def en_name_particles(en_text: str) -> list[str]:
    return list(yaml.load(en_text, Loader=yaml.BaseLoader)["word_classes"]["name_particles"]["values"])


def canonical(spellings: dict[str, int]) -> str:
    """The most frequent ELF spelling among those with an uppercase letter (all spellings when none has one); ties
    prefer a final period, then codepoint order."""
    upper = [s for s in spellings if any(c.isupper() for c in s)] or list(spellings)
    return sorted(upper, key=lambda s: (-spellings[s], not s.endswith("."), s))[0]


def en_function_words(en_text: str) -> list[str]:
    """`word_classes.function_words.values` of the generated en pack (the one block of record for those words)."""
    return list(yaml.load(en_text, Loader=yaml.BaseLoader)["word_classes"]["function_words"]["values"])


def global_pack(lang_entries: dict, lang_versions: dict, cue_words: list[str],
                lemmas: frozenset = frozenset(),
                function_words: list[str] = (), lang_hon: dict | None = None,
                particles: list[str] = (), ceo_disables: dict | None = None) -> tuple[str, list[dict]]:
    """The consolidated list. Every key is enabled except R5 (its key is a company cue word or, F7a.6, an en function
    word), an empty key, a single-character key, F7 and a recorded CEO disable (`ceo-disables.yaml`). Returns the pack text and the disabled entries (for the build
    log)."""
    cons = consolidate(lang_entries)
    cue = {norm_key(w) for w in cue_words}
    fwords = {norm_key(w) for w in function_words}
    ceo = dict(ceo_disables or {})
    missing = sorted(set(ceo) - set(cons))
    if missing:
        raise PackError(f"ceo-disables.yaml names key(s) not in corporate_legal_forms: {missing}")
    entries, disabled = [], []
    for key in sorted(cons, key=lambda k: canonical(cons[k]["spellings"])):
        m = cons[key]
        form = canonical(m["spellings"])
        aliases = sorted(s for s in m["spellings"] if s != form)
        # F7: an entry made ONLY of ISO full local names (kind `name`) whose spelling is an
        # English WordNet lemma is ambiguous in running text: kept, disabled. One test, no survivor list; the
        # abbreviations are not re-tested (E1).
        ordinary = m["kinds"] == {"name"} and any(ordinary_word(s, lemmas) for s in m["spellings"])
        reason = (EMPTY_KEY_REASON if not key else SINGLE_CHARACTER_REASON if len(key) == 1
                  else R5_REASON if key in cue else FUNCTION_WORD_REASON if key in fwords
                  else ORDINARY_WORD_REASON if ordinary else None)
        if key in ceo:
            if reason is not None:
                raise PackError(f"ceo-disables.yaml: {key} is already disabled ({reason}); the entry is redundant")
            rec = ceo[key]
            for fld, have in (("form", form), ("elf_codes", sorted(m["elf_codes"]))):
                if fld in rec and (sorted(rec[fld]) if fld == "elf_codes" else rec[fld]) != have:
                    raise PackError(f"ceo-disables.yaml: {key}: recorded {fld} {rec[fld]!r} differs from the "
                                    f"source's {have!r}")
            reason = str(rec["reason"])
        enabled = reason is None
        src = sorted(m["source"])
        kinds = {"corpus-observed" if s.startswith("corpus-observed:") else "published" for s in src}
        e = {"key": key, "form": form, "aliases": aliases, "enabled": enabled}
        if not enabled:
            e["disabled_reason"] = reason
            disabled.append({"key": key, "form": form, "reason": reason})
        e.update({"elf_codes": sorted(m["elf_codes"]), "languages": sorted(m["languages"]),
                  "jurisdictions": sorted(m["jurisdictions"]), "source": src,
                  "source_kind": "corpus-observed" if kinds == {"corpus-observed"} else "published"})
        entries.append(e)
    keys = [e["key"] for e in entries]
    if len(keys) != len(set(keys)):
        raise PackError("two entries share a normalised key")
    hon_entries, hon_disabled = global_honorifics(lang_hon or {}, cue_words, function_words, particles)
    disabled.extend({**d, "block": "honorifics"} for d in hon_disabled)
    doc = {"identity": {"pack_schema_version": SCHEMA, "name": "global-linguistic", "version": GLOBAL_VERSION,
                        "kind": "global",
                        "description": "Language-independent consolidation: one legal-form list with one matching "
                                       "decision per normalised form (FLEET-ADR-110).",
                        "provenance": {"generator": "scripts/v63/legal_form_packs.py",
                                       "sources": ["the imported language packs' legal_forms blocks",
                                                   "the company cue words (R5: a word is in one block only)",
                                                   "linguistic/en word_classes.function_words (R5, F7a.6)",
                                                   "the imported language packs' honorifics blocks (CEO F11)",
                                                   "linguistic/en word_classes.name_particles (F11a)",
                                                   "references/common/linguistic/sources/ceo-disables.yaml (recorded "
                                                   "CEO disables, by key; CTO-20261114-c45)"],
                                       "design": ADR}},
           "_status": "CANDIDATE - NOT RATIFIED (ADR-110 Task 4). Lands only through scripts/ratify_pack_block.py "
                      "--pack-release against a CTO signature.",
           "_conforms_to": "linguistic-pack.SCHEMA-v7.0.yaml",
           "imports": ([{"pack": f"linguistic/{lang}@{lang_versions[lang]}", "block": "legal_forms"}
                        for lang in sorted(lang_versions)]
                       + [{"pack": f"linguistic/{lang}@{lang_versions[lang]}", "block": "honorifics"}
                          for lang in sorted(lang_versions)]),
           "vocabulary": {"corporate_legal_forms": {
               "description": "One record per legal-form key (NFC, casefolded, letters and digits only; CEO E1), "
                              "consolidated from the imported legal_forms blocks. Every record is enabled except "
                              "one whose key is a company cue word or an en function word (R5), an empty or one-character key, "
                              "an all-names ordinary word (F7), and a key recorded in ceo-disables.yaml (each with "
                              "its CEO reason and ledger id). "
                              "Disabled records are the audit record; the compile inlines enabled records only.",
               "attributes": {"position": "end_of_name"},
               "consumers": ["COMPANY trailing anchor (end of name)", "signature-block reader",
                             "identity strip sets (legal forms only; never company_cue_words)"],
               "source": "consolidated from the imported legal_forms blocks (ISO 20275 whole + the tagged "
                         "supplement)",
               # F8: the pinned third-party lists this block is built from (name, version, sha256, file).
               "pinned_sources": [
                   {"name": "gleif-elf-code-list", "version": "1.6", "sha256": ELF_SHA,
                    "file": str(ELF.relative_to(ROOT))},
                   {"name": "wordnet", "version": "3.0",
                    "sha256": hashlib.sha256((WORDNET / "manifest.json").read_bytes()).hexdigest(),
                    "file": str((WORDNET / "manifest.json").relative_to(ROOT)),
                    "use": "F7: an all-names entry whose spelling is a lemma is disabled"}],
               "entries": entries},
               "honorifics": {
                   "description": "One record per honorific (key, kind), consolidated from the imported honorifics "
                                  "blocks (CEO F11). kind `title` is written before a name, `suffix` after it "
                                  "(post-nominal). Every record is enabled except an empty or one-character key and a "
                                  "key that is a company cue word, an en function word or an en name particle (a word "
                                  "is in one block only; CTO F11a). The compile inlines the enabled forms and aliases "
                                  "as one flat list of strings, and expands `honorifics/titles` and "
                                  "`honorifics/suffixes` per kind.",
                   "consumers": ["PERSON anchors (titles leading, suffixes trailing; surface strip)",
                                 "honorific-adjacency capture; tokenization (core reads the flat list)"],
                   "source": "consolidated from the imported honorifics blocks (en-linguistic 6.6.1 for English, "
                             "Faker 40.36.0 for the other languages)",
                   "pinned_sources": [_faker_pinned()],
                   "entries": hon_entries}}}
    return dump(doc), disabled


def _faker_pinned() -> dict:
    from . import faker_titles
    return {"name": "faker", "version": "40.36.0",
            "sha256": hashlib.sha256((faker_titles.FAKER / "manifest.json").read_bytes()).hexdigest(),
            "file": str((faker_titles.FAKER / "manifest.json").relative_to(ROOT)),
            "use": "honorifics of every language but en (titles from prefixes*, suffixes from suffixes*; MIT; not an "
                   "authority, N4)"}


# ---------------------------------------------------------------- driver

def build() -> tuple[dict[str, str], list[dict]]:
    elf_rows = read_elf()
    sources, supp = read_supplement()
    cue_words = read_cue_words()
    langs = language_entries(elf_rows, sources, supp, cue_words)
    hon = honorific_entries()
    stray = sorted(set(hon) - set(langs))
    if stray:
        raise PackError(f"honorifics for language(s) with no pack: {stray}")
    hon = {lang: hon.get(lang, []) for lang in langs}
    files = {}
    versions = {}
    for lang in sorted(langs):
        if lang == "en":
            files[f"en-linguistic-v{EN_VERSION}.yaml"] = en_pack(langs[lang], cue_words, hon[lang])
            versions[lang] = EN_VERSION
        else:
            files[f"{lang}-linguistic-v{LANG_VERSION}.yaml"] = language_pack(lang, langs[lang], hon[lang])
            versions[lang] = LANG_VERSION
    en_text = files[f"en-linguistic-v{EN_VERSION}.yaml"]
    text, disabled = global_pack(langs, versions, cue_words, wordnet_lemmas(), en_function_words(en_text),
                                 lang_hon=hon, particles=en_name_particles(en_text),
                                 ceo_disables=read_ceo_disables())
    files[f"global-linguistic-v{GLOBAL_VERSION}.yaml"] = text
    return files, disabled


def build_log(files: dict[str, str], disabled: list[dict]) -> str:
    L = ["# ADR-110 pack build log (generated by `scripts/v63/legal_form_packs.py`; do not edit)", "",
         "Candidates under `references/common/linguistic/candidates/`, UNRATIFIED. Each lands only through "
         "`scripts/ratify_pack_block.py --pack-release` against a CTO signature naming these sha256 values.", "",
         "`corporate_legal_forms`: one key per entry, ignoring case and punctuation (CEO E1). Every entry is enabled "
         "except those below (R5 incl. en function words (F7a.6), the empty-key and single-character rules, F7, the "
         "recorded CEO disables of `sources/ceo-disables.yaml`; CTO L4, F2, c45).", "",
         "| file | sha256 |", "|---|---|"]
    L += [f"| `{n}` | `{sha(t)}` |" for n, t in sorted(files.items())]
    legal = [d for d in disabled if d.get("block") != "honorifics"]
    hon = [d for d in disabled if d.get("block") == "honorifics"]
    L += ["", f"## Disabled entries ({len(legal)})", "", "| key | form | reason |", "|---|---|---|"]
    L += [f"| `{d['key']}` | {d['form']} | {d['reason']} |" for d in legal]
    L += ["", f"## Disabled honorifics ({len(hon)}; the one-block rule and the key rules, CEO F11 / CTO F11a)", "",
          "| key | kind | form | reason (languages) |", "|---|---|---|---|"]
    for d in hon:
        cells = ["`" + d["key"] + "`", d["kind"], d["form"], d["reason"] + " (" + ", ".join(d["languages"]) + ")"]
        L.append("| " + " | ".join(cells) + " |")
    L += ["", "## Named edits to the en 6.6.1 base", ""] + [f"- {x}" for x in EN_EDITS]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--log", type=Path, default=LOG)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        files, disabled = build()
    except PackError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    log = build_log(files, disabled)
    if a.check:
        bad = [n for n, t in files.items() if not (a.out / n).exists() or (a.out / n).read_text(encoding="utf-8") != t]
        bad += [n.name for n in a.out.glob("*-linguistic-v*.yaml") if n.name not in files]
        if not a.log.exists() or a.log.read_text(encoding="utf-8") != log:
            bad.append(str(a.log.name))
        print("candidates current" if not bad else f"STALE: {bad}")
        return 0 if not bad else 1
    a.out.mkdir(parents=True, exist_ok=True)
    for n, t in files.items():
        (a.out / n).write_text(t, encoding="utf-8")
    a.log.write_text(log, encoding="utf-8")
    print(f"wrote {len(files)} packs to {a.out}; disabled {len(disabled)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
