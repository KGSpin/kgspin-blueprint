"""The shipped 2Wiki example reproduces through a recompile, differing only in the ways `examples/README.md` states.

`twowiki.v6.3.48.compiled.json` is the bundle the benchmark ran, kept as it ran. It was compiled before internal
derivation notes were removed from the instance for publication, so a recompile of the shipped instance differs from
it in exactly three places, and nowhere a compile reads:

  * `compile_provenance.source_digest`: the digest of the instance text, which changed with the notes;
  * `compile_provenance.engine`: the record of the installed kgspin-core a compile adds;
  * the compiled list records the engine writes beside each list (`<list>__origins`, `<list>__removed`).

This test recompiles the instance and holds every other leaf of the shipped bundle to the recompile.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
INSTANCE = REPO / "examples" / "twowiki.v6.3.48.yaml"
SHIPPED = REPO / "examples" / "twowiki.v6.3.48.compiled.json"
#: the digest of the instance the benchmarked bundle was compiled from (before publication)
SHIPPED_SOURCE_DIGEST = "a337c2f4"
LIST_RECORD = re.compile(r"__(origins|removed)$")


def _leaves(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, path + (key,))
    elif isinstance(node, list) and node and all(isinstance(x, (dict, list)) for x in node):
        for i, value in enumerate(node):
            yield from _leaves(value, path + (i,))
    else:
        yield path, json.dumps(node, sort_keys=True)


def _documented(path: tuple) -> bool:
    return (path[:2] in {("compile_provenance", "source_digest"), ("compile_provenance", "engine")}
            or any(isinstance(k, str) and LIST_RECORD.search(k) for k in path))


def test_a_recompile_differs_from_the_shipped_bundle_only_where_the_readme_says(tmp_path):
    out = tmp_path / "bundle.json"
    env = {k: v for k, v in os.environ.items() if k != "KGSPIN_BLUEPRINT_CORE_PINS"}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(REPO / "src"), env.get("PYTHONPATH")]))
    done = subprocess.run([sys.executable, "-m", "scripts.v63.compile_v63", "--instance", str(INSTANCE),
                           "--output", str(out)], cwd=REPO, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]
    shipped = json.loads(SHIPPED.read_text(encoding="utf-8"))
    recompiled = json.loads(out.read_text(encoding="utf-8"))
    assert str(shipped["compile_provenance"]["source_digest"]).startswith(SHIPPED_SOURCE_DIGEST)
    assert recompiled["compile_provenance"]["source_digest"] != shipped["compile_provenance"]["source_digest"]
    a, b = dict(_leaves(shipped)), dict(_leaves(recompiled))
    undocumented = sorted("/".join(map(str, k)) for k in a.keys() | b.keys()
                          if a.get(k) != b.get(k) and not _documented(k))
    assert not undocumented, f"differences examples/README.md does not state: {undocumented[:20]}"
