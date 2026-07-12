#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
if [ -f .venv/bin/activate ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi
python -m compileall -q app.py human_mode scripts tests
node --check static/app.js
node --check browser_extension/background.js
node --check browser_extension/content.js
node --check browser_extension/sidepanel.js
python scripts/validate_ui.py
python scripts/validate_extension.py
python scripts/validate_handoff.py
python scripts/validate_publication.py
python scripts/generate_artifacts.py --check
python scripts/validate_artifacts.py
pytest -q
printf 'PASS: fast Codex contract suite.\n'
