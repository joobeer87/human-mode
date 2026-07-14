#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo "Missing .venv. Run bash .codex/setup.sh first." >&2
  exit 1
fi

cd "$ROOT"
exec "$PYTHON" -m uvicorn human_mode.live_service:app --host 127.0.0.1 --port "${PORT:-8001}"
