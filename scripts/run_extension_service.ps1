param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8001
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Missing .venv. Run .\.codex\setup.ps1 first."
}

Set-Location $Root
& $Python -m uvicorn human_mode.live_service:app --host 127.0.0.1 --port $Port
exit $LASTEXITCODE
