#!/usr/bin/env bash
# Build xreal-deck.zip for Decky "Install Plugin from ZIP": one top-level xreal-deck/ folder.
set -euo pipefail
cd "$(dirname "$0")/.."

pnpm build
stage=$(mktemp -d)
trap 'rm -r "$stage"' EXIT
out="$stage/xreal-deck"
mkdir -p "$out/py_modules" "$out/dist"
# index.js.map (1.4 MB) stays out: the Deck does not need it
cp dist/index.js "$out/dist/"
cp main.py plugin.json package.json LICENSE README.md "$out/"
cp py_modules/*.py "$out/py_modules/"
rm -f xreal-deck.zip
(cd "$stage" && zip -qr - xreal-deck) >xreal-deck.zip
unzip -l xreal-deck.zip
