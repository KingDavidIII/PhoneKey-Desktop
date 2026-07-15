@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo.
echo PhoneKey Desktop - Build Windows Release
echo ========================================
echo.

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File ".\scripts\build-release.ps1"
set "PHONEKEY_EXIT_CODE=%ERRORLEVEL%"

if not "%PHONEKEY_EXIT_CODE%"=="0" (
    echo.
    echo Release build failed. The detailed error is shown above.
    pause
    exit /b %PHONEKEY_EXIT_CODE%
)

echo.
echo Release files are available in the release folder.
pause
exit /b 0
