#!/usr/bin/env python3
"""Put the live demo into the built docs site: the real web app plus demo/fungo-demo.js, which
answers its API calls in the browser. Run by scripts/build-docs.sh after mkdocs build.

    python3 scripts/build_demo.py site

The provider presets and the suggested cloud models are read from the core sources (as literals,
without importing core), so the demo always shows what the app ships."""

from __future__ import annotations

import ast
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "services/web/public"
APP_SCRIPT = '<script type="module" src="js/app.js"></script>'


def literal(path: Path, name: str):
    for node in ast.parse(path.read_text()).body:
        target = node.targets[0] if isinstance(node, ast.Assign) else getattr(node, "target", None)
        if isinstance(target, ast.Name) and target.id == name:
            return ast.literal_eval(node.value)
    raise SystemExit(f"{name} not found in {path}")


def main(site: Path) -> None:
    out = site / "demo"
    if out.exists():   # mkdocs build starts from a clean site/, so this is a page called demo
        raise SystemExit(f"{out} already exists: a docs page must not use the demo's address")
    # The service worker stays out: a cached copy would outlive the next version of the demo.
    shutil.copytree(APP, out, ignore=shutil.ignore_patterns("sw.js"))
    shutil.copy(ROOT / "demo/fungo-demo.js", out / "fungo-demo.js")
    core = ROOT / "services/core/fungo_core"
    data = {"presets": literal(core / "accounts.py", "PRESETS"), "cloud_models": literal(core / "cloud.py", "SUGGESTED")}
    (out / "data.json").write_text(json.dumps(data, ensure_ascii=False))
    index = (out / "index.html").read_text()
    if index.count(APP_SCRIPT) != 1:
        raise SystemExit("index.html: the app script tag changed, update build_demo.py")
    index = index.replace(APP_SCRIPT, '<script src="fungo-demo.js"></script>\n  ' + APP_SCRIPT)
    index = index.replace("<title>Fungo</title>", "<title>Fungo demo</title>")
    (out / "index.html").write_text(index)
    print(f"demo written to {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "site"))
