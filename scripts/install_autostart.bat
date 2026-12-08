@echo off
setlocal
set "ROOT=%~dp0.."
for %%I in ("%ROOT%") do set "PROJECT_DIR=%%~fI"
set "LAUNCHER=%PROJECT_DIR%\start_intrasocial.bat"

if not exist "%LAUNCHER%" (
    echo ERROR: Could not find "%LAUNCHER%"
    exit /b 1
)

echo Registering IntraSocial auto-start task on Windows logon...
schtasks /Create /TN "IntraSocialAutoStart" /TR "\"%LAUNCHER%\"" /SC ONLOGON /F
if errorlevel 1 (
    echo.
    echo Failed to register Task Scheduler job. Try running as Administrator,
    echo or copy a shortcut of "%LAUNCHER%" into shell:startup.
    exit /b 1
)

echo.
echo SUCCESS: IntraSocial will now start automatically whenever you sign in to Windows.
echo To remove auto-start later, run scripts\uninstall_autostart.bat
endlocal
