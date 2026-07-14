param(
    [switch]$Open
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ExtensionDirectory = Join-Path $Root "browser_extension"
$ManifestPath = Join-Path $ExtensionDirectory "manifest.json"

if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
    throw "Human Mode extension manifest was not found."
}

$Manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
if ($Manifest.manifest_version -ne 3) {
    throw "Human Mode must remain a Manifest V3 extension."
}

$ChromeCandidates = @(
    (Join-Path $env:ProgramFiles "Google\Chrome\Application\chrome.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Google\Chrome\Application\chrome.exe"),
    (Join-Path $env:LOCALAPPDATA "Google\Chrome\Application\chrome.exe")
) | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) }

$ChromePath = $ChromeCandidates | Select-Object -First 1
if (-not $ChromePath) {
    $ChromeCommand = Get-Command chrome.exe -ErrorAction SilentlyContinue
    if ($ChromeCommand) { $ChromePath = $ChromeCommand.Source }
}

Write-Host "PASS: Human Mode extension folder is ready."
Write-Host "PASS: Manifest V$($Manifest.manifest_version), extension version $($Manifest.version)."
if ($ChromePath) {
    $ChromeVersion = (Get-Item -LiteralPath $ChromePath).VersionInfo.ProductVersion
    Write-Host "PASS: Google Chrome $ChromeVersion is available."
} else {
    Write-Warning "Google Chrome was not found in the usual locations."
}

try {
    $Health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -Method Get -TimeoutSec 2
    Write-Host "PASS: The local Human Mode app is connected."
} catch {
    Write-Warning "Start the local Human Mode app before reviewing the extension."
}

Write-Host "NEXT: In Chrome, use Developer mode, Load unpacked, and choose the browser_extension folder."
Write-Host "Chrome must keep installation, pinning, and website permission as visible reviewer actions."

if ($Open) {
    if (-not $ChromePath) { throw "Google Chrome is required for -Open." }
    Start-Process -FilePath $ChromePath -ArgumentList "chrome://extensions"
    Start-Process -FilePath "explorer.exe" -ArgumentList @($ExtensionDirectory)
}
