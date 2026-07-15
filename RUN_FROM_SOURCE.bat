@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\scripts\setup.ps1"
  if errorlevel 1 (
    echo Setup failed.
    pause
    exit /b 1
  )
)
start "" ".venv\Scripts\pythonw.exe" "server.py"
