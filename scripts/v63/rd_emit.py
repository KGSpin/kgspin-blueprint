"""The R&D EMITTER: a landed instance + a declared `rd_overlay` block -> an R&D artifact.

WHAT THIS IS FOR. kgspin-core's R&D branch (sprint-rd-typing-identity-distribution-all-
known-classes-20260924) measures mechanisms whose fields no released schema, pack or genre
declares yet. The CTO's day-1 ruling (Eng B1, UPHELD) keeps every domain literal out of core:
core holds ONLY a reader for one top-level block, `rd_overlay`, with empty defaults and a
closed allow-list, and the block's CONTENT is emitted here, from core's `blueprint-requests.md`,
through a named generator with a receipt (Eng B2). This module is that generator.

WHAT IT EMITS, and what it refuses to be.
  * an INSTANCE — the input instance under a new `domain_version` (`--domain-version`). With
    `--relabel` the input is the landed seed and ONLY `identity.domain_version` and
    `identity.provenance` move (asserted); without it the input must already carry that
    version (it came out of `bootstrap_edit`, the content emitter, which declares every leaf).
    The `rd_overlay` block is NOT written into the instance: it is not a schema slot, and the
    conformance gate and `compile_v63` would both — correctly — refuse it there.
  * a COMPILED ARTIFACT — `compile_v63` of that instance, plus the `rd_overlay` block and
    four `compile_provenance` stamps core asked for (`rd`, `rd_emitter`, `rd_receipt_sha256`,
    `base_artifact_sha256`). Every other leaf is what `compile_v63` emitted; the leaves that
    differ from the BASE artifact (the landed seed's compiled bytes) are listed in the receipt
    and must be bookkeeping or inside a predicate the instance edit declared.

  It never re-pins, never lands (`land_instance` / `land_compiled` do that, byte-asserted), and
  never writes a field outside the spec's allow-list. An R&D artifact is NOT a seed of record.

THE SPEC is a transcription of core's request, with its source file and sha256, the allow-list
and value ranges core's reader enforces (`flow/_rd_overlay.py` on the branch), and the fields.
The emitter checks the fields against the spec's own allow-list and ranges, so a transcription
error is a refusal here rather than a `MalformedArtifact` in core at load.

PACK-ONLY R&D (sprint-rdf-companion-genre-footer-glyph-copulas-candidates-20260924). core removed its
`rd_overlay` reader with the ADR-100 landing, and its formation R&D branch reads a pack block the way main
reads every block: from `linguistic_pack.vocabulary`. So a spec may instead (or as well) declare
  * `pack_blocks:` — blocks the compiled artifact carries BY NAME although no core rule declares them yet
    (`compile_v63 --rd-pack-block`, which refuses any non-R&D domain_version and stamps
    `compile_provenance.rd_pack_blocks`);
  * `pack_repin: {from, to}` — the instance re-pins the pack (emitted by `bootstrap_edit`, never by this
    module). The compiled leaves a re-pin may move are then allowed and nothing else: the pin itself,
    the `linguistic_pack` block, `pack_digest`, and the tokens of an `ontology.effective_lists` entry
    whose `source` is a `linguistic/…` pack block — each one traced, not waved through.
With no `fields:` the artifact carries NO `rd_overlay` block (core main ignores one and no branch reads it).

NAMING. `<name>-v<base>-rd…` (e.g. `financial-v6.3.18-rd-i`): a semver pre-release of the base,
and a slug the demo's recency rule (the demo app's `native/paths.py:artifact_recency_key`) ranks
`(6, 3, -1)` — listed, selectable by name, never the newest by default. REFUSED otherwise.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if __package__:  # imported as part of a package: `scripts.v63` in a checkout, `kgspin_blueprint.scripts.v63` installed
    from . import migration
else:  # pragma: no cover - run as a file: put the checkout root on the import path
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from scripts.v63 import migration  # noqa: E402

EMITTER = "python -m scripts.v63.rd_emit"
#: An R&D domain version: the base's semver plus an `-rd` pre-release tag.
#: `-rd` or `-rd<letters>` (e.g. `-rdf`, core's formation-list-shape R&D), then optional `-tags`.
RD_VERSION = re.compile(r"^\d+\.\d+\.\d+-rd[a-z]*(?:-[a-z0-9]+)*$")
#: The compiled leaves any emission may move against the base besides the rd additions.
BOOKKEEPING = {"identity.domain_version", "compile_provenance.source_digest"}


class RdEmitError(ValueError):
    """A spec or an emission that cannot stand. Named, with the rule that stopped it."""


@dataclass
class Spec:
    variant: str
    source_path: str
    source_sha256: str
    ruling: str
    fields: dict
    allow_list: tuple[str, ...]
    ranges: dict
    declared_predicates: tuple[str, ...] = ()
    raw_sha256: str = ""
    pack_blocks: tuple[str, ...] = ()
    pack_repin: dict = field(default_factory=dict)


@dataclass
class Emission:
    instance_text: str
    artifact_text: str
    receipt_text: str
    receipt_sha256: str
    compiled_moved: list[str] = field(default_factory=list)
    instance_moved: list[str] = field(default_factory=list)


def _rel(path: Path) -> str:
    """Repo-relative spelling, so the receipt does not depend on the caller's cwd."""
    path = Path(path).resolve()
    try:
        return path.relative_to(REPO).as_posix()
    except ValueError:
        return path.as_posix()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_spec(path: Path) -> Spec:
    raw_bytes = Path(path).read_bytes()
    raw = yaml.safe_load(raw_bytes) or {}
    pack_only = bool(raw.get("pack_blocks")) and not raw.get("fields")
    for key in ("variant", "source", "ruling") + (() if pack_only else
                                                   ("fields", "allow_list", "ranges")):
        if not raw.get(key):
            raise RdEmitError(f"{Path(path).name} declares no `{key}:`")
    repin = dict(raw.get("pack_repin") or {})
    if repin and not (repin.get("from") and repin.get("to")):
        raise RdEmitError("`pack_repin:` names both the pin it moves `from:` and the pin `to:`")
    src = raw["source"]
    if not (src.get("path") and src.get("sha256")):
        raise RdEmitError("`source:` must name the request file and its sha256")
    return Spec(variant=str(raw["variant"]), source_path=str(src["path"]),
                source_sha256=str(src["sha256"]), ruling=" ".join(str(raw["ruling"]).split()),
                fields=raw.get("fields") or {}, allow_list=tuple(raw.get("allow_list") or ()),
                ranges=dict(raw.get("ranges") or {}),
                declared_predicates=tuple(raw.get("declared_predicates") or ()),
                raw_sha256=_sha(raw_bytes),
                pack_blocks=tuple(str(b) for b in raw.get("pack_blocks") or ()),
                pack_repin=repin)


