"""THE PACK RELEASE ARCHIVE — resolve the release an instance PINS.

WHAT PROBLEM THIS SOLVES, measured. The pack was ONE MUTABLE FILE with ONE
version. Every landed instance pins an EXACT release (`linguistic/en@6.1.0`), and
since FLEET-ADR-095 every compiled artifact EMBEDS the pack's tokens and digests
them. So the first governed pack landing that moved the version — the two
determiner blocks of 2026-09-12, `6.1.0 -> 6.2.0` — broke **sixty** compiles at
once with

    PIN MISMATCH: the instance pins '6.1.0' and this compile was handed pack '6.2.0'

and four more artifacts stopped reproducing from their own inputs. Not one of
those instances had changed. The pin was right to refuse and the refusal was
useless, because there was nothing else to compile against: the release the
instance named no longer existed anywhere.

THE FIX IS THE ONE A FROZEN ARTIFACT ALREADY IMPLIES. A frozen artifact
reproduces from its frozen inputs, and the pack is an input — so the pack is
archived PER RELEASE and a compile reads the release the instance NAMES:

    references/common/en-linguistic-v6.1.0.yaml   the bytes of release 6.1.0
    references/common/en-linguistic-v6.2.0.yaml   the bytes of release 6.2.0
    references/common/en-linguistic-v6.yaml       THE LATEST POINTER

CTO ruling 2026-09-12, option (1) of four, taken in the sprint that found it.

`en-linguistic-v6.yaml` IS A COPY AND NOT A SYMLINK, stated because the
difference matters to `git`, to `shasum` and to every reader: a symlink is a
promise a checkout on another filesystem may not keep, and a copy whose bytes are
asserted equal to the release it points at is a promise a test can hold. The
assertion lives in `tests/test_pack_release_archive.py`.

RESOLUTION IS THE PIN'S OWN GRAMMAR and nothing new:

    `linguistic/en@6.1.0`  EXACT  -> `en-linguistic-v6.1.0.yaml`
    `linguistic/en@6`      MAJOR  -> the latest pointer
    no pin / no @version          -> the latest pointer, and `_check_pin` warns

A PIN NAMING A RELEASE WITH NO FILE IS NOT SILENTLY DOWNGRADED. It resolves to
the latest and `compile_v63._check_pin` then refuses by name, which is what it
did before this module existed — the archive adds releases, it never softens the
pin. That is the one behaviour a reader has to be sure of: this module cannot
turn a mismatch into a pass.
"""

from __future__ import annotations

import re
from pathlib import Path

#: The release-file spelling. `en-linguistic-v<version>.yaml` beside the latest
#: pointer, in the same directory, because a pack release is the same artifact at
#: a different version and splitting them across directories would make "which
#: packs exist" a question about the filesystem layout.
NAME = "{stem}-v{version}.yaml"

#: `<stem>-v<major>.yaml` — the LATEST pointer, and the shape every instance and
#: every test already names. Matched so `stem_of` can recover `en-linguistic`
#: from it without being told.
_LATEST = re.compile(r"^(?P<stem>.+)-v(?P<major>\d+)\.yaml$")
_RELEASE = re.compile(r"^(?P<stem>.+)-v(?P<version>\d+\.\d+\.\d+)\.yaml$")


def pinned_version(pin: str) -> str:
    """The version an instance's `identity.linguistic_pack` names, or ""."""
    pin = str(pin or "")
    if "@" not in pin:
        return ""
    return pin.partition("@")[2].strip()


def is_exact(version: str) -> bool:
    """Three dotted numbers. A major pin (`6`) accepts any 6.x and is not one."""
    parts = str(version or "").split(".")
    return len(parts) == 3 and all(p.isdigit() for p in parts)


def stem_of(pack_path: Path | str) -> str:
    """`en-linguistic` from either spelling of the filename."""
    name = Path(pack_path).name
    for pattern in (_RELEASE, _LATEST):
        match = pattern.match(name)
        if match:
            return match.group("stem")
    return Path(pack_path).stem


def release_path(pack_path: Path | str, version: str) -> Path:
    """Where release `version` lives, beside the pack the caller named."""
    pack_path = Path(pack_path)
    return pack_path.parent / NAME.format(stem=stem_of(pack_path), version=version)


def rd_candidate(pack_path: Path | str, pin: str, domain_version: str) -> Path | None:
    """The UNRATIFIED pack candidate an R&D instance pins, or None.

    ADDED 2026-09-24 (sprint-rdf-companion-genre-footer-glyph-copulas-candidates-20260924). An R&D
    instance (`<semver>-rd…`, `scripts/v63/rd_emit.py`) may pin a pack version that exists only as a
    candidate under `candidates/` beside the archive (`scripts/v63/pack_candidate.py`). This names
    that file so the guards that demand "every pin resolves to an archived release" can exempt
    EXACTLY that case and nothing else: a seed of record pinning an unarchived version still fails
    them. `resolve` does NOT use it — a compile of an R&D instance is handed the candidate's path by
    its emitter, and the pin check then passes on the candidate's own version.
    """
    from .rd_emit import RD_VERSION  # lazy: rd_emit imports migration, not this module

    version = pinned_version(pin)
    if not (is_exact(version) and RD_VERSION.match(str(domain_version or ""))):
        return None
    path = Path(pack_path).parent / "candidates" / NAME.format(stem=stem_of(pack_path),
                                                               version=version)
    return path if path.is_file() else None


def resolve(pack_path: Path | str, pin: str) -> tuple[Path, str]:
    """`(the pack file to compile against, why)`.

    NEVER RAISES and never softens the pin. A pin this archive cannot satisfy
    comes back as the caller's own path with a reason saying so, and
    `compile_v63._check_pin` then refuses exactly as it did before — the archive
    adds releases, it does not add tolerance.
    """
    pack_path = Path(pack_path)
    version = pinned_version(pin)
    if not version:
        return pack_path, "the instance declares no @version; compiled against the pack as given"
    if not is_exact(version):
        return pack_path, (
            f"pin {version!r} is a MAJOR pin and accepts any {version}.x; "
            "compiled against the latest pointer")
    candidate = release_path(pack_path, version)
    if candidate.is_file():
        return candidate, f"pin {version!r} resolved to the archived release"
    return pack_path, (
        f"pin {version!r} names a release this archive does not carry "
        f"({candidate.name}); compiled against the pack as given, and the pin "
        "check decides")


def releases(pack_path: Path | str) -> list[str]:
    """Every archived release beside `pack_path`, oldest first."""
    pack_path = Path(pack_path)
    stem = stem_of(pack_path)
    found = []
    for path in pack_path.parent.glob(f"{stem}-v*.yaml"):
        match = _RELEASE.match(path.name)
        if match:
            found.append(match.group("version"))
    return sorted(found, key=lambda v: tuple(int(p) for p in v.split(".")))


def write_release(pack_path: Path | str, version: str) -> Path:
    """Copy the latest pointer's bytes to its release file. Used by the ratifier.

    BYTE COPY, deliberately: a release file re-serialised from a parsed document
    would differ from the pointer in whitespace nobody chose, and the whole value
    of the archive is that `pack_digest` over the release equals `pack_digest`
    over the bytes that were landed.
    """
    pack_path = Path(pack_path)
    out = release_path(pack_path, version)
    out.write_bytes(pack_path.read_bytes())
    return out
