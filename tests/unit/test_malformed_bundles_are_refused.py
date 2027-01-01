"""A malformed bundle is refused cleanly by both commands, never with a traceback.

The mutations are generated from the four shipped bundles: every top-level key any of them uses (mutated in the
smallest bundle that has it), and a deterministic sample of nested mappings and lists of each bundle, replaced by a
string, a number, a list, a mapping or null. `lint` must exit 1 and `compile` exit 2 and write nothing, unless the
mutated bundle is valid: a null under an optional key (it must compile to exactly the bundle with the key deleted)
or a replacement its declared type admits (`ADMITTED`, each with the type that admits it). Neither command may print
a traceback, and neither may answer with the last-resort `internal.error`: a value of the wrong kind is the schema
walk's to refuse (`shape.mismatch`, `Conformance.check_instance`), at the first wrong node.

The commands run in process (their `main`), which is what keeps the set affordable; one case per command also runs
as a separate process, to prove the exit codes and the output on the real command line.
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.compiler import compile, conformance

#: The shipped bundles, smallest first: a top-level key is mutated in the first bundle that has it.
BUNDLES = {
    "twowiki": ROOT / "examples" / "twowiki.yaml",
    "lorem": ROOT / "references" / "beds" / "lorem" / "bundle" / "lorem.yaml",
    "financial": ROOT / "examples" / "financial.yaml",
}

#: The replacement values, one per structural kind.
REPLACEMENTS = {"string": "x", "number": 7, "list": ["x"], "mapping": {"x": 1}, "null": None}

#: Nested nodes sampled per bundle (every mapping and list below the top level, in document order, then every
#: `len // NESTED_PER_BUNDLE`-th one), each given every replacement.
NESTED_PER_BUNDLE = 3

_Loader = yaml.SafeLoader
_Dumper = yaml.SafeDumper
_SOURCES: dict[str, object] = {}


def _source(bundle: str):
    if bundle not in _SOURCES:
        _SOURCES[bundle] = yaml.load(BUNDLES[bundle].read_text(encoding="utf-8"), Loader=_Loader)
    return _SOURCES[bundle]


def _containers(node, path=()):
    """Every mapping and list below the top level, as paths, in document order."""
    children = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, child in children:
        if isinstance(child, (dict, list)):
            if path:
                yield path + (key,)
            yield from _containers(child, path + (key,))


def _cases():
    cases = []
    seen: set = set()
    for bundle in BUNDLES:
        doc = _source(bundle)
        paths = [(key,) for key in doc if key not in seen]
        seen.update(doc)
        nested = list(_containers(doc))
        step = max(1, len(nested) // NESTED_PER_BUNDLE)
        paths += nested[::step][:NESTED_PER_BUNDLE]
        for path in paths:
            for kind in REPLACEMENTS:
                cases.append(pytest.param(bundle, path, kind, id=f"{bundle}:{'.'.join(map(str, path))}={kind}"))
    return cases


def _mutated(tmp_path: Path, bundle: str, path: tuple, kind: str) -> Path:
    doc = copy.deepcopy(_source(bundle))
    parent = doc
    for part in path[:-1]:
        parent = parent[part]
    parent[path[-1]] = copy.deepcopy(REPLACEMENTS[kind])
    out = tmp_path / BUNDLES[bundle].name
    out.write_text(yaml.dump(doc, Dumper=_Dumper, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return out


def _run(main, argv) -> tuple[int, str]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        rc = main(argv)
    return rc, buf.getvalue()


#: The replacements a shipped bundle's declared types admit, each with the declared type that admits it. A path is
#: matched on its last names (`#` for a list index). Every other replacement must be refused, a null aside.
ADMITTED = {
    (("anchors", "#", "tokens"), "string"): "an entry's tokens are a string or a list of strings (`entry list`)",
    (("anchors", "#", "tokens"), "list"): "an entry's tokens are a string or a list of strings (`entry list`)",
    **{((group, "#", "tokens"), kind): "an entry's tokens are a string or a list of strings (`entry list`)"
       for group in ("whole_surface", "compositional", "last_word", "contradictors") for kind in ("string", "list")},
    (("suppress", "#", "tokens"), "string"): "an entry's tokens are a string or a list of strings (`entry list`)",
    (("suppress", "#", "tokens"), "list"): "an entry's tokens are a string or a list of strings (`entry list`)",
    (("suppress", "#"), "string"): "an entry is a literal, a list of literals or a `{ref}` map (`entry list`)",
    (("suppress", "#"), "list"): "an entry is a literal, a list of literals or a `{ref}` map (`entry list`)",
    (("anchors", "#"), "string"): "an entry is a literal, a list of literals or a `{ref}` map (`entry list`)",
    (("anchors", "#"), "list"): "an entry is a literal, a list of literals or a `{ref}` map (`entry list`)",
    **{(("corporate_legal_forms", "#", key), kind):
       "a provenance key (`provenance_keys`): the schema gives it no type and the engine carries it verbatim"
       for key in ("elf_codes", "jurisdictions", "languages", "source", "source_kind")
       for kind in ("string", "number", "list")},
    **{((block, "#"), kind): "an entry is a literal, a list of literals or a `{ref}` map (`entry list`)"
       for block in ("whole_surface", "compositional", "last_word", "negation") for kind in ("string", "list")},
    (("anchors",), "list"): "anchors are an entry list, and `[\"x\"]` is one literal entry",
    (("negation",), "list"): "negation markers are an entry list, and `[\"x\"]` is one literal entry",
    **{(("stoplist", group), "list"): "a group of a stoplist is an entry list, and `[\"x\"]` is one literal entry"
       for group in ("whole_surface", "compositional", "last_word")},
    (("keywords",), "list"): "a type's keywords are an entry list, and `[\"x\"]` is one literal entry",
    (("ontology", "suppress"), "list"): "the type-less veto list is an entry list, and `[\"x\"]` is one literal entry",
    (("licensing_cue", "inversion_cues"), "list"): "the inversion cues are a list of strings, and `[\"x\"]` is one",
    (("generic_endpoint_sieve", "generic_noun_lexicon"), "list"):
        "the generic nouns are a list of strings, and `[\"x\"]` is one",
    (("subject_types",), "list"): "a list of type names; neither command checks that a name is a declared type",
    (("object_types",), "list"): "a list of type names; neither command checks that a name is a declared type",
    (("positive_examples",), "list"): "a type's examples are a list of strings, and `[\"x\"]` is one (ontology only)",
    (("negative_examples",), "list"): "a type's examples are a list of strings, and `[\"x\"]` is one (ontology only)",
    (("corporate_legal_forms", "#", "aliases"), "list"):
        "a legal form's aliases are a list of strings (`{form, aliases?, ...}` records), and `[\"x\"]` is one",
}


def _admitted(path: tuple, kind: str) -> str | None:
    names = tuple("#" if isinstance(p, int) else p for p in path)
    if names[-1] in ("positive_examples", "negative_examples") and names[0] != "ontology":
        return None         # a relationship's examples are records, not strings
    return next((why for (tail, k), why in ADMITTED.items() if k == kind and names[-len(tail):] == tail), None)


def _compiled_without(tmp_path: Path, bundle: str, path: tuple) -> dict:
    doc = copy.deepcopy(_source(bundle))
    parent = doc
    for part in path[:-1]:
        parent = parent[part]
    del parent[path[-1]]
    folder = tmp_path / "deleted"
    folder.mkdir()
    instance = folder / BUNDLES[bundle].name
    instance.write_text(yaml.dump(doc, Dumper=_Dumper, sort_keys=False, allow_unicode=True), encoding="utf-8")
    rc, out = _run(compile.main, ["--instance", str(instance), "--output", str(folder / "bundle.json")])
    assert rc == 0, out[-1500:]
    return _artifact(folder / "bundle.json")


def _artifact(path: Path) -> dict:
    artifact = json.loads(path.read_text(encoding="utf-8"))
    artifact.pop("compile_provenance", None)
    return artifact


@pytest.mark.parametrize("bundle, path, kind", _cases())
def test_a_malformed_bundle_is_refused_by_both_commands_unless_its_declared_type_admits_it(tmp_path, bundle, path,
                                                                                            kind):
    """Both commands refuse (lint 1, compile 2, nothing written) unless the mutated bundle is valid: a null under an
    optional key, which must compile to exactly the bundle with that key deleted, or a replacement the declared type
    admits (`ADMITTED`). A scalar or a different kind in place of a declared mapping or list, and a null list element
    or a null where a mapping is required, are refused."""
    instance = _mutated(tmp_path, bundle, path, kind)
    target = tmp_path / "out" / "bundle.json"
    lint_rc, lint_out = _run(conformance.main, [str(instance)])
    compile_rc, compile_out = _run(compile.main, ["--instance", str(instance), "--output", str(target)])
    for text in (lint_out, compile_out):
        assert "Traceback" not in text, text[-2000:]
        assert conformance.INTERNAL not in text, text[-2000:]
    if (lint_rc, compile_rc) == (1, 2):
        assert "REFUSING to compile" in compile_out
        assert not target.exists()
        return
    assert (lint_rc, compile_rc) == (0, 0), (lint_rc, compile_rc, lint_out[-1500:], compile_out[-1500:])
    if kind == "null":
        assert not isinstance(path[-1], int), "a null list element was accepted"
        assert _artifact(target) == _compiled_without(tmp_path, bundle, path), \
            "a null was accepted but does not compile to the bundle without the key"
    else:
        assert _admitted(path, kind), f"accepted a {kind} the declared type of {'.'.join(map(str, path))} does not admit"


def test_the_set_covers_every_kind_and_every_bundle():
    cases = [p.values for p in _cases()]
    assert {b for b, _, _ in cases} == set(BUNDLES)
    assert {k for _, _, k in cases} == set(REPLACEMENTS)
    assert sum(1 for _, path, _ in cases if len(path) > 1) >= len(BUNDLES) * len(REPLACEMENTS)


def test_MUST_FAIL_a_value_of_the_wrong_kind_names_the_path_what_was_expected_and_what_was_found(tmp_path):
    instance = _mutated(tmp_path, "twowiki", ("ontology",), "string")
    rc, out = _run(conformance.main, [str(instance)])
    assert rc == 1
    assert (f"{conformance.SHAPE}: `ontology` must be a mapping (the schema declares the keys under it); "
            "found a string 'x'") in out


def _cli(*args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "KGSPIN_BLUEPRINT_CORE_PINS"}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(ROOT / "src"), str(ROOT), env.get("PYTHONPATH")]))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run([sys.executable, "-m", "kgspin_blueprint", *args], cwd=ROOT, env=env,
                          capture_output=True, text=True)


def test_MUST_FAIL_the_commands_refuse_a_malformed_bundle_on_the_command_line(tmp_path):
    instance = _mutated(tmp_path, "twowiki", ("relationships",), "string")
    target = tmp_path / "out" / "bundle.json"
    lint = _cli("lint", str(instance))
    assert lint.returncode == 1
    assert f"{conformance.SHAPE}: `relationships` must be a mapping" in lint.stdout
    built = _cli("compile", "--instance", str(instance), "--output", str(target))
    assert built.returncode == 2
    assert f"{conformance.SHAPE}: `relationships` must be a mapping" in built.stdout
    assert "Traceback" not in lint.stdout + lint.stderr + built.stdout + built.stderr
    assert not target.exists()


def test_MUST_FAIL_a_bundle_that_is_not_yaml_is_refused_without_a_traceback(tmp_path):
    instance = tmp_path / "broken.yaml"
    instance.write_text("identity: {bundle_schema_version: 6.3.57\nontology: [\n", encoding="utf-8")
    target = tmp_path / "out" / "bundle.json"
    lint_rc, lint_out = _run(conformance.main, [str(instance)])
    compile_rc, compile_out = _run(compile.main, ["--instance", str(instance), "--output", str(target)])
    assert (lint_rc, compile_rc) == (1, 2), (lint_out, compile_out)
    assert "will not load" in lint_out and "does not parse as YAML" in compile_out
    assert not target.exists()


def test_MUST_FAIL_an_unexpected_exception_is_a_refusal_that_names_the_stage(tmp_path, monkeypatch):
    """The last line of defence: an exception no gate expected becomes one `internal.error` line naming the stage,
    exit 1 from lint and 2 from compile, and no output file."""
    instance = _mutated(tmp_path, "twowiki", ("list_vote",), "null")
    target = tmp_path / "out" / "bundle.json"

    def boom(*_args, **_kwargs):
        raise KeyError("planted")
    monkeypatch.setattr(conformance.Conformance, "check_instance", boom)
    lint_rc, lint_out = _run(conformance.main, [str(instance)])
    compile_rc, compile_out = _run(compile.main, ["--instance", str(instance), "--output", str(target)])
    assert lint_rc == 1 and f"{conformance.INTERNAL}: the check stage stopped on an unexpected KeyError" in lint_out
    assert compile_rc == 2 and f"{conformance.INTERNAL}: the check stage stopped on an unexpected KeyError" in compile_out
    assert "Traceback" not in lint_out + compile_out
    assert not target.exists()
