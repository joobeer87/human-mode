#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHON_BIN="${PYTHON_BIN:-python3}"
if [ ! -d .venv ]; then
  "$PYTHON_BIN" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/generate_artifacts.py
python scripts/validate_extension.py
pytest -q
if [ "${CODEX_INSTALL_BROWSER:-0}" = "1" ]; then
  python -m playwright install chromium
fi
printf 'PASS: Human Mode Codex environment is ready.\n'
printf 'Next: read codex/CURRENT_STATE.json and choose one task from codex/TASK_BOARD.json.\n'
