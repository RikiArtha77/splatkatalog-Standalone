@echo off

title SplatKatalog DEVELOPER SETUP

echo ========================================
echo SplatKatalog developer setup
echo ========================================
echo Requirements: Python 3.10
echo.

REM =========================
REM CHECK PYTHON 3.10
REM =========================
py -3.10 --version >nul 2>&1
if errorlevel 1 (
    echo Python 3.10 not found! Install it from python.org
    pause
    exit /b 1
)

REM =========================
REM CREATE VENV
REM =========================
if not exist venv (
    py -3.10 -m venv venv
)

call venv\Scripts\activate
python -m pip install --upgrade pip setuptools wheel

REM =========================
REM INSTALL PYTHON DEPENDENCIES
REM =========================
pip install -r requirements.txt
if errorlevel 1 goto :error

python -c "import torch, plyfile, PyQt6, diff_gaussian_rasterization; print('PyTorch', torch.__version__, '- CUDA available:', torch.cuda.is_available())"
if errorlevel 1 goto :error

echo.
echo ========================================
echo SETUP COMPLETE - start the app with run.bat
echo ========================================
pause
exit /b 0

:error
echo.
echo ========================================
echo SETUP FAILED - see the error above.
echo ========================================
pause
exit /b 1
