"""Schema v6.3.55's in-document name matching: which spellings of a type's names are one entity inside one document.

  ontology.<SPACY_TYPE>.<TYPE>.document_name_matching            a record; ABSENT = nothing merges
      key_steps    list from the schema's enum, each once; [] merges nothing          (required)
      min_matched_tokens, min_full_words   whole numbers                  (exactly where `ordered_tokens` is listed)
      naming       enum longest_form | first_mention | most_frequent | fullest_tokens   (exactly where a step is listed)
  ontology.<SPACY_TYPE>.<TYPE>.document_name_matching_by_genre   map <GENRE_ID> -> a whole record, replacing the base

ONE READER FOR BOTH GATES: `Conformance` (validate) and `compile` (compile) ask `problems()`. Refused, each with a
structured key: `record`, `step`, `order`, `minimum`, `naming`, `vocabulary`, `genre_unknown`. kgspin-core refuses the same records
at load (`kgspin_core.flow.document_names.parse_record`); a test holds the two to each other.
"""

from __future__ import annotations

from pathlib import Path

from . import embedded_master as embedded_master_mod

SLOT = "document_name_matching"
GENRE_SLOT = "document_name_matching_by_genre"
SLOTS = (SLOT, GENRE_SLOT)

#: The steps that read a name's spelling, then the passes that compare it with an entity's slots, then the steps that read
#: where the document writes it.
SPELLING_STEPS = ("strip_article", "strip_titles", "strip_legal_suffix", "fold_accents", "fold_case", "split_initials")
TOKEN_STEPS = ("ordered_tokens", "lone_token")
DOCUMENT_STEPS = ("defined_term", "cut_form")
KEY_STEPS = SPELLING_STEPS + TOKEN_STEPS + DOCUMENT_STEPS
NAMING = ("longest_form", "first_mention", "most_frequent", "fullest_tokens")
#: The numbers `ordered_tokens` reads -> the smallest value each may have.
MINIMUMS = {"min_matched_tokens": 1, "min_full_words": 0}
KEYS = ("key_steps", *MINIMUMS, "naming")
#: The `vocabulary` fields each step reads.
STEP_READS = {"strip_article": ("definite_determiners",), "strip_titles": ("name_titles",),
              "strip_legal_suffix": ("corporate_legal_forms",),
              "split_initials": ("joined_initials_patterns", "initial_patterns"),
              "ordered_tokens": ("initial_patterns", "generation_suffixes"),
              "lone_token": ("initial_patterns", "generation_suffixes")}

RULING = "in-document name matching per entity type: key_steps and naming"

RECORD = "validator.document_name_matching.record"
STEP = "validator.document_name_matching.step"
ORDER = "validator.document_name_matching.order"
MINIMUM = "validator.document_name_matching.minimum"
NAMING_KEY = "validator.document_name_matching.naming"
VOCABULARY = "validator.document_name_matching.vocabulary"
GENRE_UNKNOWN = "validator.document_name_matching.genre_unknown"

GENRES = embedded_master_mod.GENRES


def declared(doc: dict) -> list[tuple[str, str, dict]]:
    """`(parent, type, spec)` for every type that writes either key, in document order."""
    out = []
    ontology = (doc or {}).get("ontology")
    for parent, body in (ontology.items() if isinstance(ontology, dict) else ()):
        for name, spec in (body.items() if isinstance(body, dict) else ()):
            if isinstance(spec, dict) and any(slot in spec for slot in SLOTS):
                out.append((str(parent), str(name), spec))
    return out


