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

$ServiceAddress = "http://127.0.0.1:8001"
$ExpectedVersions = [ordered]@{
    api = "human-mode-extension-api/1"
    adapter = "human-mode-live-adapter/0.4"
    snapshot = "human-mode-live-page/0.4"
    result = "human-mode-live-result/0.4"
    profiles = "human-mode-supported-profiles/1"
}

try {
    $Health = Invoke-RestMethod -Uri "$ServiceAddress/api/extension/v1/health" -Method Get -TimeoutSec 2
    if (
        $Health.status -ne "ok" `
        -or $Health.service -ne "human-mode-extension" `
        -or $Health.api_version -ne $ExpectedVersions["api"] `
        -or $Health.transport -ne "loopback" `
        -or $Health.read_only -ne $true
    ) {
        throw "The local service health contract does not match."
    }
    $CapabilityBody = @{ versions = $ExpectedVersions } | ConvertTo-Json -Depth 3 -Compress
    $Capabilities = Invoke-RestMethod `
        -Uri "$ServiceAddress/api/extension/v1/capabilities" `
        -Method Post `
        -ContentType "application/json" `
        -Body $CapabilityBody `
        -TimeoutSec 2
    foreach ($Name in $ExpectedVersions.Keys) {
        if ($Capabilities.versions.$Name -ne $ExpectedVersions[$Name]) {
            throw "The local service version contract does not match."
        }
    }
    if ($Capabilities.compatible -ne $true -or $Capabilities.authority.read_only -ne $true) {
        throw "The local service authority contract does not match."
    }
    $ExpectedModes = @("clearstep", "picturepath", "focus", "trust")
    if ($Capabilities.supported_modes.Count -ne $ExpectedModes.Count) {
        throw "The local service mode contract does not match."
    }
    foreach ($Mode in $ExpectedModes) {
        if ($Mode -notin $Capabilities.supported_modes) {
            throw "The local service mode contract does not match."
        }
    }
    foreach ($Captured in @("page_structure", "accessible_labels", "required_state", "choice_labels")) {
        if ($Capabilities.capture.$Captured -ne $true) {
            throw "The local service page-reading contract does not match."
        }
    }
    foreach ($Excluded in @("field_values", "cookies", "local_storage", "password_values", "query_parameters")) {
        if ($Capabilities.capture.$Excluded -ne $false) {
            throw "The local service privacy contract does not match."
        }
    }
    foreach ($Action in @("click", "fill", "submit", "purchase", "delete", "sign", "navigate", "external_communication")) {
        if ($Capabilities.authority.$Action -ne $false) {
            throw "The local service exposes website action authority."
        }
    }
    $ProfileRegistry = Invoke-RestMethod `
        -Uri "$ServiceAddress/api/extension/v1/profiles" `
        -Method Get `
        -TimeoutSec 2
    if ($ProfileRegistry.schema_version -ne $ExpectedVersions["profiles"] -or $null -eq $ProfileRegistry.profiles) {
        throw "The local supported-page checks do not match."
    }
    Write-Host "PASS: The isolated read-only runtime is connected and compatible."
    Write-Host "PASS: The versioned supported-page checks are available."
} catch {
    Write-Warning "Start the isolated runtime with .\scripts\run_extension_service.ps1 before reviewing the extension."
}

Write-Host "NEXT: In Chrome, use Developer mode, Load unpacked, and choose the browser_extension folder."
Write-Host "Chrome must keep installation, pinning, and website permission as visible reviewer actions."

if ($Open) {
    if (-not $ChromePath) { throw "Google Chrome is required for -Open." }
    Start-Process -FilePath $ChromePath -ArgumentList "chrome://extensions"
    Start-Process -FilePath "explorer.exe" -ArgumentList @($ExtensionDirectory)
}
