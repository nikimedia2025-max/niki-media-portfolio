#!/usr/bin/env bash
# Exports the offline prototype for the web (no threads, works without COOP/COEP headers) and
# gzips the engine so no file exceeds 32 MiB. Output: build/web/
#   GODOT=/path/to/godot-4.3 tools/build_web.sh
# Needs Godot 4.3 web export templates (web_nothreads_release.zip) installed.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
GODOT_BIN="${GODOT:-$(command -v godot4 || command -v godot)}"
OUT="$ROOT/build/web"
rm -rf "$OUT" && mkdir -p "$OUT"
"$GODOT_BIN" --headless --path "$ROOT/client" --export-release "Web" "$OUT/index.html"
# The artifact host serves only web file types (no .pck/.gz) with a 32 MiB cap per file, so ship the
# gzipped engine and the pack as base64 text; web/shell.html decodes them before Godot loads them.
gzip -9 -n -c "$OUT/index.wasm" | base64 -w 0 > "$OUT/engine.wasm.gz.b64.txt"
base64 -w 0 "$OUT/index.pck" > "$OUT/game.pck.b64.txt"
rm -f "$OUT/index.wasm" "$OUT/index.pck" "$OUT/index.png"
ls -la "$OUT"
