#!/usr/bin/env bash
# Draws scripts/og.html with Chrome, which shapes Marathi properly, into
# public/og.jpg. Run after make-images.mjs. Set CHROME if it is not on a Mac.
set -euo pipefail
cd "$(dirname "$0")/.."
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
"$CHROME" --headless --user-data-dir="$T/profile" --allow-file-access-from-files --hide-scrollbars \
  --window-size=1200,630 --virtual-time-budget=4000 --screenshot="$T/og.png" "file://$PWD/scripts/og.html" 2>/dev/null
node -e 'import("sharp").then(({default: s}) => s(process.argv[1]).jpeg({quality: 80, mozjpeg: true}).toFile("public/og.jpg"))' "$T/og.png"
