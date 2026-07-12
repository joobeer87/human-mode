$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    if ($env:PYTHON_BIN) {
        & $env:PYTHON_BIN -m venv .venv
    } else {
        & py -3.12 -m venv .venv
    }
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
& $Python -m pip install -r requirements-dev.txt
& $Python scripts/generate_artifacts.py
& $Python scripts/validate_extension.py
& $Python -m pytest -q

Write-Host "PASS: Human Mode Codex environment is ready."
Write-Host "Next: read codex/CURRENT_STATE.json and choose one task from codex/TASK_BOARD.json."
