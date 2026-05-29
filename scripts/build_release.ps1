# build_release.ps1 – Build an installable LoxBerry plugin ZIP.
#
# The ZIP must have plugin.cfg at its root (no wrapping folder).
# Excludes .git, .github, scripts/, and the release/ dir itself.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\build_release.ps1

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Read version from plugin.cfg
$match = Select-String -Path "plugin.cfg" -Pattern '^\s*VERSION\s*=\s*(.+)$'
if (-not $match) { throw "Could not read VERSION from plugin.cfg" }
$version = $match.Matches[0].Groups[1].Value.Trim()

$releaseDir = Join-Path $root "release"
if (-not (Test-Path $releaseDir)) {
    New-Item -ItemType Directory -Path $releaseDir | Out-Null
}

# Staging folder in %TEMP%
$staging = Join-Path $env:TEMP ("myuplink_build_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $staging | Out-Null

# Items to ship inside the installable plugin ZIP
$include = @(
    "plugin.cfg", "apt", "README.md", "LICENSE", "CHANGELOG.md",
    "postinstall.sh", "uninstall.sh", "preupgrade.sh",
    "daemon", "bin", "config", "webfrontend", "templates", "data"
)

foreach ($item in $include) {
    $src = Join-Path $root $item
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $staging $item) -Recurse -Force
    }
}

$zipPath = Join-Path $releaseDir ("myuplink_v$version.zip")
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Compress-Archive -Path (Join-Path $staging "*") -DestinationPath $zipPath -Force
Remove-Item $staging -Recurse -Force

Write-Host "Built: $zipPath"
