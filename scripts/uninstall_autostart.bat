@echo off
setlocal
echo Removing IntraSocial auto-start task from Windows Task Scheduler...
schtasks /Delete /TN "IntraSocialAutoStart" /F
if errorlevel 1 (
    echo Task "IntraSocialAutoStart" was not found or could not be removed.
    exit /b 1
)
echo Auto-start task removed.
endlocal
