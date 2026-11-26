@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo TrendScope - Windows installation
echo ============================================

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.13 from https://www.python.org/downloads/
  echo Enable "Add Python to PATH" and the Python Launcher.
  pause
  exit /b 1
)

py -3.13 --version
if errorlevel 1 (
  echo Python 3.13 is required. Install it first.
  pause
  exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
  echo Node.js not found. Install Node.js 22 LTS from https://nodejs.org/
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  py -3.13 -m venv .venv
  if errorlevel 1 goto :error
)

echo Installing backend dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 goto :error

if not exist "backend\.env" (
  copy "backend\.env.example" "backend\.env" >nul
  echo Created backend\.env
)

echo Installing frontend dependencies...
cd frontend
call npm install
if errorlevel 1 goto :error
cd ..

if not exist "data\database" mkdir "data\database"
if not exist "data\logs" mkdir "data\logs"

echo.
echo Installation complete.
echo Edit backend\.env to configure API keys.
pause
exit /b 0

:error
echo.
echo Installation failed. Check the error above.
pause
exit /b 1
