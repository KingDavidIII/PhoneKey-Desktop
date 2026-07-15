[CmdletBinding()]
param(
    [switch]$SkipTests
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $Root

function Invoke-NativeCommand {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,

        [Parameter()]
        [string[]]$ArgumentList = @(),

        [Parameter(Mandatory = $true)]
        [string]$FailureMessage
    )

    & $FilePath @ArgumentList
    $ExitCode = $LASTEXITCODE
    if ($ExitCode -ne 0) {
        throw ("{0} Exit code: {1}." -f $FailureMessage, $ExitCode)
    }
}

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "The build environment is missing. Run INSTALL_PHONEKEY.bat or scripts\setup.ps1 first."
}

if (-not $SkipTests) {
    Invoke-NativeCommand `
        -FilePath $Python `
        -ArgumentList @("-m", "compileall", "-q", "app", "tests", "server.py") `
        -FailureMessage "Python compilation checks failed."

    Invoke-NativeCommand `
        -FilePath $Python `
        -ArgumentList @("-m", "pytest") `
        -FailureMessage "Automated tests failed; the application build was cancelled."
}

Remove-Item -LiteralPath (Join-Path $Root "build") -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $Root "dist") -Recurse -Force -ErrorAction SilentlyContinue

Invoke-NativeCommand `
    -FilePath $Python `
    -ArgumentList @((Join-Path $Root "build-support\generate_version_info.py")) `
    -FailureMessage "Unable to generate Windows version metadata."

Invoke-NativeCommand `
    -FilePath $Python `
    -ArgumentList @(
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        (Join-Path $Root "phonekey-desktop.spec")
    ) `
    -FailureMessage "PyInstaller failed to build PhoneKey."

$Bundle = Join-Path $Root "dist\PhoneKey"
$Executable = Join-Path $Bundle "PhoneKey.exe"
$RuntimeDirectory = Join-Path $Bundle "_internal"

if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
    throw ("Build completed without producing {0}." -f $Executable)
}

if (-not (Test-Path -LiteralPath $RuntimeDirectory -PathType Container)) {
    throw ("Build completed without the required runtime directory: {0}." -f $RuntimeDirectory)
}

Write-Host ""
Write-Host "Application build complete:" -ForegroundColor Green
Write-Host ("  {0}" -f $Executable) -ForegroundColor Cyan
