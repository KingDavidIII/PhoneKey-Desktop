[CmdletBinding()]
param(
    [switch]$SkipTests,
    [switch]$NoLaunch
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

try {
    Write-Host ""
    Write-Host "PhoneKey build and installation" -ForegroundColor Cyan
    Write-Host "================================" -ForegroundColor DarkGray

    & (Join-Path $PSScriptRoot "setup.ps1")

    if ($SkipTests) {
        & (Join-Path $PSScriptRoot "build.ps1") -SkipTests
    }
    else {
        & (Join-Path $PSScriptRoot "build.ps1")
    }

    if ($NoLaunch) {
        & (Join-Path $PSScriptRoot "install.ps1") -SkipBuild -NoLaunch
    }
    else {
        & (Join-Path $PSScriptRoot "install.ps1") -SkipBuild
    }

    Write-Host ""
    Write-Host "PhoneKey is ready to use." -ForegroundColor Green
    exit 0
}
catch {
    Write-Host ""
    Write-Host "PhoneKey installation failed." -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ""
    Write-Host "No incomplete installation was left behind." -ForegroundColor Yellow
    exit 1
}
