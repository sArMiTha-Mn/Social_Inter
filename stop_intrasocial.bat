@echo off
setlocal
echo Stopping IntraSocial servers on ports 8000 and 8501...

for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R ":8000 .*LISTENING"') do (
    taskkill /PID %%P /T /F >nul 2>&1
)

for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R ":8501 .*LISTENING"') do (
    taskkill /PID %%P /T /F >nul 2>&1
)

echo IntraSocial servers stopped.
endlocal
