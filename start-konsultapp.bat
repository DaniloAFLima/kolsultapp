@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\uvicorn.exe" (
    echo [ERROR] Missing virtual environment at .venv\Scripts\uvicorn.exe
    echo Please create the Python .venv and install backend dependencies first.
    pause
    exit /b 1
)

if not exist "frontend\node_modules" (
    echo [ERROR] Missing frontend\node_modules.
    echo Run "npm.cmd install" inside frontend\ first.
    pause
    exit /b 1
)

echo Starting backend on http://127.0.0.1:8000 ...
start "KonsultApp Backend (FastAPI :8000)" /D "%~dp0" cmd /k "cd /d "%~dp0" && .\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000"

echo Starting frontend on http://localhost:5173 ...
start "KonsultApp Frontend (Vite :5173)" /D "%~dp0frontend" cmd /k "cd /d "%~dp0frontend" && npm.cmd run dev"

echo Waiting 3 seconds before opening http://localhost:5173 ...
timeout /t 3 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Both server windows are open. Close those two terminal windows to stop the app cleanly.
endlocal
