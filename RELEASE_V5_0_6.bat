@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File ".\scripts\release-v5.0.6.ps1"
if errorlevel 1 (
  echo.
  echo PhoneKey release rescue failed.
  pause
  exit /b 1
)
echo.
echo PhoneKey v5.0.6 release has been triggered.
pause
