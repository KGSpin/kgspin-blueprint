"""Print the package version, read from where it is written: `__version__` in src/kgspin_blueprint/__init__.py.

The release workflow compares this with the tag. pyproject.toml declares the version dynamic (hatchling reads it from the
same line), so this is the only place to read it. tests/unit/test_package_api.py runs this script, so a change to where
the version is written breaks a test instead of the release.
"""
import re
import sys
from pathlib import Path

INIT = Path(__file__).resolve().parents[2] / "src" / "kgspin_blueprint" / "__init__.py"


def package_version(path: Path = INIT) -> str:
    match = re.search(r'^__version__ = "([^"]+)"$', path.read_text(encoding="utf-8"), re.M)
    if match is None:
        raise SystemExit(f"no `__version__ = \"...\"` line in {path}")
    return match.group(1)


if __name__ == "__main__":
    sys.stdout.write(package_version() + "\n")
