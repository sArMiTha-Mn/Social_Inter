@echo off
setlocal
set "STARTUP_SCRIPT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\IntraSocialAutoStart.bat"

if exist "%STARTUP_SCRIPT%" (
    del /f /q "%STARTUP_SCRIPT%"
    echo Removed "%STARTUP_SCRIPT%".
) else (
    echo Auto-start script was not found in Startup folder.
)

schtasks /Delete /TN "IntraSocialAutoStart" /F >nul 2>&1
echo Auto-start disabled.
endlocal
