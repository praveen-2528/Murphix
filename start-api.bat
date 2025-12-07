@echo off
echo ========================================
echo    Murphix - AI Desktop Assistant
echo ========================================
echo.

:: Check Python
echo [1/3] Checking Python installation...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    pause
    exit /b 1
)

:: Install Python dependencies
echo [2/3] Installing Python dependencies...
pip install -r requirements.txt --quiet

:: Start the API server in the background
echo [3/3] Starting API server...
start "Murphix API" /min cmd /c "python api_server.py"

:: Wait for API to start
timeout /t 3 /nobreak >nul

echo.
echo ========================================
echo API Server started at http://127.0.0.1:8765
echo.
echo Now run the Tauri app:
echo   cd murphix-ui
echo   npm run tauri dev
echo ========================================
echo.
pause
