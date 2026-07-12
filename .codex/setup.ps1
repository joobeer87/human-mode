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

if (-not (Test-Path -LiteralPath ".venv\Scripts\python.exe")) {
    if ($env:PYTHON_BIN) {
        Invoke-CheckedNative { & $env:PYTHON_BIN -m venv .venv } "Virtual environment creation"
    } else {
        Invoke-CheckedNative { & py -3.12 -m venv .venv } "Virtual environment creation"
    }
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
Invoke-CheckedNative { & $Python -m pip install -r requirements-dev.txt } "Development dependency installation"
Invoke-CheckedNative { & $Python scripts/generate_artifacts.py } "Artifact generation"
Invoke-CheckedNative { & $Python scripts/validate_extension.py } "Extension validation"
Invoke-CheckedNative { & $Python -m pytest -q } "Test suite"

Write-Host "PASS: Human Mode Codex environment is ready."
Write-Host "Next: read codex/CURRENT_STATE.json and choose one task from codex/TASK_BOARD.json."
