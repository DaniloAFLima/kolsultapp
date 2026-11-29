@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Missing virtual environment at .venv\Scripts\python.exe
    echo Please create the Python .venv and install backend dependencies first.
    pause
    exit /b 1
)

echo ============================================================================
echo  Refreshing Greater Gothenburg JobTech / Platsbanken ads and SQLite metrics
echo  (Reuses cached LLM enrichments where source content is unchanged)
echo ============================================================================
echo.

.\.venv\Scripts\python.exe -m app.etl.pipeline --refresh-jobtech
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if "%EXIT_CODE%"=="0" (
    echo [OK] Data refresh completed successfully.
) else (
    echo [ERROR] Data refresh exited with code %EXIT_CODE%.
)

pause
exit /b %EXIT_CODE%
