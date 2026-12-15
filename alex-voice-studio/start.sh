#!/usr/bin/env bash
# Launch Alex AI Voice Studio (backend + interface) on http://127.0.0.1:8765
#   ./start.sh          production: backend serves the built UI
#   ./start.sh --dev    hot-reloading Vite dev server on :5173 + backend
#   ./start.sh --lan    also reachable from phones/PCs on your network by IP,
#                       protected by an access key (stored in data/access_key.txt)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/backend/.venv"
DEV=0; LAN=0
for arg in "$@"; do
  case "$arg" in
    --dev) DEV=1 ;;
    --lan) LAN=1 ;;
    *) echo "Unknown option: $arg (use --dev and/or --lan)"; exit 2 ;;
  esac
done

[[ -x "$VENV/bin/python" ]] || { echo "Not installed yet. Run ./setup.sh first."; exit 1; }

export ALEX_PORT="${ALEX_PORT:-8765}"
if (( LAN == 1 )); then
  export ALEX_HOST="0.0.0.0"
  mkdir -p "$ROOT/data"
  KEY_FILE="$ROOT/data/access_key.txt"
  if [[ -z "${ALEX_ACCESS_KEY:-}" ]]; then
    if [[ ! -s "$KEY_FILE" ]]; then
      "$VENV/bin/python" -c 'import secrets; print(secrets.token_urlsafe(9))' > "$KEY_FILE"
      chmod 600 "$KEY_FILE"
    fi
    ALEX_ACCESS_KEY="$(tr -d '[:space:]' < "$KEY_FILE")"
  fi
  export ALEX_ACCESS_KEY
else
  export ALEX_HOST="${ALEX_HOST:-127.0.0.1}"   # localhost only by default
fi
# Fully offline after setup: never contact Hugging Face unless asked.
if [[ "${ALEX_ONLINE:-0}" != "1" ]]; then export HF_HUB_OFFLINE=1; fi
export TOKENIZERS_PARALLELISM=false

if lsof -iTCP:"$ALEX_PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $ALEX_PORT is already in use (is the studio already running?). Set ALEX_PORT to use another port."
  exit 1
fi

if (( DEV == 0 )); then
  if [[ ! -f "$ROOT/frontend/dist/index.html" || -n "$(find "$ROOT/frontend/src" -newer "$ROOT/frontend/dist/index.html" -type f 2>/dev/null | head -1)" ]]; then
    echo "Building interface…"
    (cd "$ROOT/frontend" && npm run build >/dev/null)
  fi
fi

cd "$ROOT/backend"
"$VENV/bin/python" -m app.main &
BACKEND=$!
PIDS=("$BACKEND")
cleanup() { kill "${PIDS[@]}" 2>/dev/null || true; wait 2>/dev/null || true; }
trap cleanup EXIT INT TERM

for _ in $(seq 1 60); do
  curl -sf "http://127.0.0.1:$ALEX_PORT/api/health" >/dev/null && break
  kill -0 "$BACKEND" 2>/dev/null || { echo "Backend exited during startup; see messages above."; exit 1; }
  sleep 0.5
done

URL="http://127.0.0.1:$ALEX_PORT"
if (( DEV == 1 )); then
  (cd "$ROOT/frontend" && ALEX_BACKEND="$URL" npx vite --host 127.0.0.1 --port 5173) &
  PIDS+=("$!")
  URL="http://127.0.0.1:5173"
  sleep 2
fi

echo ""
echo "  Alex AI Voice Studio is running at $URL"
if (( LAN == 1 )); then
  echo ""
  echo "  From other devices on the same Wi-Fi / network, open:"
  FOUND=0
  for IFACE in en0 en1 en2 en3 en4 en5 en6 en7 en8; do
    IP="$(ipconfig getifaddr "$IFACE" 2>/dev/null || true)"
    if [[ -n "$IP" ]]; then echo "      http://$IP:$ALEX_PORT"; FOUND=1; fi
  done
  (( FOUND == 1 )) || echo "      http://<this-Mac's-IP>:$ALEX_PORT  (System Settings → Wi-Fi → Details → IP address)"
  echo "  Access key: $ALEX_ACCESS_KEY"
  echo "  (If macOS asks whether Python may accept incoming connections, click Allow.)"
fi
echo "  Press Ctrl+C to stop. Unfinished jobs resume from their last checkpoint next time."
echo ""
command -v open >/dev/null && open "$URL" || true
wait "$BACKEND"
