"""The ``kgspin-blueprint`` command (also ``python -m kgspin_blueprint``).

    kgspin-blueprint paths                       where the schema archive, packs, genres, flows and examples are
    kgspin-blueprint env                         the same as shell `export` lines (eval "$(kgspin-blueprint env)")
    kgspin-blueprint compile --instance <bundle.yaml> --output <bundle.json> [...]
                                                 compile a bundle (the compiler's own options; `compile --help`)
    kgspin-blueprint lint <bundle.yaml>          lint a bundle against the schema version it declares (the schema
                                                 compile reads; no option names another)
    kgspin-blueprint version                     the package version
"""

from __future__ import annotations

import importlib
import shlex
import sys
from types import ModuleType

import kgspin_blueprint as bp


def _tool(name: str) -> ModuleType:
    """The compiler's module ``name`` (``compile``, ``conformance``): ``kgspin_blueprint.scripts.compiler.<name>`` in
    an installed package, ``scripts.compiler.<name>`` from the checkout root in a source checkout."""
    root = bp.root()
    if root == bp._package_dir():
        return importlib.import_module(f"kgspin_blueprint.scripts.compiler.{name}")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return importlib.import_module(f"scripts.compiler.{name}")


def _paths() -> dict[str, str]:
    return {
        "root": str(bp.root()),
        "schemas": str(bp.schemas_dir()),
        "linguistic": str(bp.linguistic_dir()),
        "genres": str(bp.genres_dir()),
        "flows": str(bp.flows_dir()),
        "pipelines": str(bp.pipelines_dir()),
        "examples": str(bp.examples_dir()),
    }


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0 if args else 2
    cmd, rest = args[0], args[1:]
    if cmd == "version":
        print(bp.__version__)
        return 0
    if cmd == "paths":
        for key, value in _paths().items():
            print(f"{key:<11} {value}")
        return 0
    if cmd == "env":
        for key, value in bp.environment().items():
            print(f"export {key}={shlex.quote(value)}")
        return 0
    if cmd == "compile":
        return _tool("compile").main(rest)
    if cmd == "lint":
        return _tool("conformance").main(rest)
    print(f"kgspin-blueprint: unknown command {cmd!r}\n\n{__doc__.strip()}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