def _field_leaves(node, path=()):
    """Dotted field paths down to the first non-mapping value (lists are values)."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _field_leaves(v, path + (str(k),))
    else:
        yield ".".join(path), node


def _matches(pattern: str, dotted: str) -> bool:
    return re.fullmatch(re.escape(pattern).replace(r"<REL>", r"[^.]+")
                        .replace(r"<TYPE>", r"[^.]+"), dotted) is not None


def check_fields(spec: Spec) -> list[str]:
    """Every field on the allow-list and inside its declared range; else the refusals."""
    problems = []
    for dotted, value in _field_leaves(spec.fields):
        if not any(_matches(p, dotted) for p in spec.allow_list):
            problems.append(f"{dotted}: not on the allow-list core's reader accepts")
            continue
        rule = next((r for p, r in spec.ranges.items() if _matches(p, dotted)), None)
        if rule is None:
            problems.append(f"{dotted}: no declared range — every overlay value is range-checked")
            continue
        kind = rule.get("kind")
        if kind in ("number", "integer"):
            ok_type = isinstance(value, int) if kind == "integer" else \
                isinstance(value, (int, float))
            if isinstance(value, bool) or not ok_type:
                problems.append(f"{dotted}: {value!r} is not a {kind}")
            elif not (rule["min"] <= value <= rule["max"]):
                problems.append(f"{dotted}: {value!r} outside [{rule['min']}, {rule['max']}]")
        elif kind == "anchored_regex_list":
            for pat in value if isinstance(value, list) else [None]:
                try:
                    re.compile(pat)
                    if not str(pat).startswith(("^", "(?i)^")):
                        problems.append(f"{dotted}: {pat!r} is not anchored with ^")
                except (re.error, TypeError):
                    problems.append(f"{dotted}: {pat!r} does not compile")
        elif kind == "lowercase_token_list":
            if not isinstance(value, list) or not all(
                    isinstance(t, str) and t == t.lower() and t and " " not in t for t in value):
                problems.append(f"{dotted}: not a list of lower-case single tokens")
        elif kind == "enum":
            if value not in rule["values"]:
                problems.append(f"{dotted}: {value!r} not in {rule['values']}")
        else:
            problems.append(f"{dotted}: unknown range kind {kind!r}")
    return problems


def _dump_yaml(document) -> str:
    return yaml.safe_dump(document, sort_keys=False, allow_unicode=True,
                          width=migration.DUMP_WIDTH, default_flow_style=False)


def _compile(instance_text: str, pack: Path, workdir: Path,
             pack_blocks: tuple[str, ...] = (), pack_receipt: Path | None = None) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    src, out = workdir / "rd-instance.yaml", workdir / "rd-compiled.json"
    src.write_text(instance_text, encoding="utf-8")
    argv = [sys.executable, "-m", "scripts.v63.compile_v63", "--instance", str(src),
            "--pack", str(pack), "--output", str(out)]
    for block in pack_blocks:
        argv += ["--rd-pack-block", block]
    if pack_receipt is not None:     # reproducing an emission made under a superseded receipt only
        argv += ["--pack-receipt", str(pack_receipt)]
    run = subprocess.run(argv, cwd=REPO, capture_output=True, text=True)
    if run.returncode != 0:
        raise RdEmitError("compile_v63 refused the R&D instance:\n"
                          + (run.stdout + run.stderr)[-3000:])
    return json.loads(out.read_text(encoding="utf-8"))


#: The compiled leaves a declared pack re-pin / by-name block may move (see the module docstring).
_REPIN_PREFIXES = ("identity.linguistic_pack", "linguistic_pack.", "compile_provenance.pack_digest")


def _pack_move_allowed(path: str, spec: Spec, compiled: dict) -> bool:
    if spec.pack_blocks and (path.startswith("compile_provenance.rd_pack_blocks")
                             or any(path.startswith(f"linguistic_pack.vocabulary.{b}")
                                    for b in spec.pack_blocks)
                             or path.startswith(("linguistic_pack.included",
                                                 "linguistic_pack.vocabulary_digest"))):
        return True
    if not spec.pack_repin:
        return False
    if path.startswith(_REPIN_PREFIXES):
        return True
    # A token of an effective list that the pack SUPPLIES: allowed only when that entry's
    # `source` is a pack block, so a re-pin can never carry an instance-authored token move.
    m = re.match(r"^ontology\.effective_lists\.([^.]+)\.([^.]+)\.(\d+)\.tokens(\.\d+)?$", path)
    if not m:
        return False
    try:
        entry = compiled["ontology"]["effective_lists"][m.group(1)][m.group(2)][int(m.group(3))]
    except (KeyError, IndexError, TypeError):
        return False
    return str(entry.get("source") or "").startswith("linguistic/")


def emit(instance: Path, spec: Spec, *, domain_version: str, relabel: bool, base: Path,
         pack: Path, workdir: Path, pack_receipt: Path | None = None) -> Emission:
    if not RD_VERSION.match(domain_version):
        raise RdEmitError(
            f"domain_version {domain_version!r} is not `<semver>-rd[-tag]`. An R&D artifact "
            "must never parse as a release: the demo's recency rule would serve it.")
    problems = check_fields(spec)
    if problems:
        raise RdEmitError("the overlay fields fail the spec's own contract:\n  "
                          + "\n  ".join(problems))
    raw = Path(instance).read_bytes()
    before = yaml.safe_load(raw.decode("utf-8"))
    ident = before["identity"]
    if spec.variant != f"{ident.get('name')}-v{domain_version}":
        raise RdEmitError(f"the spec is for {spec.variant!r}; this emission would be "
                          f"{ident.get('name')}-v{domain_version} (land_compiled names the "
                          "directory from identity.name + identity.domain_version)")
    base_version = str(ident.get("domain_version"))
    if relabel:
        if not domain_version.startswith(base_version + "-rd"):
            raise RdEmitError(f"--relabel {domain_version!r} is not an -rd tag of the "
                              f"input's domain_version {base_version!r}")
        after = copy.deepcopy(before)
        after["identity"]["domain_version"] = domain_version
        prov = dict(after["identity"].get("provenance") or {})
        prov["authored_by"] = (
            f"Emitted by `{EMITTER}` (relabel) from the LANDED {Path(instance).name} "
            f"(sha256 {_sha(raw)[:16]}). An R&D artifact, NOT a seed of record: the instance "
            "content is byte-equal to the input; only identity.domain_version and this note "
            "moved. The rd_overlay block lives in the compiled artifact only. " + spec.ruling)
        prov["bootstrap_edit"] = (f"R&D relabel {base_version} -> {domain_version} by "
                                  f"`{EMITTER}` (no content change). " + spec.ruling)
        after["identity"]["provenance"] = prov
        instance_moved = migration.changed_leaves(before, after)
        stray = [p for p in instance_moved if p != "identity.domain_version"
                 and not p.startswith("identity.provenance")]
        if stray:
            raise RdEmitError(f"relabel moved content leaves: {stray[:10]}")
        name = ident.get("name")
        instance_text = (f"# {name} bundle, R&D relabel v{base_version} -> v{domain_version} by "
                         f"`{EMITTER}`.\n# Do not hand-edit: `references/bundles/domains/**` is a "
                         "declared generated path.\n") + _dump_yaml(after)
        if migration.changed_leaves(after, yaml.safe_load(instance_text)):
            raise RdEmitError("the emitted instance does not reparse to the checked document")
    else:
        if base_version != domain_version:
            raise RdEmitError(f"{Path(instance).name} declares domain_version {base_version!r}, "
                              f"not {domain_version!r}; emit it with bootstrap_edit first or "
                              "pass --relabel")
        instance_text, instance_moved = raw.decode("utf-8"), []

    if spec.pack_repin:
        pinned = str(((yaml.safe_load(instance_text) or {}).get("identity") or {})
                     .get("linguistic_pack") or "")
        if pinned != spec.pack_repin["to"] or str(ident.get("linguistic_pack")) != pinned:
            raise RdEmitError(f"the spec declares a re-pin to {spec.pack_repin['to']!r}; the "
                              f"instance pins {pinned!r}. The re-pin is bootstrap_edit's to emit.")
    base_bytes = Path(base).read_bytes()
    base_doc = json.loads(base_bytes)
    if spec.pack_repin:
        was = str(((base_doc.get("identity") or {}).get("linguistic_pack")) or "")
        if was != spec.pack_repin["from"]:
            raise RdEmitError(f"the spec declares a re-pin from {spec.pack_repin['from']!r}; the "
                              f"base artifact pins {was!r}")
    compiled = _compile(instance_text, pack, workdir, spec.pack_blocks, pack_receipt)
    compiled_moved = migration.changed_leaves(base_doc, compiled)
    allowed_prefixes = tuple(f"relationships.{p}." for p in spec.declared_predicates)
    stray = [p for p in compiled_moved if p not in BOOKKEEPING
             and not p.startswith(allowed_prefixes)
             and not _pack_move_allowed(p, spec, compiled)]
    if stray:
        raise RdEmitError("the compiled artifact moved leaves outside bookkeeping and the "
                          f"declared predicates {list(spec.declared_predicates)}: {stray[:10]}")

    pack_lines = []
    if spec.pack_blocks or spec.pack_repin:
        pack_lines = [
            f"    pack                {_rel(pack)} (sha256 {_sha(Path(pack).read_bytes())})",
            f"    pack re-pin         {spec.pack_repin.get('from', '-')} -> "
            f"{spec.pack_repin.get('to', '-')}" if spec.pack_repin else "    pack re-pin         none",
            f"    pack blocks by name {', '.join(spec.pack_blocks) or 'none'} "
            "(compile_v63 --rd-pack-block; stamped compile_provenance.rd_pack_blocks)",
        ] + [f"      {b} = {json.dumps(((compiled.get('linguistic_pack') or {}).get('vocabulary') or {}).get(b))}"
             for b in spec.pack_blocks]
    lines = [
        f"# R&D emission receipt — {spec.variant}",
        "",
        f"    emitter             {EMITTER}",
        f"    ruling              {spec.ruling}",
        f"    request             {spec.source_path}",
        f"    request sha256      {spec.source_sha256}",
        f"    spec sha256         {spec.raw_sha256}",
        f"    input instance      {_rel(instance)} (sha256 {_sha(raw)})",
        f"    mode                {'relabel (content byte-equal)' if relabel else 'as emitted by bootstrap_edit'}",
        f"    identity.domain_version  {base_version if relabel else domain_version} -> {domain_version}",
        f"    identity.bundle_schema_version  {ident.get('bundle_schema_version')} (unchanged)",
        f"    instance leaves moved  {len(instance_moved)}  ({', '.join(instance_moved) or 'none'})",
        f"    base artifact       {_rel(base)} (sha256 {_sha(base_bytes)})",
        f"    compiled leaves moved vs base (before the rd additions)  {len(compiled_moved)}",
    ] + [f"      {p}" for p in compiled_moved] + pack_lines + ([
        f"    rd_overlay fields   {sum(1 for _ in _field_leaves(spec.fields))}, all on the "
        f"allow-list and in range ({len(spec.allow_list)} allow-listed paths)",
    ] + [f"      {d} = {json.dumps(v)}" for d, v in _field_leaves(spec.fields)] if spec.fields
        else ["    rd_overlay fields   none — no rd_overlay block is written"]) + [
        "",
    ] + ([
        # the overlay-only trailer, byte-kept: the landed -rd / -rd-i receipts reproduce from it
        "    NOT a seed of record; not re-pinned; not a release. The compiled artifact also",
        "    carries rd_overlay + compile_provenance.{rd, rd_emitter, rd_receipt_sha256,",
        "    base_artifact_sha256}; its own sha256 is printed by land_compiled.",
    ] if not pack_lines else [
        "    NOT a seed of record; not a release. The compiled artifact also carries",
        "    compile_provenance.{rd, rd_emitter, rd_receipt_sha256, base_artifact_sha256,",
        "    rd_pack_blocks}" + (" + rd_overlay" if spec.fields else " (no rd_overlay)")
        + "; its own sha256 is printed by land_compiled.",
    ]) + [
        "",
    ]
    receipt_text = "\n".join(lines)
    receipt_sha = _sha(receipt_text.encode("utf-8"))

    artifact = copy.deepcopy(compiled)
    artifact["compile_provenance"] = dict(artifact["compile_provenance"])
    artifact["compile_provenance"].update({
        "rd": True, "rd_emitter": EMITTER, "rd_receipt_sha256": receipt_sha,
        "base_artifact_sha256": _sha(base_bytes)})
    if spec.fields:
        artifact["rd_overlay"] = {
            "flag": True, "base_artifact_sha256": _sha(base_bytes),
            "emitter": {"name": EMITTER, "receipt_sha256": receipt_sha},
            "fields": copy.deepcopy(spec.fields)}
    artifact_text = json.dumps(artifact, indent=2, sort_keys=False) + "\n"
    return Emission(instance_text=instance_text, artifact_text=artifact_text,
                    receipt_text=receipt_text, receipt_sha256=receipt_sha,
                    compiled_moved=compiled_moved, instance_moved=instance_moved)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--instance", required=True, type=Path)
    ap.add_argument("--spec", required=True, type=Path)
    ap.add_argument("--domain-version", required=True)
    ap.add_argument("--relabel", action="store_true")
    ap.add_argument("--base", required=True, type=Path,
                    help="the landed compiled artifact of the seed the R&D derives from")
    ap.add_argument("--pack", default=REPO / "references/common/en-linguistic-v6.yaml", type=Path)
    ap.add_argument("--out-instance", required=True, type=Path)
    ap.add_argument("--out-artifact", required=True, type=Path)
    ap.add_argument("--receipt", required=True, type=Path)
    ap.add_argument("--workdir", type=Path, default=Path("/tmp/rd-emit"))
    args = ap.parse_args(argv)
    try:
        spec = load_spec(args.spec)
        result = emit(args.instance, spec, domain_version=args.domain_version,
                      relabel=args.relabel, base=args.base, pack=args.pack, workdir=args.workdir)
    except RdEmitError as exc:
        print(f"REFUSING to emit: {exc}", file=sys.stderr)
        return 2
    for path, text in ((args.out_instance, result.instance_text),
                       (args.out_artifact, result.artifact_text),
                       (args.receipt, result.receipt_text)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print(result.receipt_text)
    print(f"wrote {args.out_instance}\nwrote {args.out_artifact} "
          f"(sha256 {_sha(result.artifact_text.encode('utf-8'))})\nwrote {args.receipt} "
          f"(sha256 {result.receipt_sha256})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
