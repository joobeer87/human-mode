#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
printf '1/9 Python syntax...\n'
python -m compileall -q app.py human_mode scripts tests
printf '2/9 Browser JavaScript syntax...\n'
node --check static/app.js
node --check browser_extension/background.js
node --check browser_extension/content.js
node --check browser_extension/sidepanel.js
printf '3/9 Existing UI structure and asset contract...\n'
python scripts/validate_ui.py
printf '4/9 Manifest V3 and live-adapter boundary...\n'
python scripts/validate_extension.py
printf '4b/9 Codex handoff contract...\n'
python scripts/validate_handoff.py
printf '4c/9 Public-repository privacy boundary...\n'
python scripts/validate_publication.py
printf '5/9 Check schemas and deterministic samples...\n'
python scripts/generate_artifacts.py --check
printf '6/9 Validate schemas and semantic preservation...\n'
python scripts/validate_artifacts.py
printf '7/9 Unit and API tests...\n'
pytest -q
printf '8/9 Live-adapter browser harness...\n'
python scripts/live_adapter_smoke.py
printf '9/9 Full controlled browser journeys...\n'
RUN_MODE="${HUMAN_MODE_RUN_FULL_E2E:-auto}"
if [ "$RUN_MODE" = "0" ]; then
  printf 'SKIP: HUMAN_MODE_RUN_FULL_E2E=0.\n'
elif [ "$RUN_MODE" = "1" ]; then
  python scripts/e2e_smoke.py
elif [ -n "${CHROMIUM_PATH:-}" ]; then
  python scripts/e2e_smoke.py
elif python - <<'PY_POLICY'
import json
from pathlib import Path
p=Path('/etc/chromium/policies/managed/000_policy_merge.json')
if not p.exists(): raise SystemExit(1)
try: data=json.loads(p.read_text())
except Exception: raise SystemExit(1)
raise SystemExit(0 if '*' in data.get('URLBlocklist', []) else 1)
PY_POLICY
then
  printf 'SKIP: managed Chromium has URLBlocklist=*; inherited v0.3 E2E evidence is retained, but this v0.4 environment cannot rerun localhost navigation.\n'
elif python - <<'PY_BROWSER'
from pathlib import Path
try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        raise SystemExit(0 if Path(p.chromium.executable_path).exists() else 1)
except Exception:
    raise SystemExit(1)
PY_BROWSER
then
  python scripts/e2e_smoke.py
else
  printf 'SKIP: no unrestricted Chromium or installed Playwright Chromium was found. Set CHROMIUM_PATH or HUMAN_MODE_RUN_FULL_E2E=1 to force the check.\n'
fi
printf 'PASS: Human Mode v0.4 deterministic, semantic, extension, and live-harness validation.\n'
