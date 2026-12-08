"""The pack LIST of a domain bundle at schema >= 6.3.44 (FLEET-ADR-110): resolve, refuse, inline.

`identity.linguistic_packs: [linguistic/global@1.0.0, linguistic/en@7.0.0]` replaces the single
`identity.linguistic_pack` pin at bundle schema 6.3.44. This module is the whole of that path. `compile_v63` enters it
only when `uses_pack_list(bundle_schema_version)` is true, so every compile below 6.3.44 takes today's code path
byte-for-byte (the byte-stability promise of the sprint).

RESOLUTION RULE (VP Eng M2). A pin at >= 6.3.44 resolves only under `references/common/linguistic/`
(`linguistic/<stem>@X.Y.Z` -> `<stem>-linguistic-vX.Y.Z.yaml`); a pin below it resolves only at `references/common/`
(today's `pack_release.resolve`, untouched). A major-only pin (`linguistic/en@7`) is refused at >= 6.3.44: no
latest pointer exists on this line. An unratified CANDIDATE (`linguistic/candidates/`) resolves only when the caller
says so (an arm or R&D compile), exactly as `pack_release.rd_candidate` does today.

REFUSALS, each naming the block or pin (ADR-110 decision 2 + this sprint):
  1  a block name appears in two packs of one bundle's list
  2  a bundle's include set names a block marked `consolidated_by` directly (a ref, a cue ref or a requirement)
  3  a global `imports` entry names a block its language pack does not mark `consolidated_by: global`
  4  global imports a language pack at a version other than the one the bundle lists
  5  global's materialised `corporate_legal_forms` differs from the union recomputed from the pinned imports
  6  two entries share a normalised key, or an alias normalises onto another entry's key
  7  an anchor sourced from `company_cue_words` declares `surface: strip` or `replace` (typing only: `keep`)
  9  a word is ENABLED in both `corporate_legal_forms` (a form or alias) and `company_cue_words`, compared by
     normalised key (v2 rule 2: a word is in one block only). Refusal 8 (alias amendment 1) is withdrawn with the
     per-entry `case`; the key ignores case and punctuation (CEO ruling E1), so no `case` remains.

HONORIFICS (CEO F11; CTO F11a, b120). Language packs carry `honorifics` marked `consolidated_by: global`, and global
materialises a block of the SAME name. A consolidated block of a language pack is therefore not counted by refusal 1
and not inlined (the consolidating block is the one read), and a name a listed pack carries unconsolidated is not a
direct read for refusal 2. Global's records are checked against the union recomputed from the pinned imports
(refusal 5) and for a (key, kind) or alias collision (refusal 6). The compiled `honorifics` is ONE FLAT LIST of the
enabled forms and aliases (core reads it as strings); a ref names its kind: `linguistic/vocabulary/honorifics/titles`
or `.../honorifics/suffixes`.

THE COMPILED BLOCK (the core contract, section 3): `linguistic_packs` with `pinned`, `packs`, `included`, a flat
`vocabulary`, `vocabulary_digest` (today's formula over the flat map, minted after inclusion), `attributes`,
`refs_resolved`, `literals`; plus `pack_digests` for `compile_provenance`. `corporate_legal_forms` is projected to
ENABLED entries only. No run-time file read: everything is inlined (ADR-095).
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import legal_form_packs as LFP
from . import pack_blocks

ROOT = Path(__file__).resolve().parents[2]
LINGUISTIC = ROOT / "references" / "common" / "linguistic"
LEGACY_DIR = ROOT / "references" / "common"
MIN_VERSION = (6, 3, 44)
ARTIFACT_FORMAT_V4 = 4
CONTRACT_ENTRY_FIELDS = ("form", "enabled", "elf_codes", "languages", "jurisdictions", "source", "source_kind",
                         "aliases")
LEGAL_FORMS_REF = "linguistic/vocabulary/corporate_legal_forms"
HONORIFICS = "honorifics"
#: the ref sub-path of each honorific kind (F11: titles lead a name, suffixes trail it)
HONORIFIC_CLASSES = {"title": "titles", "suffix": "suffixes"}
CUE_REF = "linguistic/vocabulary/company_cue_words"


class PackListError(ValueError):
    """A refusal. The message names the refusal number and the block or pin."""


def _vt(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in str(v).split(".") if x.isdigit())


def uses_pack_list(bundle_schema_version: str) -> bool:
    return _vt(bundle_schema_version) >= MIN_VERSION


def digest16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def vocabulary_digest(vocab: dict) -> str:
    return hashlib.sha256(json.dumps(vocab, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


@dataclass
class Pack:
    pin: str
    stem: str
    version: str
    path: Path
    text: str
    doc: dict = field(repr=False)

    @property
    def name(self) -> str:
        return str((self.doc.get("identity") or {}).get("name") or "")

    @property
    def kind(self) -> str:
        return str((self.doc.get("identity") or {}).get("kind") or "")

    @property
    def blocks(self) -> dict:
        return self.doc.get("vocabulary") or {}

    def block_names(self) -> set[str]:
        out = set()
        for section in ("vocabulary", "word_classes", "morphology", "semantics"):
            out |= set(self.doc.get(section) or {})
        return out


def parse_pin(pin: str) -> tuple[str, str]:
    p = str(pin).strip()
    if not p.startswith("linguistic/") or "@" not in p:
        raise PackListError(f"pin {pin!r} is not `linguistic/<stem>@X.Y.Z`")
    stem, ver = p[len("linguistic/"):].split("@", 1)
    if len(_vt(ver)) != 3 or ver.count(".") != 2:
        raise PackListError(f"pin {pin!r}: a major or minor pin has no resolution on the >= 6.3.44 line (no latest "
                            "pointer exists for it); pin an exact X.Y.Z release")
    return stem, ver


def resolve_pin(pin: str, *, allow_candidates: bool = False, root: Path = LINGUISTIC) -> Path:
    stem, ver = parse_pin(pin)
    name = f"{stem}-linguistic-v{ver}.yaml"
    landed = root / name
    if (LEGACY_DIR / name).exists() and root == LINGUISTIC:
        raise PackListError(f"pin {pin!r}: {name} exists at references/common/ as well; a release lives in one "
                            "place (resolution rule)")
    if landed.is_file():
        return landed
    cand = root / "candidates" / name
    if allow_candidates and cand.is_file():
        return cand
    raise PackListError(f"pin {pin!r}: no release {name} under {root.relative_to(ROOT) if root.is_relative_to(ROOT) else root}"
                        + ("" if allow_candidates else " (an unratified candidate resolves only for an arm or R&D "
                                                      "compile)"))


def load_pack(pin: str, *, allow_candidates: bool = False, root: Path = LINGUISTIC) -> Pack:
    path = resolve_pin(pin, allow_candidates=allow_candidates, root=root)
    text = path.read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    stem, ver = parse_pin(pin)
    got = str((doc.get("identity") or {}).get("version"))
    if got != ver:
        raise PackListError(f"pin {pin!r} resolved to {path.name}, whose identity.version is {got}")
    return Pack(pin, stem, ver, path, text, doc)


# ---------------------------------------------------------------- refusals

def check_list(declared: list[Pack], imported: list[Pack]) -> None:
    """Refusals 1, 3, 4, 5, 6, 9 over a resolved pack list (2 and 7 need the include set and the anchors)."""
    owner: dict[str, str] = {}
    for p in declared:
        for b in sorted(p.block_names()):
            if _consolidated(p, b):
                continue  # read only through the block that consolidates it (refusal 2); never inlined
            if b in owner:
                raise PackListError(f"refusal 1: block `{b}` appears in two packs of the list "
                                    f"({owner[b]} and {p.pin})")
            owner[b] = p.pin
    by_stem = {p.stem: p for p in declared}
    for g in (p for p in declared if p.kind == "global"):
        for imp in g.doc.get("imports") or []:
            stem, ver = parse_pin(imp["pack"])
            if stem in by_stem and by_stem[stem].version != ver:
                raise PackListError(f"refusal 4: {g.pin} imports {imp['pack']} but the bundle lists "
                                    f"{by_stem[stem].pin}")
            src = next(p for p in imported if p.pin == imp["pack"])
            blk = (src.blocks.get(imp["block"]) or {})
            if imp["block"] not in ("legal_forms", HONORIFICS):
                raise PackListError(f"refusal 3: {g.pin} imports block `{imp['block']}` of {imp['pack']}; global "
                                    "consolidates `legal_forms` and `honorifics` only")
            if blk.get("consolidated_by") != "global":
                raise PackListError(f"refusal 3: {g.pin} imports block `{imp['block']}` of {imp['pack']}, which is "
                                    "not marked `consolidated_by: global`")
        _check_global_block(g, imported)
        _check_global_honorifics(g, imported)
    refuse_cue_overlap(declared)


def _consolidated(p: "Pack", name: str) -> bool:
    for section in SECTIONS:
        blk = (p.doc.get(section) or {}).get(name)
        if isinstance(blk, dict) and blk.get("consolidated_by"):
            return True
    return False


def _check_global_honorifics(g: "Pack", imported: list) -> None:
    """Refusals 5 and 6 for global's `honorifics` (CEO F11): the records equal the union recomputed from the pinned
    imports, and no (key, kind) or alias collides within a kind."""
    blk = g.blocks.get(HONORIFICS)
    imps = [i for i in g.doc.get("imports") or [] if i["block"] == HONORIFICS]
    if blk is None and not imps:
        return
    entries = (blk or {}).get("entries") or []
    seen: dict[tuple[str, str], str] = {}
    for e in entries:
        k = LFP.norm_key(e["form"])
        if k != e.get("key", k) or e.get("kind") not in HONORIFIC_CLASSES:
            raise PackListError(f"refusal 6: honorifics entry {e['form']!r} carries key {e.get('key')!r} / kind "
                                f"{e.get('kind')!r}; it normalises to {k!r}, kind is title | suffix")
        for s in [e["form"], *e.get("aliases", [])]:
            ks = (LFP.norm_key(s), e["kind"])
            if ks in seen and seen[ks] != e["form"]:
                raise PackListError(f"refusal 6: `{s}` normalises to `{ks[0]}` ({ks[1]}), already the key of "
                                    f"honorifics entry `{seen[ks]}`")
            seen[ks] = e["form"]
    langs = {}
    for imp in imps:
        src = next(p for p in imported if p.pin == imp["pack"])
        lang = (src.doc.get("identity") or {}).get("language") or src.stem
        langs[lang] = ((src.blocks.get(HONORIFICS) or {}).get("entries")) or []
    cons = LFP.consolidate_honorifics(langs)
    mat = {(e["key"], e["kind"]): e for e in entries}
    if set(mat) != set(cons):
        raise PackListError(f"refusal 5: honorifics records differ from the union of the pinned imports (only in "
                            f"global: {sorted(set(mat) - set(cons))[:5]}; only in the imports: "
                            f"{sorted(set(cons) - set(mat))[:5]})")
    for kk, e in mat.items():
        if {e["form"], *e.get("aliases", [])} != set(cons[kk]["spellings"]) or \
                list(e.get("languages") or []) != sorted(cons[kk]["languages"]):
            raise PackListError(f"refusal 5: honorifics `{e['form']}` ({kk[1]}) differs from the union recomputed "
                                "from the pinned imports")


def refuse_cue_overlap(declared: list[Pack]) -> None:
    """Refusal 9: a word enabled in both blocks of one list (keys compared as the legal-form key is made)."""
    cue: dict[str, str] = {}
    for p in declared:
        blk = p.blocks.get("company_cue_words")
        if isinstance(blk, dict):
            for w in blk.get("values") or []:
                cue[LFP.norm_key(str(w))] = p.pin
    if not cue:
        return
    for p in declared:
        for e in ((p.blocks.get("corporate_legal_forms") or {}).get("entries")) or []:
            if e.get("enabled") is not True:
                continue
            for s in [e["form"], *e.get("aliases", [])]:
                k = LFP.norm_key(s)
                if k in cue:
                    raise PackListError(f"refusal 9: `{s}` is enabled in corporate_legal_forms ({p.pin}) and is a "
                                        f"company_cue_words value ({cue[k]}); a word is in one block only")


def _check_global_block(g: Pack, imported: list[Pack]) -> None:
    entries = ((g.blocks.get("corporate_legal_forms") or {}).get("entries")) or []
    seen: dict[str, str] = {}
    for e in entries:
        k = LFP.norm_key(e["form"])
        if k != e.get("key", k):
            raise PackListError(f"refusal 6: entry {e['form']!r} carries key {e.get('key')!r}, normalises to {k!r}")
        for s in [e["form"], *e.get("aliases", [])]:
            ks = LFP.norm_key(s)
            if ks in seen and seen[ks] != e["form"]:
                raise PackListError(f"refusal 6: `{s}` normalises to `{ks}`, already the key of entry "
                                    f"`{seen[ks]}` (corporate_legal_forms)")
            seen[ks] = e["form"]
    langs = {}
    for imp in g.doc.get("imports") or []:
        if imp["block"] != "legal_forms":
            continue
        src = next(p for p in imported if p.pin == imp["pack"])
        lang = (src.doc.get("identity") or {}).get("language") or src.stem
        langs[lang] = ((src.blocks.get(imp["block"]) or {}).get("entries")) or []
    cons = LFP.consolidate(langs)
    mat = {e["key"]: e for e in entries}
    if set(mat) != set(cons):
        extra, missing = sorted(set(mat) - set(cons))[:5], sorted(set(cons) - set(mat))[:5]
        raise PackListError(f"refusal 5: corporate_legal_forms keys differ from the union of the pinned imports "
                            f"(only in global: {extra}; only in the imports: {missing})")
    for k, e in mat.items():
        m = cons[k]
        spell = set(m["spellings"])
        carried = {e["form"], *e.get("aliases", [])}
        expect = spell
        for fld, want in (("elf_codes", sorted(m["elf_codes"])), ("languages", sorted(m["languages"])),
                          ("jurisdictions", sorted(m["jurisdictions"]))):
            if list(e.get(fld) or []) != want:
                raise PackListError(f"refusal 5: corporate_legal_forms `{e['form']}`.{fld} differs from the union "
                                    "recomputed from the pinned imports")
        if carried != expect:
            raise PackListError(f"refusal 5: corporate_legal_forms `{e['form']}` spellings {sorted(carried)} differ "
                                f"from the pinned imports' {sorted(expect)}")


def refuse_consolidated_includes(include: set[str], declared: list[Pack], refs: set[str] = frozenset()) -> None:
    unconsolidated = {b for p in declared for b in p.block_names() if not _consolidated(p, b)}
    for p in declared:
        for b, blk in p.blocks.items():
            if b in unconsolidated:
                continue  # the name is read from the block that consolidates it (honorifics: F11)
            if isinstance(blk, dict) and blk.get("consolidated_by") and (b in include or
                                                                         f"linguistic/vocabulary/{b}" in refs):
                raise PackListError(f"refusal 2: the bundle includes block `{b}` of {p.pin} directly; it is marked "
                                    f"`consolidated_by: {blk['consolidated_by']}` and is read only through it")


def refuse_language_pack_only(doc: dict, declared: list[Pack]) -> None:
    """A block a listed pack marks `scope: language_pack_only` (the written-form pattern blocks, CEO ruling F1) is
    neither declared nor overridden by a domain bundle: a key of that name anywhere in the instance, or a `ref`
    naming it, is refused."""
    only = {str(n) for p in declared for s in SECTIONS for n, b in (p.doc.get(s) or {}).items()
            if isinstance(b, dict) and b.get("scope") == "language_pack_only"}
    if not only:
        return
    hits: list[str] = []

    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if str(k) in only:
                    hits.append(".".join(path + [str(k)]))
                if k == "ref" and isinstance(v, str) and v.rsplit("/", 1)[-1] in only:
                    hits.append(".".join(path) + f" (ref {v})")
                walk(v, path + [str(k)])
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, path + [str(i)])
    walk(doc, [])
    if hits:
        raise PackListError(f"the instance declares, overrides or references language-pack-only block(s) at "
                            f"{hits}; only a language pack carries them")


def refuse_cue_strip(anchors_by_type: dict) -> None:
    for t, anchors in sorted((anchors_by_type or {}).items()):
        for i, a in enumerate(anchors or []):
            if isinstance(a, dict) and a.get("source") == CUE_REF and a.get("surface") in ("strip", "replace"):
                raise PackListError(f"refusal 7: {t}.anchors[{i}] is sourced from company_cue_words and declares "
                                    f"surface: {a['surface']}; cue words are typing only (surface: keep)")


# ---------------------------------------------------------------- inline

def project_legal_forms(block: dict) -> list[dict]:
    """Enabled entries only, in the contract's field order (contract section 4)."""
    out = []
    for e in block.get("entries") or []:
        if e.get("enabled") is not True:
            continue
        out.append({f: e[f] for f in CONTRACT_ENTRY_FIELDS})
    return out


