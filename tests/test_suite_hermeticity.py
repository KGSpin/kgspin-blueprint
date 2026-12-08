"""The BUG-048 hermeticity guard in `tests/conftest.py` is proven able to FAIL.

A guard observed only passing proves nothing: `exit 0` is also what a guard that watches the wrong
directory returns. So both halves are exercised. The digest detects a change, an added file and a
removed file. And a test that writes a watched tree is failed BY NAME, which is run as a
sub-session over a scratch copy, so the real tree is never touched.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
from pathlib import Path

from tests import conftest

REPO = Path(__file__).resolve().parents[1]


def test_the_digest_sees_an_edit_an_addition_and_a_removal(tmp_path) -> None:
    (tmp_path / "a").write_text("1", encoding="utf-8")
    (tmp_path / "b").write_text("1", encoding="utf-8")
    before = conftest.tree_digest(tmp_path)
    assert conftest.changed(before, conftest.tree_digest(tmp_path)) == []

    (tmp_path / "a").write_text("2", encoding="utf-8")
    (tmp_path / "b").unlink()
    (tmp_path / "c").write_text("1", encoding="utf-8")
    assert conftest.changed(before, conftest.tree_digest(tmp_path)) == ["a", "b", "c"]


def test_flowast_is_watched() -> None:
    assert REPO / "docs" / "architecture" / "flowast" in conftest.WATCHED


def test_a_test_that_writes_a_watched_tree_fails_by_name(tmp_path) -> None:
    """MUST-FAIL control. A throwaway suite runs under a copy of the real conftest, with WATCHED
    pointed at a scratch directory, and one of its tests writes there. That test must be the one
    reported, and its neighbour must pass."""
    watched = tmp_path / "watched"
    watched.mkdir()
    (watched / "MATRIX.md").write_text("pinned\n", encoding="utf-8")
    suite = tmp_path / "suite"
    suite.mkdir()
    guard = (REPO / "tests" / "conftest.py").read_text(encoding="utf-8")
    guard = guard.replace(
        'WATCHED: tuple[Path, ...] = (REPO / "docs" / "architecture" / "flowast",)',
        f"WATCHED: tuple[Path, ...] = (Path({str(watched)!r}),)")
    assert str(watched) in guard, "the WATCHED declaration moved; update this control"
    (suite / "conftest.py").write_text(guard, encoding="utf-8")
    (suite / "test_plant.py").write_text(textwrap.dedent(f"""
        from pathlib import Path
        def test_reader():
            assert Path({str(watched / 'MATRIX.md')!r}).read_text()
        def test_writer():
            Path({str(watched / 'MATRIX.md')!r}).write_text("regenerated\\n")
    """), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--color=no", "-p", "no:cacheprovider",
         "--rootdir", str(suite), str(suite)],
        capture_output=True, text=True, cwd=suite)
    out = result.stdout + result.stderr
    assert result.returncode != 0, out
    assert "ERROR test_plant.py::test_writer" in out, out
    assert "test_reader" not in out.split("short test summary")[-1], out
    assert "MATRIX.md" in out
