@echo off

title SplatKatalog Runner

cd /d "%~dp0"

echo ========================================
echo Starting SplatKatalog
echo ========================================

REM ========================================
REM ACTIVATE APP VENV
REM ========================================
if not exist venv\Scripts\activate.bat (
    echo venv not found - run setup.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate

REM ========================================
REM RUN APP
REM ========================================
python -m app.main

if errorlevel 1 pause
