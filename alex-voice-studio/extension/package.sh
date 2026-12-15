#!/usr/bin/env bash
# Build dist/alex-voice-extension-<version>.zip, ready for "Load unpacked" or a store upload.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VERSION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$DIR/manifest.json")"
OUT="$DIR/../dist"
mkdir -p "$OUT"
ZIP="$OUT/alex-voice-extension-$VERSION.zip"
rm -f "$ZIP"
(cd "$DIR" && zip -qr "$ZIP" manifest.json *.js *.html *.css icons -x "package.sh")
echo "Created $ZIP"