def record_problems(where: str, record: object) -> list[str]:
    """Everything refused in one record (the base record, or one genre's)."""
    if not isinstance(record, dict):
        return [f"{RECORD} {where} is {type(record).__name__}, not a record; leave the key out where nothing merges"]
    out: list[str] = []
    unknown = sorted(str(k) for k in record if k not in KEYS)
    if unknown:
        out.append(f"{RECORD} {where} writes {unknown}; a record holds {list(KEYS)}")
    steps = record.get("key_steps")
    if not isinstance(steps, list):
        return [*out, f"{STEP} {where}.key_steps is not written; every record lists its steps, [] for none"]
    strange = [s for s in steps if s not in KEY_STEPS]
    if strange:
        out.append(f"{STEP} {where}.key_steps names {strange}; the steps are {list(KEY_STEPS)}")
    if len({str(s) for s in steps}) != len(steps):
        out.append(f"{STEP} {where}.key_steps names a step twice: {steps}")
    groups = (SPELLING_STEPS, TOKEN_STEPS[:1], TOKEN_STEPS[1:], DOCUMENT_STEPS)
    ranks = [i for s in steps for i, group in enumerate(groups) if s in group]
    if ranks != sorted(ranks):
        out.append(f"{ORDER} {where}.key_steps: the steps that read a spelling come first, then `ordered_tokens`, then "
                   f"`lone_token`, and {list(DOCUMENT_STEPS)} stand after them")
    for key, least in MINIMUMS.items():
        value = record.get(key)
        if "ordered_tokens" not in steps and key in record:
            out.append(f"{MINIMUM} {where}.{key} is written and `ordered_tokens`, which reads it, is not listed")
        elif "ordered_tokens" in steps and (type(value) is not int or value < least):
            out.append(f"{MINIMUM} {where}.{key} is {value!r}; a record that lists `ordered_tokens` writes it, a whole "
                       f"number of {least} or more")
    if steps and record.get("naming") not in NAMING:
        out.append(f"{NAMING_KEY} {where}.naming is {record.get('naming')!r}; a record that merges names the merged "
                   f"entity by one of {list(NAMING)}")
    if record.get("naming") == "fullest_tokens" and "ordered_tokens" not in steps:
        out.append(f"{NAMING_KEY} {where}.naming is `fullest_tokens`, and `ordered_tokens`, which fills an entity's slots, "
                   f"is not listed")
    if not steps and record.get("naming") is not None:
        out.append(f"{NAMING_KEY} {where}.naming is written and `key_steps` is empty: nothing merges, so nothing is named")
    return out


def _vocabulary(doc: dict) -> set[str] | None:
    """The vocabulary fields an instance has; None while an include may bring more in."""
    if (doc or {}).get("include"):
        return None
    vocabulary = (doc or {}).get("vocabulary")
    return set(vocabulary) if isinstance(vocabulary, dict) else set()


def problems(doc: dict, *, genres_dir: Path = GENRES) -> list[str]:
    """Everything either gate refuses for in-document name matching. Empty when no type writes it."""
    found = declared(doc)
    if not found:
        return []
    genres, written = embedded_master_mod.genre_ids(genres_dir), _vocabulary(doc)
    out: list[str] = []
    for parent, name, spec in found:
        where = f"ontology.{parent}.{name}"
        records = {f"{where}.{SLOT}": spec[SLOT]} if SLOT in spec else {}
        overrides = spec.get(GENRE_SLOT)
        if GENRE_SLOT in spec and not isinstance(overrides, dict):
            out.append(f"{RECORD} {where}.{GENRE_SLOT} is not a map of genre ids to records")
        for genre, record in (overrides.items() if isinstance(overrides, dict) else ()):
            at = f"{where}.{GENRE_SLOT}.{genre}"
            records[at] = record
            if genre not in genres:
                out.append(f"{GENRE_UNKNOWN} {at}: {genre!r} is not a genre id of record {sorted(genres)}")
        for at, record in records.items():
            out.extend(record_problems(at, record))
            steps = record.get("key_steps") if isinstance(record, dict) else None
            for step in steps if isinstance(steps, list) and written is not None else ():
                for field in (STEP_READS.get(step) or ()) if isinstance(step, str) else ():
                    if field in written:
                        continue
                    out.append(f"{VOCABULARY} {at}.key_steps lists `{step}`, which reads `vocabulary.{field}`, and the "
                               f"instance has none")
    return out
