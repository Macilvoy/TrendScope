
@echo off
setlocal

for %%I in ("%~dp0..\..\..\..") do set "REPO_ROOT=%%~fI"
cd /d "%REPO_ROOT%"

if not exist ".venv\Scripts\python.exe" (
    echo TrendScope Python virtual environment was not found.
    pause
    exit /b 1
)

start "" "http://127.0.0.1:8765"

".venv\Scripts\python.exe" "benchmarks\local_llm\v2\dashboard\server.py"

pause
