$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path ".venv\Scripts\pythonw.exe")) {
    throw "Run scripts\setup.ps1 first."
}

Start-Process -FilePath ".\.venv\Scripts\pythonw.exe" -ArgumentList "server.py" -WorkingDirectory $Root