SECTIONS = ("vocabulary", "word_classes", "morphology", "semantics")


def inline_block_names(declared: list[Pack]) -> set[str]:
    """Every block a 6.3.44 artifact carries (v2 round rule 1): every block of every listed pack, in every section,
    except a block marked `consolidated_by` (it arrives only through the block that consolidates it; refusal 2)."""
    out = set()
    for p in declared:
        for section in SECTIONS:
            for name, blk in (p.doc.get(section) or {}).items():
                if not (isinstance(blk, dict) and blk.get("consolidated_by")):
                    out.add(str(name))
    return out


def block_values(pack_doc: dict, name: str):
    """One block as the artifact carries it: a flat block as its sorted tokens (`pack_blocks.pack_block_values`,
    today's reading), a CLASSED block (`values` a map, e.g. `agreement_pronouns`, `definition_markers`) as its class
    map with each class's tokens as written, and a map-valued block with no `values` (`morphology.mutations`) as
    written. Never a class name read as a token."""
    for section in SECTIONS:
        blk = (pack_doc.get(section) or {}).get(name)
        if blk is None:
            continue
        if isinstance(blk, dict) and isinstance(blk.get("entries"), list):
            # a written-form PATTERN block (F1): every entry, as written, `{key, pattern, meaning, enabled}`;
            # the reader matches the enabled ones, whole
            return [dict(e) for e in blk["entries"]]
        vals = blk.get("values") if isinstance(blk, dict) else blk
        if isinstance(vals, dict):
            return {str(c): [str(v) for v in (lst or [])] for c, lst in vals.items()}
        return pack_blocks.pack_block_values(pack_doc, name)
    return None


