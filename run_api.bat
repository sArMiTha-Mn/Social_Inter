@echo off
cd /d "%~dp0"
if exist "venv\Scripts\activate.bat" (
    call "venv\Scripts\activate.bat"
)
if exist "certs\cert.pem" if exist "certs\key.pem" (
    findstr /B /C:"TLS_ENABLED=true" .env >nul 2>&1
    if not errorlevel 1 (
        echo Starting IntraSocial API with HTTPS on 0.0.0.0:8000 ...
        uvicorn app.main:app --host 0.0.0.0 --port 8000 --ssl-keyfile certs\key.pem --ssl-certfile certs\cert.pem
        exit /b
    )
)
echo Starting IntraSocial API on http://0.0.0.0:8000 ...
uvicorn app.main:app --host 0.0.0.0 --port 8000
