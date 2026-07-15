$ErrorActionPreference = "Stop"

$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\PhoneKey"
$StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\PhoneKey"
$DesktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "PhoneKey.lnk"
$StartupKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"

Get-Process -Name "PhoneKey" -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue

Remove-ItemProperty `
    -Path $StartupKey `
    -Name "PhoneKey" `
    -ErrorAction SilentlyContinue

Remove-Item -LiteralPath $DesktopShortcut -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $StartMenuDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $InstallDir -Recurse -Force -ErrorAction SilentlyContinue

Write-Host "PhoneKey was removed from this Windows account." -ForegroundColor Green
