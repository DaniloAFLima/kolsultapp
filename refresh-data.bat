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
echo  Refreshing Consultancies ^& Staffing + Direct Employers across all 4 Hubs
echo  JobTech / Platsbanken ads + SQLite metrics (reuses cached LLM enrichments)
echo ============================================================================
echo.

.\.venv\Scripts\python.exe -m app.etl.pipeline --regions all --include-direct --refresh-jobtech
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if "%EXIT_CODE%"=="0" (
    echo [OK] Data refresh completed successfully.
) else (
    echo [ERROR] Data refresh exited with code %EXIT_CODE%.
)

pause
exit /b %EXIT_CODE%
