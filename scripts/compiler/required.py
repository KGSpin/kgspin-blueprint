"""The settings a bundle must write: the `required:` rows of its schema, what a bundle leaves out, and what to write.

`rows` reads the schema file, and the walk is the engine's own (`kgspin_core.capabilities.required_settings`), so the
compiler refuses exactly what the engine would refuse at load. Nothing here holds a value: `edits` gives each missing
setting the schema's `bootstrap:` for it, for the fill step (`scripts/compiler/fill.py`) to write into the source.

    python -m scripts.compiler.required       prints the engine's table for the current schema
"""

from __future__ import annotations

import copy
import textwrap
from functools import cache
from typing import Any

from . import every_entry, loader, rel_floors, rel_mass, schema_floor, subtype_prior
from . import model_labels as model_labels_mod

MARKER = "required"
CONDITIONS = ("when", "lists", "where", "unless", "keys")
MISSING = "validator.required.missing"
#: Rows the engine's table leaves out: a spaCy type's lists, which the compiled bundle holds only in the lists of its
#: domain types; the vocabulary, whose table is the engine's own (`kgspin_core.flow.list_fields`); and the relationship
#: fields, compiled to one entry per field that is on.
_SPACY_TIER = "ontology/<SPACY_TYPE>/"
_DOMAIN_TIER = _SPACY_TIER + "<DOMAIN_TYPE>/"
VOCABULARY = "vocabulary/"
_NOT_COMPILED = (VOCABULARY, "relationships/<REL_NAME>/fields/")


@cache
def _schema(version: str) -> dict:
    return loader.parse(schema_floor.archive_for(version).read_text(encoding="utf-8")) or {}


def _of(doc: dict) -> str:
    return ".".join(map(str, schema_floor.version_tuple(schema_floor.declared_version(doc))))


@cache
def rows(version: str) -> tuple[tuple[str, dict], ...]:
    """`(schema path, condition)` of every row marked `required:`, in the schema's order."""
    out: list[tuple[str, dict]] = []

    def walk(node: dict, path: tuple[str, ...]) -> None:
        for key, row in node.items():
            if not isinstance(row, dict) or str(key).startswith("_"):
                continue
            mark = row.get(MARKER)
            if mark is not None and not isinstance(mark, dict) and mark is not True:
                raise schema_floor.SchemaDefect(f"{'/'.join(path + (key,))}: `{MARKER}: {mark!r}` is neither true nor "
                                                f"a map of {', '.join(CONDITIONS)}")
            if mark is not None:
                condition = {} if mark is True else dict(mark)
                if "bootstrap" in row and row["bootstrap"] is None:
                    condition["null"] = True
                if isinstance(row.get("bootstrap"), list):
                    condition["list"] = True
                out.append(("/".join(path + (key,)), condition))
            walk(row, path + (key,))

    walk(_schema(version), ())
    return tuple(out)


def _types(doc: dict) -> list[tuple[tuple[str, ...], dict]]:
    return [(("ontology", parent, name), spec) for parent, name, spec in model_labels_mod.types(doc)]


def missing(doc: dict) -> list[tuple]:
    """The path of every required setting this bundle source leaves out. A source with an `include` may take its
    vocabulary from there, so its vocabulary is checked once the includes are read (`compile._core_list_layer`)."""
    from kgspin_core.capabilities import required_settings
    doc = every_entry.expanded(doc)
    ontology = doc.get("ontology")
    tiers = [(("ontology", name), body) for name, body in (ontology if isinstance(ontology, dict) else {}).items()
             if isinstance(body, dict)]
    asked = tuple(row for row in rows(_of(doc)) if not (doc.get("include") and row[0].startswith(VOCABULARY)))
    return required_settings.missing(doc, _types(doc), asked, tiers)


def problems(doc: dict) -> list[str]:
    return [f"{MISSING} {'.'.join(map(str, path))} is not written; every setting the engine reads is written in the "
            "bundle (`python -m scripts.compiler.fill` writes the schema's starting value)" for path in missing(doc)]


def _starting_value(doc: dict, path: tuple) -> Any:
    """The schema's `bootstrap:` for the setting at `path`."""
    schema = _schema(_of(doc))
    row, family = schema, path[-1]
    if path[0] == "ontology" and path[3:4] == ("evidence_weights",):
        spec = schema["evidence_family_defaults"][family]
        return {"value": spec["value"], "lineage": "bootstrap",
                **({"normalization": spec["normalization"]} if spec.get("normalization") is not None else {})}
    for key in path:
        if isinstance(key, int):
            continue
        below = row.get(key) if isinstance(row.get(key), dict) else next(
            (v for k, v in row.items() if str(k).startswith("<") and isinstance(v, dict)), None)
        if below is None:
            break                                               # a key of a map row: the row's value is each key's
        row = below
    if "bootstrap" not in row:
        raise ValueError(f"{'.'.join(map(str, path))} is missing and the schema states no starting value: write it")
    return copy.deepcopy(row["bootstrap"])


def edits(doc: dict) -> list[tuple[tuple, Any]]:
    """Every missing setting with the value the bootstrap step writes, as `(path, value)`. A precision setting a
    relationship reads and finds at neither level is written once, for every relationship."""
    out: list[tuple[tuple, Any]] = []
    for path in missing(doc):
        if path[0] == "relationships" and path[2] == "precision":
            shared = ("relationship_defaults", *path[2:])
            if shared not in [p for p, _ in out]:
                out.append((shared, _starting_value(doc, path)))
            continue
        if path[0] == "relationships" and path[2:] == (rel_mass.FLOOR,):
            value = rel_floors.starting(_of(doc), doc["relationships"][path[1]])
        elif path[-1] == subtype_prior.MEMBER:
            value = subtype_prior.starting(doc, *path[1:3])
        else:
            value = _starting_value(doc, path)
        out.append((path, value))
    for name, spec in (doc.get("relationships") or {}).items():
        if isinstance(spec, dict) and rel_mass.is_mass_floor(spec.get(rel_mass.FLOOR)) and rel_mass.SLOT not in spec:
            out.append((("relationships", name, rel_mass.SLOT), copy.deepcopy(
                _schema(_of(doc))["relationships"]["<REL_NAME>"][rel_mass.SLOT]["bootstrap"])))
    return out


def engine_rows(version: str) -> tuple[tuple[str, dict], ...]:
    """The rows the engine holds: every row but those a compiled bundle writes in another place or another form."""
    return tuple(row for row in rows(version) if not row[0].startswith(_NOT_COMPILED)
                 and (row[0].startswith(_DOMAIN_TIER) or not row[0].startswith(_SPACY_TIER)))


def engine_table(version: str) -> str:
    """The engine's `ROWS`, as its module writes them."""
    lines = (line for row in engine_rows(version) for line in textwrap.wrap(
        f"{row!r},", 118, initial_indent="    ", subsequent_indent="     ", break_long_words=False, break_on_hyphens=False))
    return "ROWS: Tuple[Row, ...] = (\n" + "\n".join(lines) + "\n)\n"


if __name__ == "__main__":
    print(engine_table(schema_floor.available()[-1]), end="")
