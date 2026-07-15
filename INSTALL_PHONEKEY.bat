@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo.
echo PhoneKey Desktop - Build and Install
echo ====================================
echo.

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File ".\scripts\build-and-install.ps1"
set "PHONEKEY_EXIT_CODE=%ERRORLEVEL%"

if not "%PHONEKEY_EXIT_CODE%"=="0" (
    echo.
    echo Installation failed. The detailed error is shown above.
    pause
    exit /b %PHONEKEY_EXIT_CODE%
)

echo.
echo Installation completed successfully.
pause
exit /b 0
