"""`--require-engine <sha>`: the compile checks the INSTALLED kgspin-core, whose install records the sha it was installed
from (an install from a git URL writes it to the distribution's `direct_url.json`), and refuses any other. It never looks
for a checkout on disk, so it works wherever kgspin-core is installed from its repository.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.v63 import compile_v63 as C  # noqa: E402

ABSENT = "0" * 40


@pytest.fixture
def no_pins(monkeypatch):
    monkeypatch.setattr(C, "PINS_FILE", None)
    monkeypatch.delenv(C.CORE_PINS_ENV, raising=False)
    monkeypatch.setattr(C, "REQUIRE_ENGINE", None)


INSTALLED = "a" * 40


class _Dist:
    """A stand-in installed distribution whose `direct_url.json` is the given text (None: the file is absent)."""

    def __init__(self, direct_url):
        self._text = direct_url

    def read_text(self, name):
        return self._text if name == "direct_url.json" else None


def _installed(monkeypatch, direct_url):
    from importlib import metadata
    monkeypatch.setattr(metadata, "distribution", lambda name: _Dist(direct_url))


def _git_install(sha):
    return ('{"url": "https://github.com/kgspin/kgspin-core.git", '
            '"vcs_info": {"vcs": "git", "requested_revision": "v0.3.0", "commit_id": "%s"}}' % sha)


def test_a_required_engine_is_the_installed_one_when_its_install_recorded_that_commit(no_pins, monkeypatch):
    """`--require-engine` reads the installed kgspin-core, not a checkout path, so it works for a public reader."""
    _installed(monkeypatch, _git_install(INSTALLED))
    monkeypatch.setattr(C, "REQUIRE_ENGINE", INSTALLED)
    assert C._engine_src() is None
    monkeypatch.setattr(C, "REQUIRE_ENGINE", INSTALLED.upper())
    assert C._engine_src() is None


def test_a_required_engine_takes_precedence_over_a_pin_file(no_pins, monkeypatch, tmp_path):
    (tmp_path / "pins.yaml").write_text("[]\n", encoding="utf-8")
    monkeypatch.setenv(C.CORE_PINS_ENV, str(tmp_path / "pins.yaml"))
    monkeypatch.setattr(C, "_pinned_core_src", lambda pins_file: Path("/pinned/src"))
    _installed(monkeypatch, _git_install(INSTALLED))
    monkeypatch.setattr(C, "REQUIRE_ENGINE", INSTALLED)
    assert C._engine_src() is None


def test_MUST_FAIL_a_required_engine_at_another_commit_is_refused(no_pins, monkeypatch):
    _installed(monkeypatch, _git_install(INSTALLED))
    monkeypatch.setattr(C, "REQUIRE_ENGINE", ABSENT)
    with pytest.raises(C.CompileError, match=r"installed kgspin-core is at aaaaaaaaaaaa, not 000000000000"):
        C._engine_src()


def test_MUST_FAIL_a_required_engine_with_an_install_that_recorded_no_commit_is_refused(no_pins, monkeypatch):
    monkeypatch.setattr(C, "REQUIRE_ENGINE", INSTALLED)
    for direct_url in (None, '{"url": "file:///src/kgspin-core", "dir_info": {"editable": true}}'):
        _installed(monkeypatch, direct_url)
        with pytest.raises(C.CompileError, match="records no commit"):
            C._engine_src()


def test_MUST_FAIL_a_required_engine_with_no_kgspin_core_installed_is_refused(no_pins, monkeypatch):
    from importlib import metadata

    def absent(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "distribution", absent)
    monkeypatch.setattr(C, "REQUIRE_ENGINE", INSTALLED)
    with pytest.raises(C.CompileError, match="records no commit"):
        C._engine_src()


def test_with_neither_option_the_installed_engine_is_used(no_pins):
    assert C._engine_src() is None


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