def _pack_file(path: Path) -> str:
    """The pack file as the repo names it: `references/common/linguistic/...` even for a scratch root (an arm's packs),
    so the recorded path does not depend on where a scratch compile ran; the sha256 identifies the bytes."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        sub = f"{path.parent.name}/{path.name}" if path.parent.name == "candidates" else path.name
        return f"references/common/linguistic/{sub}"


def block_sources(packs: list[Pack], names) -> dict:
    """CEO F8: per block, where it comes from — `{pack, file, pack_sha256, pinned_lists}`; `pinned_lists` are the
    third-party lists the pack records for the block (`pinned_sources`), each with name, version and sha256."""
    out = {}
    for name in sorted(names):
        owner = next((p for p in packs if name in p.block_names() and not _consolidated(p, name)),
                     None) or next(p for p in packs if name in p.block_names())
        block = next((owner.doc.get(s) or {}).get(name) for s in SECTIONS if name in (owner.doc.get(s) or {}))
        pinned = [dict(x) for x in (block.get("pinned_sources") or [])] if isinstance(block, dict) else []
        for x in pinned:
            if not all(x.get(k) for k in ("name", "version", "sha256")):
                raise PackListError(f"block `{name}` of {owner.pin}: a pinned source without name/version/sha256: {x}")
        out[name] = {"pack": owner.pin, "file": _pack_file(owner.path),
                     "pack_sha256": hashlib.sha256(owner.text.encode("utf-8")).hexdigest(), "pinned_lists": pinned}
    return out


def project_honorifics(block: dict) -> list[str]:
    """The compiled `honorifics`: the enabled forms and aliases of both kinds, one flat sorted list of strings (core
    reads the block as strings in five places; CEO F11 keeps that shape)."""
    return sorted({s for e in block.get("entries") or [] if e.get("enabled") is True
                   for s in (e["form"], *e.get("aliases", []))})


def honorific_classes(block: dict) -> dict[str, list[str]]:
    """`{titles: [...], suffixes: [...]}`: what `honorifics/titles` and `honorifics/suffixes` expand to (enabled
    records only, each form then its aliases, in record order)."""
    out = {c: [] for c in HONORIFIC_CLASSES.values()}
    for e in block.get("entries") or []:
        if e.get("enabled") is True:
            out[HONORIFIC_CLASSES[e["kind"]]].extend([e["form"], *e.get("aliases", [])])
    return out


def anchor_tokens(projected: list[dict]) -> list[str]:
    """`{ref: linguistic/vocabulary/corporate_legal_forms}` expands to each enabled form, then its aliases."""
    return [t for e in projected for t in (e["form"], *e["aliases"])]


def merged_pack_doc(packs: list) -> dict:
    """One pack-shaped document over every block of the declared packs, for `uri.index_pack`.

    `corporate_legal_forms` is projected to the strings a matcher compares: each ENABLED entry's form and aliases
    (the compiled block carries enabled entries only, and so does this). Block names are unique across a pack list
    (refusal 1), so merging cannot shadow one block with another. Read by the reference evaluators that resolve a
    contract against the pack (`selfref`, `alias`) on the >= 6.3.44 line.
    """
    merged: dict = {}
    unconsolidated = {b for pk in packs for b in pk.block_names() if not _consolidated(pk, b)}
    for pk in packs:
        for section in ("vocabulary", "word_classes", "morphology", "semantics"):
            for name, block in (pk.doc.get(section) or {}).items():
                if name in unconsolidated and _consolidated(pk, name):
                    continue  # shadowed by the block that consolidates it (honorifics)
                if name == "corporate_legal_forms":
                    block = {"values": anchor_tokens(project_legal_forms(block))}
                elif name == HONORIFICS and isinstance(block, dict) and "entries" in block:
                    # a ref names the kind: honorifics/titles, honorifics/suffixes (F11)
                    block = honorific_classes(block)
                merged.setdefault(section, {})[name] = block
    return merged


def compile_block(pins: list[str], include: set[str], *, refs: set[str] = frozenset(), anchors_by_type=None,
                  refs_resolved: int = 0, literals: int = 0, allow_candidates: bool = False,
                  root: Path = LINGUISTIC) -> tuple[dict, dict]:
    """(`linguistic_packs` block, `pack_digests`) for a bundle at schema >= 6.3.44. Raises PackListError."""
    if not pins:
        raise PackListError("identity.linguistic_packs is empty")
    declared = [load_pack(p, allow_candidates=allow_candidates, root=root) for p in pins]
    imported = []
    for g in (p for p in declared if p.kind == "global"):
        for imp in g.doc.get("imports") or []:
            if not any(p.pin == imp["pack"] for p in imported):
                stem, ver = parse_pin(imp["pack"])
                listed = next((d for d in declared if d.stem == stem), None)
                if listed is not None and listed.version != ver:
                    raise PackListError(f"refusal 4: {g.pin} imports {imp['pack']} but the bundle lists {listed.pin}")
                same = next((d for d in declared if d.pin == imp["pack"]), None)
                imported.append(same or load_pack(imp["pack"], allow_candidates=allow_candidates, root=root))
    check_list(declared, imported)
    refuse_consolidated_includes(include, declared, refs)
    refuse_cue_strip(anchors_by_type or {})
    vocab: dict = {}
    per_pack = []
    attributes: dict = {}
    for p in declared:
        got = []
        for b in sorted(include):
            if b not in p.block_names() or _consolidated(p, b):
                continue
            if b == HONORIFICS and isinstance(p.blocks.get(b), dict) and "entries" in p.blocks[b]:
                vocab[b] = project_honorifics(p.blocks[b])
            elif b == "corporate_legal_forms":
                vocab[b] = project_legal_forms(p.blocks[b])
                attributes[b] = {**(p.blocks[b].get("attributes") or {}),
                                 "consolidated_from": [i["pack"] for i in p.doc.get("imports") or []]}
            else:
                vocab[b] = block_values(p.doc, b)
            got.append(b)
        for b, attrs in sorted(pack_blocks.pack_block_attributes(p.doc).items()):
            if b in got and b != "corporate_legal_forms":
                attributes[b] = attrs
        entry = {"name": p.name, "version": p.version, "included": sorted(got)}
        if p.kind == "global":
            entry["imports"] = [{"pack": i["pack"], "version": parse_pin(i["pack"])[1], "block": i["block"]}
                                for i in p.doc.get("imports") or []]
        per_pack.append(entry)
    missing = sorted(set(include) - set(vocab))
    if missing:
        raise PackListError(f"the include set names block(s) no pack of the list carries: {missing}")
    vocab = dict(sorted(vocab.items()))
    sources = block_sources(declared, vocab)
    block = {"pinned": list(pins), "packs": per_pack, "included": sorted(vocab), "vocabulary": vocab,
             "vocabulary_digest": vocabulary_digest(vocab), "refs_resolved": refs_resolved, "literals": literals,
             "attributes": dict(sorted(attributes.items())),
             "sources": sources,
             }
    digests = {p.pin: digest16(p.text) for p in declared}
    for p in imported:
        digests.setdefault(p.pin, digest16(p.text))
    return block, dict(sorted(digests.items()))
