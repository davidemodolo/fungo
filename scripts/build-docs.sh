#!/bin/sh
# Builds the documentation site with the live demo into site/. Runs inside the mkdocs-material
# image (make docs), locally and in the GitHub Pages workflow alike.
set -eu
cd "$(dirname "$0")/.."
mkdocs build --strict --site-dir site
python3 scripts/build_demo.py site
