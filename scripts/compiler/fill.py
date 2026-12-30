"""Write the starting value of every required setting a bundle source or a flow leaves out.

    python -m scripts.compiler.fill FILE.yaml [...] [--check]

This is the bootstrap's fill step. The compiler refuses a bundle that leaves out a required setting and the engine
refuses a flow that does; neither supplies a value. This tool writes the missing ones into the SOURCE, so that a
person can read and change them.

It holds no value of its own. A bundle setting's value is the `bootstrap:` of its row in the schema
(`scripts/compiler/required.py` finds the rows); a flow step setting's is the `bootstrap` of its entry in the engine's
capability registry. Text is inserted; nothing already in the file is changed, so comments and order stay as they are.
`--check` writes nothing and exits 1 when something is missing. A bundle at an older schema is refused (exit 2): its
version line is changed first.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Iterable

import yaml

#: the longest line written
WIDTH = 118

Edit = tuple[tuple, Any]                      # (path of keys and list positions, value)


def flow_edits(doc: dict) -> list[Edit]:
    """Every required step setting the flow leaves out, with its starting value."""
    from kgspin_core.capabilities.registry import CAPABILITIES

    out: list[Edit] = []
    for i, step in enumerate(doc.get("flow") or ()):
        cap = CAPABILITIES.get(str((step or {}).get("step")))
        for spec in (cap.knobs.values() if cap else ()):
            if spec.name not in step and (spec.required or spec.required_with in step) and spec.bootstrap is not None:
                out.append((("flow", i, spec.name), spec.bootstrap))
    # a step's `*_floor` / `*_threshold` is named in the file's threshold hierarchy
    chain = (doc.get("thresholds") or {}).get("threshold_hierarchy") or []
    new = [n for n in dict.fromkeys(str(p[-1]) for p, _ in out) if n.endswith(("_floor", "_threshold")) and n not in chain]
    return out + ([(("thresholds", "threshold_hierarchy"), [*chain, *new])] if new else [])


def edits(doc: dict) -> list[Edit]:
    if isinstance(doc, dict) and isinstance(doc.get("flow"), list):
        return flow_edits(doc)
    from . import required, schema_floor
    if (found := schema_floor.problem(doc)) is not None:
        raise ValueError(f"{found[0]}: {found[1]}. Set the bundle's version line first; this step writes what that "
                         "schema asks for")
    return required.edits(doc)


def _end(node: yaml.Node) -> int:
    """Where the node's own text ends: a block collection's end mark runs on over the comments after it."""
    if isinstance(node, yaml.CollectionNode) and not node.flow_style and node.value:
        last = node.value[-1]
        key, value = last if isinstance(last, tuple) else (last, last)
        return max(_end(key), _end(value)) if value.end_mark.index >= key.end_mark.index else _end(key)
    return node.end_mark.index


def _child(node: yaml.Node, key: Any) -> yaml.Node | None:
    if isinstance(node, yaml.SequenceNode):
        return node.value[key]
    return next((v for k, v in node.value if k.value == str(key)), None) if isinstance(node, yaml.MappingNode) else None


def _inline(value: Any) -> str:
    return yaml.safe_dump(value, default_flow_style=True, sort_keys=False, allow_unicode=True, width=10 ** 6
                          ).removesuffix("\n").removesuffix("\n...")


def _line(indent: int, key: Any, value: Any) -> str:
    """`key: value` on one line, a long flow mapping broken after its commas."""
    head = f"{' ' * indent}{_inline(key)}: "
    if not (isinstance(value, dict) and len(head) + len(_inline(value)) > WIDTH):
        return head + _inline(value) + "\n"
    lines, start = [head + "{"], " " * (len(head) + 1)
    for i, (k, v) in enumerate(value.items()):
        piece = _inline({k: v})[1:-1] + ("}" if i == len(value) - 1 else ",")
        if len(lines[-1]) + len(piece) + 1 > WIDTH:
            lines.append(start + piece)
        else:
            lines[-1] += piece if lines[-1].endswith("{") else " " + piece
    return "\n".join(lines) + "\n"


def _block(new: dict, indent: int) -> str:
    out = ""
    for key, value in new.items():
        nested = isinstance(value, dict) and any(isinstance(v, dict) for v in value.values())
        out += f"{' ' * indent}{_inline(key)}:\n" + _block(value, indent + 2) if nested else _line(indent, key, value)
    return out


def write(text: str, changes: Iterable[Edit]) -> str:
    """`text` with every change inserted. Each goes to the end of the deepest mapping of its path that exists."""
    root = yaml.compose(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    pending: dict[int, tuple[yaml.MappingNode, dict]] = {}
    for path, value in changes:
        node, i = root, 0
        while i < len(path) - 1 and isinstance(found := _child(node, path[i]), yaml.CollectionNode):
            node, i = found, i + 1
        if not isinstance(node, yaml.MappingNode) or (found := _child(node, path[i])) is not None:
            raise ValueError(f"{'.'.join(map(str, path))}: {path[i]!r} is already written, and is not a mapping")
        target = pending.setdefault(id(node), (node, {}))[1]
        for key in path[i:-1]:
            target = target.setdefault(key, {})
        target[path[-1]] = value
    inserts = []
    for node, new in pending.values():
        if node.flow_style:
            body = _inline(new)[1:-1]
            inserts.append((_end(node.value[-1][1]), ", " + body) if node.value else (node.start_mark.index + 1, body))
            continue
        at = text.find("\n", len(text[:_end(node)].rstrip()))
        block = _block(new, node.value[0][0].start_mark.column)
        inserts.append((at + 1, block) if at >= 0 else (len(text), "\n" + block))
    # an outer mapping and its last child end at one place: the last one inserted there stands first, so the deeper one
    for at, new in sorted(inserts, key=lambda x: (-x[0], len(x[1]) - len(x[1].lstrip(" ")))):
        text = text[:at] + new + text[at:]
    return text


def fill(text: str) -> tuple[str, list[Edit]]:
    """The filled text and what was written, checked: the result reads as the old document plus the changes."""
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    want = yaml.load(text, loader)
    done = edits(want)
    out = write(text, done)
    for path, value in done:
        at = want
        for key in path[:-1]:
            at = at[key] if isinstance(at, list) else at.setdefault(key, {})
        at[path[-1]] = value
    if yaml.load(out, loader) != want:
        raise ValueError("the filled text does not read as the source plus the values written")
    return out, done


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 when a setting is missing")
    args = ap.parse_args(argv)
    missing = 0
    for path in args.files:
        text = path.read_text(encoding="utf-8")
        try:
            out, done = fill(text)
        except ValueError as refused:
            print(f"{path}: nothing written: {refused}")
            return 2
        missing += len(done)
        print(f"{path}: {len(done)} setting(s) {'missing' if args.check else 'written'}, "
              f"{text.count(chr(10))} -> {out.count(chr(10))} lines")
        for where, value in done:
            print(f"  {'.'.join(map(str, where))} = {_inline(value)}")
        if done and not args.check:
            path.write_text(out, encoding="utf-8")
    return 1 if args.check and missing else 0


if __name__ == "__main__":
    sys.exit(main())
