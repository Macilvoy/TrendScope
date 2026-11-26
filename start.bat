@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%CD%"

if not exist ".venv\Scripts\python.exe" (
  echo Run install.bat first.
  pause
  exit /b 1
)
if not exist "frontend\node_modules" (
  echo Frontend dependencies missing. Run install.bat first.
  pause
  exit /b 1
)

echo Starting TrendScope backend...
start "TrendScope Backend" /D "%ROOT%\backend" cmd /k ""%ROOT%\.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo Waiting for backend...
timeout /t 3 /nobreak >nul

echo Starting TrendScope frontend...
start "TrendScope Frontend" /D "%ROOT%\frontend" cmd /k "npm run dev -- --host 127.0.0.1"

timeout /t 4 /nobreak >nul
set "URL=http://127.0.0.1:5173"
rem Use Windows' registered default browser instead of forcing Edge/Chrome.
start "" "%URL%"
echo TrendScope is running. Close the backend/frontend windows to stop it.
