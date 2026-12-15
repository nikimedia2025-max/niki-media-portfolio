#!/usr/bin/env bash
# Alex AI Voice Studio — installer for Apple Silicon macOS.
#
#   ./setup.sh                    primary model (Qwen3-TTS 1.7B) + Whisper small
#   ./setup.sh --models lite      lightweight model (0.6B) + Whisper small
#   ./setup.sh --models all       both TTS models + Whisper small
#   ./setup.sh --skip-smoke       skip the generation smoke test
#   ./setup.sh --skip-models      install software only
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$ROOT/backend/.venv"
MODELS="primary"
SKIP_SMOKE=0
SKIP_MODELS=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --models) MODELS="${2:?--models needs primary|lite|all}"; shift 2 ;;
    --skip-smoke) SKIP_SMOKE=1; shift ;;
    --skip-models) SKIP_MODELS=1; SKIP_SMOKE=1; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1"; exit 2 ;;
  esac
done

bold() { printf "\n\033[1m==> %s\033[0m\n" "$*"; }
ok()   { printf "    \033[32m✓\033[0m %s\n" "$*"; }
fail() { printf "    \033[31m✗ %s\033[0m\n" "$*"; exit 1; }

bold "Checking hardware and macOS"
[[ "$(uname -s)" == "Darwin" ]] || fail "macOS is required (MLX runs only on Apple Silicon Macs)."
[[ "$(uname -m)" == "arm64" ]] || fail "This terminal is not running natively on arm64. Open Terminal without Rosetta."
if [[ "$(sysctl -n sysctl.proc_translated 2>/dev/null || echo 0)" == "1" ]]; then
  fail "Running under Rosetta translation. Disable 'Open using Rosetta' for Terminal."
fi
CHIP="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo Apple Silicon)"
MEM_GB=$(( $(sysctl -n hw.memsize) / 1073741824 ))
ok "$CHIP, ${MEM_GB} GB unified memory"
MACOS="$(sw_vers -productVersion)"
MAJOR="${MACOS%%.*}"
if (( MAJOR < 14 )); then
  fail "macOS $MACOS detected. MLX requires macOS 14 (Sonoma) or newer."
fi
ok "macOS $MACOS"
(( MEM_GB >= 16 )) || echo "    ! Less than 16 GB memory: prefer the lite model (--models lite)."

FREE_GB=$(df -g "$ROOT" | awk 'NR==2 {print $4}')
(( FREE_GB >= 10 )) || echo "    ! Only ${FREE_GB} GB free disk space; models need ~4–6 GB."

bold "Checking Homebrew, Python, FFmpeg and Node.js"
BREW="$(command -v brew || true)"
[[ -z "$BREW" && -x /opt/homebrew/bin/brew ]] && BREW=/opt/homebrew/bin/brew
need_brew() { [[ -n "$BREW" ]] || fail "$1 is missing and Homebrew is not installed. Install Homebrew from https://brew.sh then re-run."; }

PY=""
for cand in python3.12 python3.13 python3.11 /opt/homebrew/bin/python3.12 python3; do
  if command -v "$cand" >/dev/null 2>&1; then
    if "$cand" -c 'import sys, platform; sys.exit(0 if sys.version_info >= (3, 11) and platform.machine() == "arm64" else 1)' 2>/dev/null; then
      PY="$(command -v "$cand")"; break
    fi
  fi
done
if [[ -z "$PY" ]]; then
  need_brew "Python 3.11+"
  "$BREW" install python@3.12
  PY="$("$BREW" --prefix python@3.12)/bin/python3.12"
fi
ok "Python $("$PY" -c 'import platform; print(platform.python_version())') at $PY"

if ! command -v ffmpeg >/dev/null 2>&1; then
  need_brew "FFmpeg"
  "$BREW" install ffmpeg
fi
ENCODERS="$(ffmpeg -hide_banner -encoders 2>/dev/null || true)"
[[ "$ENCODERS" == *libmp3lame* ]] || fail "Your FFmpeg build lacks the MP3 encoder (libmp3lame). Run: brew reinstall ffmpeg"
ok "FFmpeg $(ffmpeg -version | head -1 | awk '{print $3}')"

if ! command -v node >/dev/null 2>&1 || (( $(node -p 'process.versions.node.split(".")[0]') < 20 )); then
  need_brew "Node.js 20+"
  "$BREW" install node
fi
ok "Node.js $(node --version)"

bold "Creating Python virtual environment"
if [[ ! -x "$VENV/bin/python" ]]; then
  "$PY" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --upgrade pip wheel >/dev/null
"$VENV/bin/pip" install -r "$ROOT/backend/requirements.txt"
"$VENV/bin/python" - <<'PYCHECK'
import mlx.core as mx, mlx_audio, fastapi, docx, psutil
try:
    metal = mx.metal.is_available()
except Exception:
    metal = "gpu" in str(mx.default_device()).lower()
print(f"    ✓ mlx {mx.__version__} (Metal GPU: {metal}), mlx-audio {getattr(mlx_audio, '__version__', '?')}")
assert metal, "Metal GPU backend is not available"
PYCHECK

bold "Building the interface"
(cd "$ROOT/frontend" && { [[ -f package-lock.json ]] && npm ci --no-audit --no-fund || npm install --no-audit --no-fund; } && npm run build)
ok "frontend/dist ready"

mkdir -p "$ROOT/data"

if (( SKIP_MODELS == 0 )); then
  bold "Downloading models ($MODELS) — this is the only step that needs internet"
  "$VENV/bin/python" "$ROOT/scripts/download_models.py" "$MODELS"
fi

if (( SKIP_SMOKE == 0 )); then
  bold "Verifying model initialisation and running a generation smoke test"
  SMOKE_MODEL="qwen3-1.7b"; [[ "$MODELS" == "lite" ]] && SMOKE_MODEL="qwen3-0.6b"
  HF_HUB_OFFLINE=1 "$VENV/bin/python" "$ROOT/scripts/smoke_test.py" --model "$SMOKE_MODEL"
  echo "    Listen: afplay \"$ROOT/data/smoke_test.wav\""
fi

bold "Installation complete"
echo "    Start the studio with:  ./start.sh"
