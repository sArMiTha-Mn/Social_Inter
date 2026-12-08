@echo off
setlocal
cd /d "%~dp0"

if not exist "data\logs" mkdir "data\logs"

netstat -ano | findstr /R ":8000 .*LISTENING" >nul 2>&1
if errorlevel 1 (
    echo Starting IntraSocial FastAPI backend ^(minimized^)...
    start "IntraSocial API" /min cmd /c "call run_api.bat > data\logs\api.log 2>&1"
) else (
    echo IntraSocial FastAPI backend is already running on port 8000.
)

powershell -NoProfile -Command "Start-Sleep -Seconds 2"

netstat -ano | findstr /R ":8501 .*LISTENING" >nul 2>&1
if errorlevel 1 (
    echo Starting IntraSocial Streamlit UI ^(minimized^)...
    start "IntraSocial UI" /min cmd /c "call run_ui.bat > data\logs\ui.log 2>&1"
) else (
    echo IntraSocial Streamlit UI is already running on port 8501.
)

powershell -NoProfile -Command "Start-Sleep -Seconds 5"

if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" scripts\network_info.py
) else (
    python scripts\network_info.py
)

echo.
echo Logs saved in data\logs\api.log and data\logs\ui.log
echo Run stop_intrasocial.bat to stop both servers.
endlocal
