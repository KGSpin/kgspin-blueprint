"""Which kgspin-core the compile's list layer uses: the installed one by default, or the checkout a pin file names
(`KGSPIN_BLUEPRINT_CORE_PINS`), refused when the pin cannot be honoured. `lint` and `compile` read the engine the same
way; neither has an engine option (the compile's former `--require-engine` was removed so the two commands match).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile as C  # noqa: E402

ABSENT = "0" * 40


@pytest.fixture
def no_pins(monkeypatch):
    monkeypatch.setattr(C, "PINS_FILE", None)
    monkeypatch.delenv(C.CORE_PINS_ENV, raising=False)


INSTALLED = "a" * 40


def test_without_a_pin_file_the_installed_engine_is_used(no_pins, monkeypatch):
    """With the variable unset or blank, no pin file is read, the import path is left as it is (the installed
    kgspin-core is the one imported), and a compile stamps that installed engine into `compile_provenance.engine`."""
    monkeypatch.setattr(C, "_pinned_core_src", lambda pins: pytest.fail(f"read a pin file: {pins}"))
    monkeypatch.setenv(C.CORE_PINS_ENV, "  ")
    before = list(sys.path)
    assert C._import_engine() is None
    assert sys.path == before
    stamp = {"package": "kgspin-core", "version": "9.9.9", "commit": INSTALLED}
    monkeypatch.setattr(C, "_engine_stamp", lambda: dict(stamp))
    compiled = C.compile_instance(ROOT / "examples" / "twowiki.yaml")
    assert compiled.artifact["compile_provenance"][C.ENGINE_KEY] == stamp


class _Dist:
    """A stand-in for an installed distribution: `version`, and the files its install recorded."""
    def __init__(self, version, files):
        self.version, self._files = version, files

    def read_text(self, name):
        return self._files.get(name)


@pytest.mark.parametrize("files, commit", [
    ({"direct_url.json": json.dumps({"url": "git+https://example.invalid/core.git",
                                     "vcs_info": {"vcs": "git", "commit_id": INSTALLED}})}, INSTALLED),
    ({"direct_url.json": json.dumps({"url": "file:///wheel.whl", "archive_info": {}})}, None),
    ({}, None),
], ids=["git-install", "archive-install", "no-direct-url"])
def test_the_engine_stamp_reads_the_commit_from_direct_url_json(monkeypatch, files, commit):
    """An install from a git URL records its commit in the distribution's `direct_url.json` (`vcs_info.commit_id`);
    the stamp carries it, and carries no commit when the install recorded none."""
    from importlib import metadata
    import kgspin_core
    monkeypatch.setattr(metadata, "distribution", lambda name: _Dist("1.2.3", files) if name == "kgspin-core"
                        else pytest.fail(name))
    stamp = C._engine_stamp()
    assert stamp["package"] == "kgspin-core"
    assert stamp["version"] == (getattr(kgspin_core, "__version__", None) or "1.2.3")
    assert stamp.get("commit") == commit


def test_the_pin_file_is_opted_into_by_its_environment_variable(no_pins, monkeypatch, tmp_path):
    """`KGSPIN_BLUEPRINT_CORE_PINS` names the pin file; its kgspin-core entry without `for` is the build pin."""
    pins = tmp_path / "pins.yaml"
    pins.write_text("- {repo: kgspin-core, sha: '%s', for: a test}\n- {repo: kgspin-core, sha: '%s', checkout: %s}\n"
                    % (ABSENT, INSTALLED, tmp_path / "core"), encoding="utf-8")
    seen = []
    monkeypatch.setattr(C, "_checkout_src", lambda sha, checkout=None: seen.append((sha, checkout)) or Path("/c/src"))
    monkeypatch.setenv(C.CORE_PINS_ENV, str(pins))
    assert C._engine_src() == Path("/c/src")
    assert seen == [(INSTALLED, str(tmp_path / "core"))]


def test_MUST_FAIL_a_pin_file_variable_naming_no_file_is_refused(no_pins, monkeypatch, tmp_path):
    monkeypatch.setenv(C.CORE_PINS_ENV, str(tmp_path / "absent.yaml"))
    with pytest.raises(C.CompileError, match="which is not a file"):
        C._engine_src()


def test_MUST_FAIL_a_pin_file_with_no_kgspin_core_build_pin_is_refused(no_pins, monkeypatch, tmp_path):
    pins = tmp_path / "pins.yaml"
    pins.write_text("- {repo: kgspin-core, sha: %s, for: a test}\n" % INSTALLED, encoding="utf-8")
    monkeypatch.setenv(C.CORE_PINS_ENV, str(pins))
    with pytest.raises(C.CompileError, match="no kgspin-core pin in"):
        C._engine_src()


def test_MUST_FAIL_a_pin_whose_checkout_is_not_at_the_pin_is_refused(no_pins, monkeypatch, tmp_path):
    """Without `checkout`, the checkout is `kgspin-core-wt-<first 7 hex>` beside this repository."""
    pins = tmp_path / "pins.yaml"
    pins.write_text("- {repo: kgspin-core, sha: '%s'}\n" % ABSENT, encoding="utf-8")
    monkeypatch.setenv(C.CORE_PINS_ENV, str(pins))
    beside = ROOT.parent / f"kgspin-core-wt-{ABSENT[:7]}"
    with pytest.raises(C.CompileError, match="is not checked out at " + re.escape(str(beside))):
        C._engine_src()


def test_MUST_FAIL_an_installed_package_needs_the_checkout_named(no_pins, monkeypatch, tmp_path):
    """An installed package has no repository to look beside, so a pin without `checkout` is refused there."""
    pins = tmp_path / "pins.yaml"
    pins.write_text("- {repo: kgspin-core, sha: '%s'}\n" % ABSENT, encoding="utf-8")
    monkeypatch.setenv(C.CORE_PINS_ENV, str(pins))
    monkeypatch.setattr(C, "_repository_root", lambda: None)
    with pytest.raises(C.CompileError, match="name the checkout in the pin"):
        C._engine_src()
