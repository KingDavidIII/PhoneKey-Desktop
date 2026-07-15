$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Remove-Item -Recurse -Force ".\build", ".\dist", ".\release" -ErrorAction SilentlyContinue
Get-ChildItem -Recurse -Directory -Force | Where-Object {
    $_.Name -in @("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache")
} | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "Generated build files were removed." -ForegroundColor Green
