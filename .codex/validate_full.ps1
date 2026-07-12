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

if (-not $env:CHROMIUM_PATH) {
    $Candidates = @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
        "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
    )
    $Browser = $Candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
    if ($Browser) {
        $env:CHROMIUM_PATH = $Browser
    }
}

& (Join-Path $PSScriptRoot "validate_fast.ps1")
Invoke-CheckedNative { & $Python scripts/live_adapter_smoke.py } "Live-adapter browser harness"

$RunMode = if ($env:HUMAN_MODE_RUN_FULL_E2E) { $env:HUMAN_MODE_RUN_FULL_E2E } else { "auto" }
if ($RunMode -eq "0") {
    Write-Host "SKIP: HUMAN_MODE_RUN_FULL_E2E=0."
} elseif ($RunMode -eq "1" -or $env:CHROMIUM_PATH) {
    Invoke-CheckedNative { & $Python scripts/e2e_smoke.py } "Full browser journey"
} else {
    Write-Host "SKIP: no unrestricted Chromium was found. Set CHROMIUM_PATH or HUMAN_MODE_RUN_FULL_E2E=1 to force the check."
}

Write-Host "PASS: Human Mode v0.4 Windows validation."
