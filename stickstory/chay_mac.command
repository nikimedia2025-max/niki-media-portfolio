#!/bin/bash
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Dang cai dat lan dau..."
  python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
else
  source .venv/bin/activate
fi
[ -f config.toml ] || cp config.example.toml config.toml
[ -f .env ] || cp .env.example .env
(sleep 2; open http://127.0.0.1:7860) &
python -m stickstory web
