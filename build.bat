@echo off
setlocal

echo === AppAutoDelete Build Script ===
echo.

REM Create virtual environment if it doesn't exist
if not exist venv (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment. Make sure Python is installed.
        pause
        exit /b 1
    )
)

echo Activating virtual environment...
call venv\Scripts\activate.bat

echo Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo Building executable...
pyinstaller --onefile ^
    --windowed ^
    --name AppAutoDelete ^
    --collect-all pystray ^
    --collect-all PIL ^
    --hidden-import winreg ^
    --hidden-import psutil ^
    main.py

if errorlevel 1 (
    echo ERROR: PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo ============================================
echo Build complete!
echo Executable: dist\AppAutoDelete.exe
echo ============================================
pause
