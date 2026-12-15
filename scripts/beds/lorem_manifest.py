#!/usr/bin/env python3
"""Build (or check) the lorem bed's manifest: every field of the lorem bundle -> the passages that exercise it.

    python -m scripts.beds.lorem_manifest build    # writes references/beds/lorem/manifest.json
    python -m scripts.beds.lorem_manifest check    # exit 1 if the file on disk is not what build writes

The manifest is the one map from a bundle field to its passages. The compiler reads it (a bundle that declares
`identity.kind: conformance_bed` compiles only when every field has an entry), and kgspin-core's field-coverage check
reads it. Another tool may read the same field ids.

Inputs, and nothing else:
  * the lorem bundle instance, `references/beds/lorem/bundle/lorem.v*.yaml`: its fields are
    `scripts.v63.bed_manifest.fields()`, the compiler's own definition of a field. Each entry's `slot` is the
    schema field it counts for: a cue token's `weight` is the slot `.../cues/tokens/weight`, and an anchor's `bind`
    and a precision block are listed as their typed leaves (`.../anchors/bind/subject`, `/object`, `/role_types`);
  * its compiled form, `bundle/lorem.v*.compiled.json`: a top-level block of the schema that the instance does not
    write and the compiler fills (`list_vote`, whose `min_margin` is the compiler's bootstrap value) is listed too,
    marked `absent_in_instance` with the value it reads as, because the engine reads it;
  * the schema's surface export, `references/schemas/v<version>.surface.json`, for its top-level field names;
  * each passage's `passages/<id>/passage.json`, whose `fields` list names the fields the passage exercises.

An entry is TAGGED (one or more passages) or PENDING (none yet). A passage naming a field the bundle does not have is
refused: a tag that grades nothing reads exactly like a tag that works.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

if __package__:  # python -m scripts.beds.lorem_manifest, or imported as scripts.beds.lorem_manifest
    from ..v63 import bed_manifest as bm  # noqa: E402
else:  # run as a file
    from scripts.v63 import bed_manifest as bm  # noqa: E402

BED = REPO / "references/beds/lorem"
FORMAT = "kgspin-lorem-bed-manifest/1"
#: What each entry status means in this manifest.
STATUS_VOCABULARY = {
    bm.TAGGED: "At least one passage names the field in its passage.json `fields` list.",
    bm.PENDING: ("No passage names the field. The bundle still compiles; kgspin-core's field-coverage check counts "
                 "the field as having no passage."),
}


def _instance(bed: Path) -> Path:
    hits = sorted((bed / "bundle").glob("lorem.v*.yaml"))
    if len(hits) != 1:
        raise SystemExit(f"expected one lorem.v*.yaml under {bed / 'bundle'}, found {[h.name for h in hits]}")
    return hits[0]


def _compiled(bed: Path) -> Path:
    hits = sorted((bed / "bundle").glob("lorem.v*.compiled.json"))
    if len(hits) != 1:
        raise SystemExit(f"expected one lorem.v*.compiled.json under {bed / 'bundle'}, found {[h.name for h in hits]}")
    return hits[0]


def compile_filled(doc: dict, compiled: dict) -> list[tuple[str, str, object]]:
    """`(field id, slot, value)` for every field of a top-level schema block the compiler fills and the instance does not
    write (the instance's fields keep their own ids; these are the ones only the compiled bundle carries)."""
    version = str((doc.get("identity") or {}).get("bundle_schema_version") or "")
    surface = json.loads((REPO / f"references/schemas/v{version}.surface.json").read_text(encoding="utf-8"))
    top = {slot.split("/", 1)[0] for slot in surface.get("slots") or {}}
    filled = {k: compiled[k] for k in compiled if k in top and k not in doc and compiled[k] is not None}
    if not filled:
        return []
    have = {fid for fid, _ in bm.fields(doc)}
    merged = {**copy.deepcopy(doc), **copy.deepcopy(filled)}
    out = []
    for fid, slot in bm.fields(merged):
        if fid in have:
            continue
        value: object = merged
        for part in fid.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        out.append((fid, slot, value))
    return out


def build(bed: Path = BED) -> dict:
    instance = _instance(bed)
    doc = yaml.safe_load(instance.read_text(encoding="utf-8"))
    compiled = json.loads(_compiled(bed).read_text(encoding="utf-8"))
    fields = bm.fields(doc)
    filled = compile_filled(doc, compiled)
    known = {fid for fid, _ in fields} | {fid for fid, _, _ in filled}
    tagged: dict[str, list[str]] = {}
    problems = []
    for pdir in sorted(p for p in (bed / "passages").iterdir() if p.is_dir()):
        meta = json.loads((pdir / "passage.json").read_text(encoding="utf-8"))
        for fid in meta.get("fields") or ():
            if fid not in known:
                problems.append(f"passage {pdir.name}: field {fid} is not a field of {instance.name}")
            tagged.setdefault(fid, []).append(pdir.name)
    if problems:
        raise SystemExit("REFUSED:\n  " + "\n  ".join(problems))
    entries = {}
    for fid, slot in fields:
        ps = sorted(tagged.get(fid, []))
        entries[fid] = {"slot": slot, "status": bm.TAGGED if ps else bm.PENDING, "passages": ps}
    for fid, slot, value in filled:
        ps = sorted(tagged.get(fid, []))
        entries[fid] = {"slot": slot, "status": bm.TAGGED if ps else bm.PENDING, "passages": ps,
                        bm.ABSENT_IN_INSTANCE: True,
                        bm.ABSENT_READS_AS: "filled by the compiler: " + json.dumps(value, sort_keys=True)}
    identity = doc.get("identity") or {}
    return {
        "artifact": "bed_scenario_manifest",
        "format": FORMAT,
        "generator": "python -m scripts.beds.lorem_manifest build",
        "bundle": {"name": identity.get("name"), "domain_version": identity.get("domain_version"),
                   "bundle_schema_version": str(identity.get("bundle_schema_version")),
                   "instance": instance.relative_to(REPO).as_posix(),
                   "instance_sha256": hashlib.sha256(instance.read_bytes()).hexdigest()},
        "status_vocabulary": dict(STATUS_VOCABULARY),
        "summary": {"fields": len(entries), "TAGGED": sum(e["status"] == bm.TAGGED for e in entries.values()),
                    "PENDING": sum(e["status"] == bm.PENDING for e in entries.values()),
                    "passages": len([p for p in (bed / "passages").iterdir() if p.is_dir()])},
        "fields": entries,
    }


def dumps(manifest: dict) -> str:
    return json.dumps(manifest, indent=1, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("command", choices=("build", "check"))
    a = ap.parse_args(argv)
    text = dumps(build())
    path = BED / "manifest.json"
    if a.command == "build":
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(REPO)}")
        return 0
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        print(f"{path.relative_to(REPO)} is not current: run `python -m scripts.beds.lorem_manifest build`",
              file=sys.stderr)
        return 1
    print(f"{path.relative_to(REPO)} is current")
    return 0


if __name__ == "__main__":
    sys.exit(main())
