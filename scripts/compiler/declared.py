"""The keys a bundle may write, as the engine's loader reads them: the schema's rows as one tree.

The compiler refuses a source key the schema does not declare (`scripts/compiler/conformance.py`, `key.undeclared`); the
engine refuses the same key in a compiled bundle, from this tree (`kgspin_core.capabilities.declared_keys`).

    python -m scripts.compiler.declared       prints the engine's table for the current schema
"""

from __future__ import annotations

from typing import Any

from . import adornments, dictionary, schema_floor, shapes

#: the key of every entry of a token list; the others are the schema's `entry_adornments`
_ENTRY = ("tokens",)


def tree(version: str) -> dict[str, Any]:
    """A mapping's declared keys (`*`: a name the bundle chooses), of one record where the value is a list of them; None
    for a value whose inside the schema does not list."""
    root = dictionary.load(schema_floor.archive_for(version))
    retired = dictionary.retired_paths(root)
    sugars = root.entry_adornments.get("sugars") or {}

    def keys(names) -> dict[str, None]:
        return dict.fromkeys(sorted(names))

    def of_map(node: dictionary.Node) -> dict[str, Any]:
        records = shapes.map_value_records(node.value)
        cell = keys(set().union(*records)) if records else None
        name = shapes.map_key_list(node.value)
        return dict.fromkeys(root.key_lists[name], cell) if name else {"*": cell}

    def leaf(node: dictionary.Node) -> Any:
        if (listed := shapes.record_keys(node.value)) is not None:
            return keys(listed)
        if (listed := shapes.element_record_keys(node.value)) is not None:
            return keys(listed)
        return of_map(node) if shapes.is_open_map(node.value) else None

    def below(node: dictionary.Node) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if kind := adornments.kind_of(node.path):
            out = keys({*_ENTRY, *sugars[kind]})
        for name, child in node.children.items():
            if child.path not in retired and not child.schema_default:
                entries = adornments.kind_of(child.path)
                out["*" if child.is_wildcard else name] = below(child) if child.children or entries else leaf(child)
        return {**of_map(node), **out} if shapes.is_open_map(node.value) else out

    return below(root)


def _written(node: Any, indent: int, room: int) -> str:
    """The tree as Python text: a mapping on one line where it fits, one key a line where it does not."""
    if not isinstance(node, dict) or len(repr(node)) <= room:
        return repr(node)
    pad = " " * (indent + 4)
    return "{\n" + "".join(f"{pad}{key!r}: {_written(child, indent + 4, 114 - indent - len(repr(key)) - 3)},\n"
                           for key, child in node.items()) + " " * indent + "}"


def engine_table(version: str) -> str:
    """The engine's `KEYS`, as its module writes them."""
    return "KEYS: Mapping[str, Any] = " + _written(tree(version), 0, 0) + "\n"


if __name__ == "__main__":
    print(engine_table(schema_floor.available()[-1]), end="")
