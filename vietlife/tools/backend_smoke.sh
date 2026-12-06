#!/usr/bin/env bash
# Builds the Nakama module, starts the dev backend, calls the health/protocol RPCs, then stops it.
# Usage: tools/backend_smoke.sh [--keep]   (requires Docker + Node 20+)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
HTTP_KEY="${NAKAMA_HTTP_KEY:-dev_only_http_key}"
if [ -f .env ]; then HTTP_KEY="$(grep -E '^NAKAMA_HTTP_KEY=' .env | cut -d= -f2- || echo "$HTTP_KEY")"; fi

(cd server && npm ci --silent && npm run build --silent)
docker compose up -d
cleanup() { if [ "${1:-}" != "--keep" ]; then docker compose down -v >/dev/null 2>&1 || true; fi; }
trap 'cleanup "${KEEP:-}"' EXIT
[ "${1:-}" = "--keep" ] && KEEP="--keep"

echo "waiting for nakama..."
for i in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:7350/healthcheck" >/dev/null 2>&1; then break; fi
  sleep 2
done

rpc() {
  # Nakama server-to-server RPC with http_key; body is a JSON-encoded string.
  curl -fsS -X POST "http://127.0.0.1:7350/v2/rpc/$1?http_key=${HTTP_KEY}&unwrap" \
    -H 'Content-Type: application/json' -d "$2"
}
echo "healthcheck: $(rpc vietlife_healthcheck '{}')"
echo "protocol:    $(rpc vietlife_protocol_info '{"protocol_version":1}')"
rpc vietlife_healthcheck '{}' | grep -q '"status":"ok"'
echo "BACKEND SMOKE: PASS"
