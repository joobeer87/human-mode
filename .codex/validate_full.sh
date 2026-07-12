#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

RUN_MODE="${HUMAN_MODE_RUN_FULL_E2E:-auto}"
if [ "$RUN_MODE" = "auto" ] && python - <<'PY_POLICY'
import json
from pathlib import Path
p = Path('/etc/chromium/policies/managed/000_policy_merge.json')
if not p.exists():
    raise SystemExit(1)
try:
    policy = json.loads(p.read_text())
except Exception:
    raise SystemExit(1)
blocked = '*' in policy.get('URLBlocklist', []) or '*' in policy.get('ExtensionInstallBlocklist', [])
raise SystemExit(0 if blocked else 1)
PY_POLICY
then
  printf 'NOTICE: managed Chromium blocks navigation or unpacked extensions; full localhost E2E will be recorded as skipped.\n'
  RUN_MODE=0
fi

HUMAN_MODE_RUN_FULL_E2E="$RUN_MODE" bash scripts/validate.sh
