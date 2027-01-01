"""Every shipped bundle compiles and lints, and a fresh compile is byte for byte the shipped compiled file.

The shipped bundle sources and their compiled files:

  examples/twowiki.yaml                         examples/twowiki.compiled.json
  examples/financial.yaml                       examples/financial.compiled.json
  references/beds/lorem/bundle/lorem.yaml       references/beds/lorem/bundle/lorem.compiled.json

(EXPERIMENTAL lorem variants, references/beds/lorem/bundle/variants/<name>.yaml, are overlays: only the keys that
differ from lorem.yaml. kgspin-core's lorem runner merges and compiles them into its work folder; no compiled variant
is shipped.)

All are held to the same rule: the raw bytes of a fresh compile must equal the shipped
compiled file, with nothing normalised or ignored. When they differ, the failure reports both
sha256 values and lengths and the first differing JSON leaves (or the first differing byte),
rather than letting pytest diff two multi-megabyte operands.

The finance example is also held to its version: one `identity.domain_version` names one compiled file.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]

BUNDLES = {
    "twowiki": ("examples/twowiki.yaml", "examples/twowiki.compiled.json"),
    "financial": ("examples/financial.yaml", "examples/financial.compiled.json"),
    "lorem": ("references/beds/lorem/bundle/lorem.yaml", "references/beds/lorem/bundle/lorem.compiled.json"),
}

#: EXPERIMENTAL lorem variants: name -> the leaves its overlay sets (it may set no other)
LOREM_VARIANTS = {
    "mentions-record": {("mentions_record", "enabled")},
}

#: The finance example's compiled file, by its `identity.domain_version`: version -> sha256. A consumer may register a
#: bundle by name and version, and then refuses other content under a version it has. When the file changes, give the
#: bundle a new version and add a line; do not edit one that is published. The 2Wiki examples are not held to this:
#: they keep the version of the bundle the benchmark ran, and examples/README.md lists how they differ from it.
FINANCIAL_VERSIONS = {
    "6.3.52": "16e2f6cda4c6d37191da60f2ed7fa6b47279fddea98c2b30f37c3ae00e406584",
    "6.3.52.1": "bd8f7e5424787244dddca4ae673abf7f414339843260cf258f4522416da864b5",
    "6.3.53": "cfc9950ba53c9e9579466cb8d1ceee98b696ba1e2ba6825efb24abf502af85d4",
    "6.3.54": "33d1ae0378e03ff8d4be01d18740f0693035d66c9531b395a78d521a10d9f7d0",
    "6.3.55": "e1083199185e6846d1b9b3446ba4f49001b505c68b1a094e8f06f82aaefbeb76",
    "6.3.56": "d2e7a8d272a87526feaa156819365316194604c31f60fdb9a70c6b5b597d2de9",
    "6.3.57": "3c254ed89cdd211b258db5e05f4317a133474ed7291a12a5e784b84dd28b09b1",
}

_MAX_PATHS = 40
_MAX_VALUE = 120


def _short(value) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return text if len(text) <= _MAX_VALUE else text[: _MAX_VALUE - 3] + "..."


def _leaf_differences(old, new, path: str = "$"):
    """Yield (path, old, new) for every differing leaf; a key or item on one side only is a difference."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(set(old) | set(new), key=str):
            sub = f"{path}.{key}"
            if key not in old:
                yield sub, "<absent>", _short(new[key])
            elif key not in new:
                yield sub, _short(old[key]), "<absent>"
            else:
                yield from _leaf_differences(old[key], new[key], sub)
    elif isinstance(old, list) and isinstance(new, list):
        for i in range(max(len(old), len(new))):
            sub = f"{path}[{i}]"
            if i >= len(old):
                yield sub, "<absent>", _short(new[i])
            elif i >= len(new):
                yield sub, _short(old[i]), "<absent>"
            else:
                yield from _leaf_differences(old[i], new[i], sub)
    elif type(old) is not type(new) or old != new:
        yield path, _short(old), _short(new)


def _describe_difference(shipped: bytes, fresh: bytes) -> str:
    """A short report of how two compiled files differ (shipped = old, fresh compile = new)."""
    lines = [
        f"shipped sha256={hashlib.sha256(shipped).hexdigest()} length={len(shipped)}",
        f"fresh   sha256={hashlib.sha256(fresh).hexdigest()} length={len(fresh)}",
    ]
    parsed = []
    for label, data in (("shipped", shipped), ("fresh", fresh)):
        try:
            parsed.append(json.loads(data))
        except ValueError as exc:
            lines.append(f"{label} file does not parse as JSON: {exc}")
    if len(parsed) == 2:
        differences = list(_leaf_differences(*parsed))
        if differences:
            lines.append(f"{len(differences)} differing leaves; first {min(len(differences), _MAX_PATHS)}:")
            lines += [f"  {path}: {old} -> {new}" for path, old, new in differences[:_MAX_PATHS]]
        else:
            offset = next((i for i, (a, b) in enumerate(zip(shipped, fresh)) if a != b),
                          min(len(shipped), len(fresh)))
            lines.append(f"the files parse to equal JSON but the bytes differ; first differing byte at offset {offset}")
            lines.append(f"  shipped: {shipped[offset:offset + 80]!r}")
            lines.append(f"  fresh:   {fresh[offset:offset + 80]!r}")
    return "\n".join(lines)


