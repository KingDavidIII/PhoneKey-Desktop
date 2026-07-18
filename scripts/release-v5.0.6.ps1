[CmdletBinding()]
param(
    [switch]$SkipTests
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

$Version = "5.0.6"
$Tag = "v$Version"

function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$Arguments = @(),

        [Parameter(Mandatory = $true)]
        [string]$FailureMessage,

        [switch]$IgnoreFailure
    )

    & $FilePath @Arguments
    $ExitCode = $LASTEXITCODE

    if ($ExitCode -ne 0 -and -not $IgnoreFailure) {
        throw ("{0} Exit code: {1}." -f $FailureMessage, $ExitCode)
    }

    return $ExitCode
}

if (-not (Test-Path -LiteralPath ".git" -PathType Container)) {
    throw "Run this inside the PhoneKey Desktop Git repository."
}

$Branch = (& git branch --show-current).Trim()
if ($Branch -ne "main") {
    throw "Release rescue must run on the main branch. Current branch: $Branch"
}

Write-Host "Preparing PhoneKey Desktop $Version..." -ForegroundColor Cyan

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    & (Join-Path $PSScriptRoot "setup.ps1")
}

$ActualVersion = (& $Python -c "from app import __version__; print(__version__)").Trim()
if ($ActualVersion -ne $Version) {
    throw "app/__init__.py reports $ActualVersion instead of $Version."
}

$ProjectVersion = (& $Python -c "import tomllib, pathlib; print(tomllib.loads(pathlib.Path('pyproject.toml').read_text(encoding='utf-8'))['project']['version'])").Trim()
if ($ProjectVersion -ne $Version) {
    throw "pyproject.toml reports $ProjectVersion instead of $Version."
}

if (-not $SkipTests) {
    Invoke-Native `
        -FilePath $Python `
        -Arguments @("-m", "compileall", "-q", "app", "tests", "server.py") `
        -FailureMessage "Compilation checks failed."

    Invoke-Native `
        -FilePath $Python `
        -Arguments @("-m", "pytest") `
        -FailureMessage "Automated tests failed."
}

Invoke-Native `
    -FilePath "git" `
    -Arguments @("add", "-A") `
    -FailureMessage "Unable to stage release changes."

& git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    Invoke-Native `
        -FilePath "git" `
        -Arguments @("commit", "-m", "chore(release): prepare PhoneKey Desktop v5.0.6") `
        -FailureMessage "Unable to commit release changes."
}
else {
    Write-Host "No uncommitted release changes were found." -ForegroundColor DarkGray
}

Invoke-Native `
    -FilePath "git" `
    -Arguments @("push", "origin", "main") `
    -FailureMessage "Unable to push main."

Invoke-Native `
    -FilePath "git" `
    -Arguments @("tag", "-d", $Tag) `
    -FailureMessage "Unable to remove the old local tag." `
    -IgnoreFailure | Out-Null

Invoke-Native `
    -FilePath "git" `
    -Arguments @("push", "origin", "--delete", $Tag) `
    -FailureMessage "Unable to remove the old remote tag." `
    -IgnoreFailure | Out-Null

Invoke-Native `
    -FilePath "git" `
    -Arguments @("tag", "-a", $Tag, "-m", "PhoneKey Desktop v5.0.6") `
    -FailureMessage "Unable to create the corrected release tag."

Invoke-Native `
    -FilePath "git" `
    -Arguments @("push", "origin", $Tag) `
    -FailureMessage "Unable to push the corrected release tag."

Write-Host ""
Write-Host "Release trigger pushed successfully." -ForegroundColor Green
Write-Host "GitHub Actions will now create:" -ForegroundColor Green
Write-Host "  PhoneKeySetup-$Version-x64.exe" -ForegroundColor Cyan
Write-Host "  PhoneKey-Portable-$Version-x64.zip" -ForegroundColor Cyan
Write-Host "  SHA256SUMS.txt" -ForegroundColor Cyan

$GitHubCli = Get-Command "gh.exe" -ErrorAction SilentlyContinue
if ($null -ne $GitHubCli) {
    Write-Host ""
    Write-Host "Waiting for the GitHub Actions release run..." -ForegroundColor Cyan
    Start-Sleep -Seconds 5

    & $GitHubCli.Source run list `
        --workflow "Build Windows release" `
        --branch $Tag `
        --limit 1

    Write-Host ""
    Write-Host "Use this command to watch the run if it is still starting:" -ForegroundColor DarkGray
    Write-Host "  gh run watch --exit-status" -ForegroundColor DarkGray
}
else {
    Write-Host ""
    Write-Host "Open the repository's Actions tab to watch the build." -ForegroundColor Yellow
}
