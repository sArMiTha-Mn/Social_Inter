@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "PROJECT_DIR=%%~fI"
set "LAUNCHER=%PROJECT_DIR%\start_intrasocial.bat"
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "STARTUP_SCRIPT=%STARTUP_DIR%\IntraSocialAutoStart.bat"

if not exist "%LAUNCHER%" (
    echo ERROR: Could not find "%LAUNCHER%"
    exit /b 1
)

if not exist "%STARTUP_DIR%" mkdir "%STARTUP_DIR%"

(
    echo @echo off
    echo cd /d "%PROJECT_DIR%"
    echo call "%LAUNCHER%"
) > "%STARTUP_SCRIPT%"

if errorlevel 1 (
    echo ERROR: Failed to write "%STARTUP_SCRIPT%"
    exit /b 1
)

echo.
echo SUCCESS: Created "%STARTUP_SCRIPT%"
echo IntraSocial will now start automatically whenever you sign in to Windows.
echo To remove auto-start later, run scripts\uninstall_autostart.bat
endlocal
