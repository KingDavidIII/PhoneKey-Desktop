[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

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
        $CommandText = (($FilePath, ($ArgumentList -join " ")) -join " ").Trim()
        throw ("{0} Exit code: {1}. Command: {2}" -f $FailureMessage, $ExitCode, $CommandText)
    }
}

function New-PhoneKeyVirtualEnvironment {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$EnvironmentPath
    )

    $PythonLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
    if ($null -ne $PythonLauncher) {
        Invoke-NativeCommand `
            -FilePath $PythonLauncher.Source `
            -ArgumentList @("-3.11", "-m", "venv", $EnvironmentPath) `
            -FailureMessage "Unable to create the Python 3.11 virtual environment."
        return
    }

    $PythonCommand = Get-Command "python.exe" -ErrorAction SilentlyContinue
    if ($null -eq $PythonCommand) {
        throw "Python 3.11 was not found. Install Python 3.11 only on this development computer, or build the end-user installer through GitHub Actions."
    }

    Invoke-NativeCommand `
        -FilePath $PythonCommand.Source `
        -ArgumentList @(
            "-c",
            "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)"
        ) `
        -FailureMessage "The python.exe on PATH is not Python 3.11."

    Invoke-NativeCommand `
        -FilePath $PythonCommand.Source `
        -ArgumentList @("-m", "venv", $EnvironmentPath) `
        -FailureMessage "Unable to create the Python 3.11 virtual environment."
}

$VirtualEnvironment = Join-Path $Root ".venv"
$Python = Join-Path $VirtualEnvironment "Scripts\python.exe"

if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    if (Test-Path -LiteralPath $VirtualEnvironment) {
        Remove-Item -LiteralPath $VirtualEnvironment -Recurse -Force
    }

    Write-Host "Creating PhoneKey development environment..." -ForegroundColor Cyan
    New-PhoneKeyVirtualEnvironment -EnvironmentPath $VirtualEnvironment
}

Invoke-NativeCommand `
    -FilePath $Python `
    -ArgumentList @("-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip") `
    -FailureMessage "Unable to update pip."

Invoke-NativeCommand `
    -FilePath $Python `
    -ArgumentList @(
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--upgrade",
        "-r",
        (Join-Path $Root "requirements-dev.txt")
    ) `
    -FailureMessage "Unable to install PhoneKey build dependencies."

Invoke-NativeCommand `
    -FilePath $Python `
    -ArgumentList @("-m", "pip", "check") `
    -FailureMessage "The PhoneKey Python environment contains incompatible packages."

Invoke-NativeCommand `
    -FilePath $Python `
    -ArgumentList @(
        "-c",
        "import httpx2; from fastapi.testclient import TestClient; print('TestClient dependencies verified.')"
    ) `
    -FailureMessage "FastAPI test dependencies could not be imported."

Write-Host ""
Write-Host "PhoneKey development environment is ready." -ForegroundColor Green
Write-Host ("Python: {0}" -f $Python) -ForegroundColor DarkGray
