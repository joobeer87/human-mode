$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Missing .venv. Run .\.codex\setup.ps1 first."
}

& $Python -m compileall -q app.py human_mode scripts tests
& node --check static/app.js
& node --check browser_extension/background.js
& node --check browser_extension/content.js
& node --check browser_extension/sidepanel.js
& $Python scripts/validate_ui.py
& $Python scripts/validate_extension.py
& $Python scripts/validate_handoff.py
& $Python scripts/validate_publication.py
& $Python scripts/generate_artifacts.py
& $Python scripts/validate_artifacts.py
& $Python -m pytest -q

Write-Host "PASS: fast Codex contract suite."
