$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Invoke-CheckedNative {
    param(
        [Parameter(Mandatory = $true)]
        [scriptblock]$Command,
        [Parameter(Mandatory = $true)]
        [string]$Description
    )

    & $Command
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -ne 0) {
        throw "$Description failed with exit code $ExitCode."
    }
}

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Missing .venv. Run .\.codex\setup.ps1 first."
}

Invoke-CheckedNative { & $Python -m compileall -q app.py human_mode scripts tests } "Python syntax check"
Invoke-CheckedNative { & node --check static/app.js } "Static JavaScript syntax check"
Invoke-CheckedNative { & node --check browser_extension/background.js } "Background JavaScript syntax check"
Invoke-CheckedNative { & node --check browser_extension/content.js } "Content JavaScript syntax check"
Invoke-CheckedNative { & node --check browser_extension/sidepanel.js } "Side-panel JavaScript syntax check"
Invoke-CheckedNative { & $Python scripts/validate_ui.py } "UI validation"
Invoke-CheckedNative { & $Python scripts/validate_extension.py } "Extension validation"
Invoke-CheckedNative { & $Python scripts/validate_handoff.py } "Handoff validation"
Invoke-CheckedNative { & $Python scripts/validate_publication.py } "Publication validation"
Invoke-CheckedNative { & $Python scripts/generate_artifacts.py --check } "Generated-artifact freshness check"
Invoke-CheckedNative { & $Python scripts/validate_artifacts.py } "Artifact validation"
Invoke-CheckedNative { & $Python -m pytest -q } "Test suite"

Write-Host "PASS: fast Codex contract suite."
