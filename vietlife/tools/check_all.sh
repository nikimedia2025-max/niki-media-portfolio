#!/usr/bin/env bash
# Runs every available project check. Skips (and says so) what the machine cannot run.
#   GODOT=/path/to/godot4 tools/check_all.sh          # include Godot import + test suite
#   tools/check_all.sh --with-backend                 # also start Docker backend smoke test
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
FAIL=0
step() { echo; echo "=== $1"; }
run() { if "$@"; then echo "--> PASS"; else echo "--> FAIL"; FAIL=1; fi; }

step "client public config in sync with shared/game_data"
run python3 tools/sync_client_data.py --check

step "config schemas + cross-file + economy invariants"
(cd tools/validator && { [ -d node_modules ] || npm ci --silent; })
run node tools/validator/validate_game_data.mjs

step "validator unit tests"
run bash -c "cd tools/validator && npm test --silent 2>&1 | grep -E '^# (pass|fail)'; exit \${PIPESTATUS[0]}"

step "server module build + unit tests"
(cd server && { [ -d node_modules ] || npm ci --silent; })
run bash -c "cd server && npm test --silent 2>&1 | grep -E '^# (pass|fail)'; exit \${PIPESTATUS[0]}"

GODOT_BIN="${GODOT:-$(command -v godot4 || command -v godot || true)}"
if [ -n "$GODOT_BIN" ]; then
  step "godot import ($("$GODOT_BIN" --version))"
  run bash -c "\"$GODOT_BIN\" --headless --path client --import 2>&1 | grep -E 'ERROR|SCRIPT ERROR' && exit 1 || exit 0"
  step "godot unit + integration tests (headless, fixed 60 fps)"
  run bash -c "\"$GODOT_BIN\" --headless --path client --fixed-fps 60 res://tests/run_tests.tscn 2>&1 | grep -E '^\[FAIL\]|^FAILURE|^RESULT'; exit \${PIPESTATUS[0]}"
else
  step "godot tests SKIPPED: set GODOT=/path/to/godot 4.3 binary"
fi

if [ "${1:-}" = "--with-backend" ]; then
  step "backend smoke (docker compose)"
  run tools/backend_smoke.sh
else
  step "backend smoke SKIPPED (pass --with-backend; needs Docker)"
fi

echo
if [ $FAIL -eq 0 ]; then echo "ALL CHECKS PASSED"; else echo "SOME CHECKS FAILED"; fi
exit $FAIL
