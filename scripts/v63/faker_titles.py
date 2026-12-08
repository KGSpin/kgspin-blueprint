"""Read the person titles and suffixes of the vendored Faker 40.36.0 locale files (CEO F11; CTO F11a, b120).

The vendored files (references/common/linguistic/sources/faker-40.36.0/, each pinned by sha256 in its manifest, the
manifest pinned here) are Python source. They are NEVER imported or run. Each file is parsed with `ast` and the
values of the assignments named in `FIELDS` are read by a CLOSED evaluator of the forms these files use:

  * a literal (tuple, list, string; `ast.literal_eval`);
  * a name bound earlier in the same scope to a value this evaluator read (`prefixes_female + prefixes_male`);
  * `a + b` of two sequences;
  * `OrderedDict(<sequence of (token, weight) pairs>)` and a `{token: weight}` dict -> the tokens, in order;
  * `sorted(set(<value>))`, `set(<value>)`, `<name>.copy()`.

Anything else is a refusal naming the file, the field and the line: a value is never skipped silently.

The field decides the kind (no hand classification): a `prefixes*` field is a TITLE (written before the name), a
`suffixes*` field is a SUFFIX (post-nominal: generational or a degree; CTO F11a N3).
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FAKER = ROOT / "references" / "common" / "linguistic" / "sources" / "faker-40.36.0"
FAKER_MANIFEST_SHA = "86a369a2a1ad654098d7649b0601778f45258e5f6cf7682690ad481dc79692ee"
FAKER_SOURCE = "faker@40.36.0"
FIELDS = re.compile(r"(prefixes|suffixes)(_male|_female|_nonbinary)?")


class FakerSourceError(Exception):
    pass


def manifest() -> dict:
    raw = (FAKER / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != FAKER_MANIFEST_SHA:
        raise FakerSourceError("the vendored Faker manifest moved")
    return json.loads(raw)


def _eval(node: ast.AST, env: dict, where: str) -> list[str]:
    try:
        v = ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        v = None
    else:
        if isinstance(v, dict):
            return [str(k) for k in v]
        if isinstance(v, (list, tuple)):
            return [str(x) for x in v]
        if isinstance(v, str):
            return [v]
    if isinstance(node, ast.Name) and node.id in env:
        return list(env[node.id])
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _eval(node.left, env, where) + _eval(node.right, env, where)
    if isinstance(node, ast.Call) and not node.keywords:
        f = node.func
        if isinstance(f, ast.Name) and f.id == "OrderedDict" and len(node.args) == 1:
            pairs = ast.literal_eval(node.args[0])
            if all(isinstance(p, tuple) and len(p) == 2 and isinstance(p[0], str) for p in pairs):
                return [p[0] for p in pairs]
        if isinstance(f, ast.Name) and f.id == "sorted" and len(node.args) == 1:
            return sorted(dict.fromkeys(_eval(node.args[0], env, where)))
        if isinstance(f, ast.Name) and f.id == "set" and len(node.args) == 1:
            return list(dict.fromkeys(_eval(node.args[0], env, where)))
        if isinstance(f, ast.Attribute) and f.attr == "copy" and not node.args:
            return _eval(f.value, env, where)
    raise FakerSourceError(f"{where}: a value form the closed reader does not know ({ast.dump(node)[:120]}); "
                           "nothing is skipped silently")


def _scope(body: list, fname: str, out: dict, env: dict) -> None:
    for st in body:
        if isinstance(st, ast.ClassDef):
            _scope(st.body, fname, out, dict(env))
            continue
        if isinstance(st, (ast.Assign, ast.AnnAssign)) and st.value is not None:
            targets = st.targets if isinstance(st, ast.Assign) else [st.target]
            names = [t.id for t in targets if isinstance(t, ast.Name)]
            if not names:
                continue
            relevant = any(FIELDS.fullmatch(n) for n in names)
            try:
                vals = _eval(st.value, env, f"{fname}:{st.lineno} {names[0]}")
            except FakerSourceError:
                if relevant:
                    raise
                continue  # a helper name we do not need (it is never read unless a field names it)
            except (ValueError, SyntaxError, TypeError):
                if relevant:
                    raise FakerSourceError(f"{fname}:{st.lineno} {names[0]}: not a literal form")
                continue
            for n in names:
                env[n] = vals
                if FIELDS.fullmatch(n):
                    out[n] = vals  # the last binding in the file wins, as Python's would


def locale_fields(fname: str) -> dict[str, list[str]]:
    man = manifest()
    meta = man["files"].get(fname)
    if meta is None:
        raise FakerSourceError(f"{fname} is not in the vendored manifest")
    data = (FAKER / fname).read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise FakerSourceError(f"the vendored Faker file {fname} differs from its manifest sha256")
    out: dict[str, list[str]] = {}
    _scope(ast.parse(data.decode("utf-8")).body, fname, out, {})
    return out


def by_language() -> dict[str, list[dict]]:
    """language -> [{form, kind: title|suffix, source}], in manifest order (locale), field order, value order;
    a spelling repeated within a language is kept once (first occurrence)."""
    man = manifest()
    out: dict[str, list[dict]] = {}
    seen: dict[str, set] = {}
    for fname in sorted(man["files"]):
        meta = man["files"][fname]
        fields = locale_fields(fname)
        for field in sorted(fields):
            kind = "title" if field.startswith("prefixes") else "suffix"
            for v in fields[field]:
                form = v.strip()
                if not form or (form, kind) in seen.setdefault(meta["language"], set()):
                    continue
                seen[meta["language"]].add((form, kind))
                out.setdefault(meta["language"], []).append(
                    {"form": form, "kind": kind, "source": f"{FAKER_SOURCE}:{meta['locale']}:{field}"})
    return out
