"""The archive is immutable and additive — pinned, not merely asserted.

CEO ruling, program amendment r6: "every schema version lives permanently in
the directory; new versions ADD files, never replace." A rule stated only in
prose is a rule that gets broken by someone in a hurry, so the frozen
reconstruction is pinned by content hash and the archive's shape is checked
structurally.

sprint-ws-d-schema-resurrection-20260825, program plan D2.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

ARCHIVE_DIR = REPO_ROOT / "references" / "schemas"

#: Every SUPERSEDED archive, pinned by content hash.
#:
#: This is the whole enforcement of "read-only history". If one of these fails,
#: the file changed — and the only correct response is to restore it, never to
#: update the pin. Rewriting an archived version changes, retroactively, what
#: every artifact already stamped with that version MEANT.
#:
#: THE LIFECYCLE, which is the thing to understand here: exactly one archive is
#: CURRENT at a time (the one `SCHEMA_V2` names). The current one is
#: regenerated and byte-compared by tests/test_schema_export_reproducible.py,
#: because it must track its inputs. Every other one is frozen here, because it
#: must NOT. A version bump moves an archive from the first regime to the
#: second — and the entry below is how that move is made explicit rather than
#: implied.
FROZEN_ARCHIVES: dict[str, str] = {
    #
    # NEW: top-level `identity_resolution` (TUNABLE) and `relationships.<REL_NAME>.seats` (no
    # default); `compiled_shape` v3 with two `core_status: pending` rows. No slot removed.
    "v6.3.19.yaml": "2c7ba22031aed3b0a65b3d70aaa5d73f597c93cee23ba3ba92f7c17f98589b5d",
    "v6.3.20.yaml": "500e9a66da7f302452269a4e78949c9af88b425d88423458a9984996c419217f",
    "v6.3.21.yaml": "c7086cb4b1313d37214f8a961d1131f20b92cd3bd2005a839f1f89eb7027fced",
    "v6.3.22.yaml": "ac2a3e4c2975ad7844773a5cb6926108dbdad5a346cbebc1ec5d1f7886108390",
    # `tuning_mode:` on every TUNABLE slot, the `tuning_mode_contract:` header, and two
    # BOOTSTRAP_ONLY stamp groups under identity.provenance (calibration, sensitivity); no slot
    # removed, no surface moved.
    "v6.3.23.yaml": "82ac027f4cef54049de12983cb99b6b53ba4c5da6d17958c043a79892365edb3",
    # NEW: `ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.surface_policy` (TUNABLE, policy) and the
    # BOOTSTRAP_ONLY top-level `compound_formation` block; compiled_shape v3 -> v4; no slot removed.
    "v6.3.24.yaml": "ffbdd3668ac4c9f9493991530943671862106b5a0bb1094b209de93bbec7882c",
    # compiled_shape v4 -> v5; no slot removed.
    "v6.3.25.yaml": "7515169f03e6c77775379853feef5f53292e7dc3f8a55623fd0fe8e9920de640",
    "v6.3.26.yaml": "071f3de0d63f70823d4f16a94ca665654609ff3eb5a94a22d69fd5feeed22e94",
    "v6.3.27.yaml": "d1dabc462e9a09c9782e6b6945eb99b061bca89513745a06e9e3fd92b31a6f14",
    # `…symmetric` (the schedule 6.3.27 declared, moved into `legacy_key_index.deprecated`); compiled_shape unchanged.
    "v6.3.28.yaml": "351b0fc10cd4f1740eaf741ef999f82c6b890bfc4e86624bdeb5ce826adde5a6",
    # compiled_shape v5 -> v6 (+ `ner_models`, core_status pending).
    "v6.3.29.yaml": "4a68d8e164b53b01e9b92b4418327ab25838768a5c6208131caf2cf8b88a8c18",
    # compiled_shape unchanged.
    "v6.3.30.yaml": "3b4e4a3f1cff861c4fa0a72e059460a259fc203f444fec8e77ac2589545b2a3d",
    "v6.3.31.yaml": "89c5347a3eba182622c79656a8caa1e844ac803518753c20eb5761c497ed1a7a",
    # RESTATED: ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.master_data BY SNAPSHOT HASH (@sha256-<64 hex> | @current, resolved
    # at compile into compile_provenance.master_snapshots). No slot added or removed; compiled_shape unchanged.
    "v6.3.32.yaml": "d47aa59e8cf710c59a0487a0e7c96a8333000133d40d5e6f913a92315a08f347",
    "v6.3.33.yaml": "9ef2afba69cc763745082a41001ef026115896ce59f7ba3703e35ad3778b12bd",
    "v6.3.34.yaml": "6588d0e936ba4d836e77b0a8b05a5a3ffdb6c1f3e4af8d09b816778df591fcaf",
    # evidence_weights (TUNABLE calibrated, five producers, {value [0, 1], lineage}); AMENDED: confidence_floor gains the
    # `{mass}` collapse shape, the per-source map SUPERSEDED (legal). compiled_shape unchanged (v8).
    "v6.3.35.yaml": "817bf3214346adec6d96627286ce92a5a73d55386854b0d7492aa350a06e4104",
    "v6.3.36.yaml": "701959f1bff022952d5a31e5cada1a068b721f3b62c45ee714f2c40d49649383",
    "v6.3.37.yaml": "a785395c99ec47ae65a688ef10772d320b7fb3aabadc8f975abbf4654bb1240f",
    "v6.3.38.yaml": "ca5baee0ffb5b4415346ba09b57a1e30dd2ef8b4ccf106c465bf94862a9eeef6",
    "v6.3.39.yaml": "578d4eaf656362ea5baac306fabc2ce406cb0816a35bcb5bb07276cc5b7d54f1",
    "v6.3.40.yaml": "b020d1f7d48cd71d32b4ed524fbe20e2cdd58fbee31ded437830051e18dea739",
    "v6.3.41.yaml": "d592784a208fd9c50a23e47dee7c6b31d301b90a49aaf3649b722cb7971d5217",
    # list_expected_value`, `minimum_members: 3`), the TUNABLE bundle slot `list_vote.min_margin` (bootstrap 0.4),
    # `minimum_settled_siblings` retired, the `composition_contract:` header; no landed instance's bytes move.
    "v6.3.42.yaml": "f5a742c896d8ae7e3f7d881dbf3d42b7ba27672b18ffe548d06e0e59d1914fed",
    "v6.3.43.yaml": "d0326d35858b17823bc5f23151d705a83879b5272a5eb7687397a703a53a9be4",
    "v6.3.44.yaml": "ae4e4756103eaa2a3427bea3e6bceadbbcf697d3c84da80721ffe7cc53223322",
    "v6.3.45.yaml": "76e28e959cde3c2284bba7437c8cf981071a12b20a60fdfb30e89602b65cf049",
    # no default); content-free migration step; no landed instance's bytes move.
    "v6.3.46.yaml": "b145b9b2d1d0eceb61838ce2e2fa9aa2e0601227738ddb34e36a53eb106dc7db",
    "v6.3.47.yaml": "f383c16663d443f74400005f3158ec58a0fe785a0ef499af342c89b7c8f6e482",
    "v6.3.48.yaml": "a7f61000724243e514388570c16d8d91d216342ec2746838210a105a37deeb13",
    # Archived 2026-11-22 by scripts/schema/archive_v63_dictionary.py: the publication REISSUE of v6.3.21 (a
    # 4-part version `<archived>.<n>`). Content-identical to v6.3.21 (every slot, default, surface and type
    # equal); only note text differs. No tuning line pins it; the published example bundle does.
    "v6.3.21.1.yaml": "6b5b84669649a9b25d4fa68ded04548f1f45951cab63069b6af563558d2925ac",
    #
    # `compiled_shape` v2: the row `linguistic_pack.attributes` (core_status: pending) — the
    # compiled artifact carries pack block attributes; no slot moves.
    "v6.3.18.yaml": "e57f1771e55bd04d89c0e1bbd0ae28a1f945e84c1a2a03d57b0915f787301e20",
    #
    "v6.3.17.yaml": "90d045f546d2009eec36e313c8408111d9e7c5e8a91169f2478e1264b7ef0f5d",
    #
    # `formation.clause_subject_precedence` + `formation.claim_precedence` (schema defaults;
    # core RR-B2-1, ruled text adopted verbatim); `colon_header_table_rows` joins the keyed
    # sibling recognisers, each with a `definitions:` record naming what it serves (RR-B2-2 (a)).
    "v6.3.16.yaml": "7b51bf4dd6084eedee69a626e28d9086f17b592a36cd1ad9c180eea62626d5cd",
    #
    # `sibling.applies_when` widened and KEYED (type_source / self_vote / recognisers / shapes);
    "v6.3.15.yaml": "dccd730b270061f25f259c7c4e42951dea9a08d76495f2e6d7263eb269e169e9",
    #
    # `sections.<SECTION_NAME>.key_value_templates` (BOOTSTRAP_ONLY; refused below with
    # `validator.sections.<SECTION_NAME>.key_value_templates.undeclared`) and the
    # `required_pack_blocks` header (`corporate_suffixes`, inlined at 6.3.14+ only).
    "v6.3.14.yaml": "56df9917f0d4bc39f22613a2e89cdd960f722dfe926a55f6a6040c8b7d5266cf",
    #
    "v6.3.13.yaml": "b1b9a15660a0fc173f97579b40481742f590e65b29f93b1e873f5b5a17a0151f",
    #
    "v6.3.12.yaml": "f10b8cb9edaa9c7713fd53ab55c99ca65fb556832ecbb9a8f8bf8d0e203a79e1",
    #
    "v6.3.11.yaml": "07c3d6d5ce2200644a42b6479e6ec9e8e1622195742c5881986e05f9784e7997",
    #
    # ONE closed vocabulary moves: `relationships.<REL_NAME>.formation.
    "v6.3.10.yaml": "e52439997d8b4dfaa38633e020803edfa6173dbc42dd9a9c137170f2d7b1d237",
    #
    # PURELY ADDITIVE over v6.3.8, and it is the narrowest version on the line:
    # it widens ONE slot's legal shape and adds ONE dictionary header. Nothing is
    # retracted, nothing is renamed, `legacy_key_index:` is v6.3.8's carried
    # forward verbatim and unextended, and every v6.3.8 instance is a legal
    # v6.3.9 instance unchanged.
    #
    # IT ADDS: the MAP FORM of `relationships.<REL_NAME>.confidence_floor`, keyed
    # by the rel-evidence SOURCE that formed the edge
    # (`model_proposal` / `cue_claim` / `anchor`, each cell TUNABLE in its own
    # right), with the SCALAR staying legal and applying to every source; and the
    # `relationship_floor_defaults:` dictionary header carrying the bootstrap per
    # source (`model_proposal` 0.5, `cue_claim` 0.3, `anchor` 0.0) with the
    # per-PREDICATE exception `holds_position_at.model_proposal` 0.3.
    #
    #
    # The SOURCE IDS are core's, read at compile from
    # references/contracts/core-evidence-families.json -> relationship_sources;
    # the three in the header are a transcription the tests compare.
    #
    # `references/schemas/v6.3.9.surface.json` is NOT pinned here, for the same
    # reason v6.3.5's through v6.3.8's are not: it is a RENDER of this dictionary
    # rather than frozen history.
    "v6.3.9.yaml": "137b49157bee8380aa59388eb9c41cbd4ad0636e767d9d2fbb9e43f7549368b8",
    #
    # THE FIRST VERSION ON THIS LINE THAT IS NOT ADDITIVE IN ITS SLOTS. It
    # RETRACTS two that v6.3.7 shipped one week earlier —
    # `ontology.<SPACY_TYPE>.<DOMAIN_TYPE>.anchors[].assert.definitive` and
    # `...anchors[].trigger` — and records both in `legacy_key_index.deprecated:`
    # with `under:` scoping and in a new `role_contract.retracted:` section, so
    # an author of a week-old instance gets the RULING rather than `unknown key`.
    # The role vocabulary is `assert` alone, with no fields and no combinations.
    #
    # `relationships.<REL_NAME>.confidence_floor` (0.5, the per-EDGE admission
    # floor, not the per-type one of the same name);
    # `relationships.<REL_NAME>.status` (`active` | `deferred`, the recall
    # DISCLOSURE the 2026-07-19 ratified bridge contract needs); and
    # `relationships.<REL_NAME>.cues.tokens[].ref`, the pack-list cue spelling the
    # retracted `trigger` role moves to. `evidence_family_defaults:` becomes the
    # bootstrap weight for ALL NINE families in core's receipt, each carrying
    # `scope:` — and every one of them is `every_type`, which retires the
    # compiler's fill: the bootstrap writes the cell and an instance that omits
    # one is REFUSED by name.
    #
    # `references/schemas/v6.3.8.surface.json` is NOT pinned here, for the same
    # reason v6.3.5's through v6.3.7's are not: it is a RENDER of this dictionary
    # rather than frozen history.
    "v6.3.8.yaml": "670f9b4ffd184e952d3654503a453d8ec9f3d344fd83acdb1f24dc0b75b60230",
    #
    #
    # `references/schemas/v6.3.7.surface.json` is NOT pinned here, for the same
    # reason v6.3.5's and v6.3.6's are not: it is a RENDER of this dictionary
    # rather than frozen history.
    "v6.3.7.yaml": "d6544e6dffaf6d727907b1bf586fa07b47d3d9be440ec8f0d5de3bccae8335fb",
    # Two new dictionary HEADER keys carry the machine-readable halves:
    # `bind_contract:` (the two CLOSED kind vocabularies, STRUCTURAL) and
    # `evidence_family_defaults:` (the `role` bootstrap weight the compiler
    # fills). Asserted slot by slot in tests/test_v636_bind_slot.py, which also
    # pins archive == design source.
    #
    # `references/schemas/v6.3.6.surface.json` is NOT pinned here, for the same
    # reason v6.3.5's is not: it is a RENDER of this dictionary rather than
    # frozen history, and pinning a render by sha would make a change to the
    # RENDERER indistinguishable from a change to the archive it renders.
    #
    #
    #
    # A SECOND append to a frozen archive should be a new schema version, not a
    # second entry in this comment.
    "v6.3.6.yaml": "fbe4a423b37042190282a3da39404e05228e59113af622a74d47a5db22a08727",
    #
    # `references/schemas/v6.3.5.surface.json` is NOT pinned here and should not
    # be: it is a RENDER of this dictionary, not frozen history, and
    # test_schema_v635_surface.py re-renders it and compares bytes. Pinning a
    # render by sha would make a change to the RENDERER indistinguishable from a
    # change to the archive it renders. (The glob below reads `v*.yaml`, so the
    # export is outside this regime by construction rather than by omission.)
    "v6.3.5.yaml": "1363a350a880a91a16657c131fdedb47a2a0223dda1d6304ede34a4fbca3f238",
    "v6.3.4.yaml": "aea9b4c486e273d60d0239ad007f08606f1a3a46e75d0f1aea0c5d84ad9a631e",
    "v6.3.3.yaml": "2338c7e046858e85c5bd78dd1caffff96bb4cc6206e13ac4f11ae7c60aa33c38",
    #
    # Frozen from the day it lands, like every v6.3-line dictionary: this line
    # is not the regenerate-and-compare regime, it is the archive. The CURRENT
    # regime belongs to whatever `SCHEMA_V2` names (5.3 today).
    "v6.3.2.yaml": "d95d0ddcd97b8f730166721326dfa9ad2d4547e4983e9437f6710ddca53bd4a0",
    "v6.3.1.yaml": "43ee9802f0449a1c8b27e61abc70e602af5fe6b9c9b17b30f9ec4993298ebcb7",
    "v3.1.yaml": "015b7384486af1c66e6c921ac57efc5141691be78907ad4946ffff967381cdae",
    # Issued by scripts/schema/export_schema.py, 2026-08-25 (WS-D); frozen the
    # same day when WS-D-beta issued v4.1. v4 is not regenerable any more: the
    # exporter now emits layer markers, so re-running it against v4 would
    # produce a document v4 never was.
    "v4.yaml": "37dc4091bdc355bcaca8228acde6445bd7437b9cf3e2ad72d5036e53f6595c87",
    "v4.1.yaml": "6baf9d1c6bf40b6fd9d02be5d3a9f26162a51e21be059c86231040efb2098658",
    # Issued 2026-08-25; frozen 2026-08-27 when the v5 naming wave landed and
    # v5.yaml became current. v4.2 is the last of the v4 line — the additive
    # era before the renames.
    "v4.2.yaml": "625f8ae686a2dd092a2819a4f6c83fbf918166657a8d64a8154339fe454452bf",
    # Issued 2026-08-27 and superseded the same day by v5.1. ISSUED INCOMPLETE
    # — eight authored-but-unmodelled keys carried no declaration and a
    # consuming probe correctly refused to derive against it. Frozen UNCHANGED
    # rather than corrected in place: what v5 said is what v5 said, and the
    # refusal is part of the record.
    "v5.yaml": "3f253eeb5e277e3e40e66a755fca2f5c45c75812e58807713caa95a14eb7ef4d",
    "v5.1.yaml": "fccb20d531f49ee961ea347fe127844d5c6a2205e7774cde7e4eca82d9477cdf",
    # Issued 2026-08-27, superseded the same day by v5.3, which declares the
    # pre-sectional header block. Placement only — v5.2's field, layer and
    # section content is unchanged in 5.3.
    "v5.2.yaml": "d11caed40a02d2c17649d23728c36b6fb7faae236e07f8e23f314af9bedfd59c",
    # The v5 naming wave's coordinating declaration. NOT a schema — it carries
    # no field table — so it never enters the regenerate-and-compare regime and
    # is frozen from the day it lands. Lanes implement against it; a
    # coordination document that moved under them would be worse than none.
    "v5-declaration.yaml": (
        "7a09ffa9b46763066917dbd093f1305073252220d83a01392937c0151e82d414"
    ),
}

#: Artifacts in the archive that are NOT bundle-authoring schemas. They are
#: versioned and immutable like everything else on the shelf, but they have no
#: field table, so the "exactly one is current" rule does not apply to them.

#: Kept as a name because the v3.1 reconstruction tests below reference it.


def test_the_current_archive_is_not_frozen() -> None:
    """The lifecycle, asserted rather than assumed.

    The current version must NOT be in the frozen set — it is regenerated and
    byte-compared against its inputs instead. A version that is both frozen and
    regenerated is a contradiction that would surface as a confusing double
    failure the first time an input moved.
    """
    from kgspin_interface.version import SCHEMA_V2

    assert f"v{SCHEMA_V2}.yaml" not in FROZEN_ARCHIVES, (
        f"v{SCHEMA_V2}.yaml is the CURRENT schema and must not be pinned as "
        "frozen history. Remove it from FROZEN_ARCHIVES; "
        "test_schema_export_reproducible.py covers the current version."
    )


def test_every_archive_is_either_current_or_frozen() -> None:
    """No archive may sit in neither regime.

    An archive that is not the current version and not pinned is one nobody
    would notice being edited — which is the exact failure this directory
    exists to prevent, reintroduced one level up.
    """
    from kgspin_interface.version import SCHEMA_V2

    current = f"v{SCHEMA_V2}.yaml"
    unaccounted = sorted(
        p.name
        for p in ARCHIVE_DIR.glob("v*.yaml")
        if p.name != current and p.name not in FROZEN_ARCHIVES
    )
    # Non-schema artifacts are covered by FROZEN_ARCHIVES like everything else;
    # they simply can never be the `current` one.
    assert not unaccounted, (
        f"archive file(s) neither current nor frozen: {', '.join(unaccounted)}. "
        "Add each to FROZEN_ARCHIVES with its sha256 and the sprint that issued "
        "it."
    )


def test_archive_holds_one_file_per_version_and_nothing_else() -> None:
    stems = sorted(p.name for p in ARCHIVE_DIR.glob("*.yaml"))
    assert stems, "the schema archive is empty"
    for name in stems:
        assert name.startswith("v") and name.endswith(".yaml"), (
            f"{name} is not a v<version>.yaml archive entry. The archive holds "
            "versioned artifacts and nothing else; put prose in README.md."
        )


def test_every_archived_version_declares_the_version_its_filename_claims() -> None:
    """Filename and content must agree — the loader resolves by filename.

    Covers the declaration too: `v5-declaration.yaml` declares
    `schema_version: 5-declaration`, so the rule holds without an exemption.
    An exemption here would be the first hole in the property that makes this
    directory trustworthy.
    """
    for path in sorted(ARCHIVE_DIR.glob("v*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        expected = path.name[1:-5]
        assert doc["schema_version"] == expected, (
            f"{path.name} declares schema_version={doc['schema_version']!r}. "
            "A filename that disagrees with its content is worse than no "
            "archive: the loader resolves by filename."
        )


AS_OF_FIELDS: dict[str, str] = {
    "fields.<name>.consumption_as_of_reconstruction.read_site_count": (
        "read from kgspin-core's LIVE read-site registry. The archive itself "
        "carries the caveat — 'Dated <reconstruction date>, NOT dated to version "
        "3.1' — so the file already declares this value as-of. It moves whenever "
        "core gains or loses a read site, which has nothing to do with 3.1."
    ),
    "relationship_to_current.fields_added_since_3_1": (
        "computed against the CURRENT kgspin-interface Bundle, so it grows with "
        "every field the interface adds. `cross_hub_linking_prompt` appearing "
        "here is the 0.19.0 -> 0.41.0 bump (BUG-316-A), not a change to 3.1."
    ),
}


def test_the_as_of_mask_is_narrow_and_explained() -> None:
    """A mask is a hole unless something holds its edges.

    Two fields, named, each with a reason. Widening this set is how a real drift
    would get hidden, so the count is asserted: adding a third is a deliberate
    act that fails here first.
    """
    assert len(AS_OF_FIELDS) == 2, (
        "AS_OF_FIELDS changed. Every entry suspends byte-equality for part of a "
        "frozen archive — adding one needs a ruling, not a commit."
    )
    for field_path, reason in AS_OF_FIELDS.items():
        assert len(reason) > 80, f"{field_path}: reason too thin to justify a mask"


# --- the v5 declaration ----------------------------------------------------


