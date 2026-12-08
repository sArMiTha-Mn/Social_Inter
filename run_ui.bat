@echo off
cd /d "%~dp0"
if exist "venv\Scripts\activate.bat" (
    call "venv\Scripts\activate.bat"
)
python scripts\network_info.py
if exist "certs\cert.pem" if exist "certs\key.pem" (
    findstr /B /C:"TLS_ENABLED=true" .env >nul 2>&1
    if not errorlevel 1 (
        echo Starting IntraSocial UI with HTTPS on 0.0.0.0:8501 ...
        streamlit run frontend\streamlit_app.py --server.address 0.0.0.0 --server.port 8501 --server.sslCertFile certs\cert.pem --server.sslKeyFile certs\key.pem
        exit /b
    )
)
echo Starting IntraSocial UI on http://0.0.0.0:8501 ...
streamlit run frontend\streamlit_app.py --server.address 0.0.0.0 --server.port 8501