def _run(*args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if k != "KGSPIN_BLUEPRINT_CORE_PINS"}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO / "src"), str(REPO), env.get("PYTHONPATH")]))
    return subprocess.run([sys.executable, "-m", "kgspin_blueprint", *args], cwd=REPO, env=env,
                          capture_output=True, text=True)


@pytest.fixture(scope="module")
def compiled(tmp_path_factory) -> dict[str, tuple[subprocess.CompletedProcess, Path]]:
    out_dir = tmp_path_factory.mktemp("compiled")
    out = {}
    for name, (source, _) in BUNDLES.items():
        target = out_dir / f"{name}.json"
        out[name] = (_run("compile", "--instance", source, "--output", str(target)), target)
    return out


@pytest.mark.parametrize("name", sorted(BUNDLES))
def test_the_bundle_compiles(name, compiled):
    done, target = compiled[name]
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    assert target.is_file()


@pytest.mark.parametrize("name", sorted(BUNDLES))
def test_the_bundle_lints(name):
    done = _run("lint", BUNDLES[name][0])
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    if " 0 error(s)" not in done.stdout:
        pytest.fail("lint did not report 0 errors:\n" + done.stdout[-2000:], pytrace=False)


@pytest.mark.parametrize("name", sorted(BUNDLES))
def test_a_fresh_compile_is_the_shipped_compiled_file(name, compiled):
    done, target = compiled[name]
    assert done.returncode == 0, done.stdout[-2000:] + done.stderr[-2000:]
    fresh = target.read_bytes()
    shipped = (REPO / BUNDLES[name][1]).read_bytes()
    if fresh != shipped:
        pytest.fail(f"a fresh compile of {name} differs from {BUNDLES[name][1]}\n"
                    + _describe_difference(shipped, fresh), pytrace=False)


def test_the_finance_examples_version_names_one_compiled_file():
    shipped = (REPO / BUNDLES["financial"][1]).read_bytes()
    version = json.loads(shipped)["identity"]["domain_version"]
    assert version in FINANCIAL_VERSIONS, f"record the compiled file's sha256 for version {version}"
    assert hashlib.sha256(shipped).hexdigest() == FINANCIAL_VERSIONS[version], (
        f"examples/financial.compiled.json changed but its identity.domain_version is still {version}: "
        "give examples/financial.yaml a new domain_version, recompile, and record the new file's sha256")


def test_the_finance_example_reads_the_packs_denial_words_and_forms_the_compound_edge():
    bundle = json.loads((REPO / BUNDLES["financial"][1]).read_text(encoding="utf-8"))
    pack = yaml.safe_load((REPO / "references/common/linguistic/en@7.0.0.yaml").read_text(encoding="utf-8"))
    said = bundle["relationship_defaults"]["precision"]["assertion"]
    assert (said["denial_weight"], said["speculation_weight"]) == (1.0, 1.0)
    for key, name in (("denial_words", "negation_markers"), ("speculation_words", "speculation_markers")):
        assert set(said[key]) == set(pack["lists"][name]["entries"]), key
    fields = yaml.safe_load((REPO / "references/lexicon/relationship-fields-en-0.2.0/fields.yaml").read_text(encoding="utf-8"))
    past = set(fields["lists"]["past_markers"]["entries"]) | set(fields["lists"]["end_markers"]["entries"])
    assert past and not past & (set(said["denial_words"]) | set(said["speculation_words"])), "a past word refuses a fact"
    assert (bundle["compound_formation"]["enabled"], bundle["compound_formation"]["predicate"]) == (True, "offers")


def _yaml_leaves(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _yaml_leaves(value, path + (str(key),))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _yaml_leaves(value, path + (str(i),))
    else:
        yield path, node


@pytest.mark.parametrize("variant", sorted(LOREM_VARIANTS))
def test_a_lorem_variant_overlay_sets_only_what_it_says(variant):
    import yaml
    base = dict(_yaml_leaves(yaml.safe_load((REPO / "references/beds/lorem/bundle/lorem.yaml").read_text())))
    overlay = dict(_yaml_leaves(yaml.safe_load(
        (REPO / f"references/beds/lorem/bundle/variants/{variant}.yaml").read_text()) or {}))
    assert set(overlay) == LOREM_VARIANTS[variant], (
        f"variant {variant} sets {sorted(overlay)}; it may set only {sorted(LOREM_VARIANTS[variant])}")
    assert all(path in base for path in overlay), "an overlay leaf must replace a key lorem.yaml writes"
    assert not list((REPO / "references/beds/lorem/bundle/variants").glob("*.json")), "no compiled variant is shipped"
