@echo off
setlocal
cd /d "%~dp0"

echo ================================================
echo   XLSX-PDF Reconciler - Excel to Excel
echo ================================================
echo.

if exist ".venv\Scripts\python.exe" goto env_ready

echo [1/3] Creating Python virtual environment...
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3.11 -m venv .venv
if errorlevel 1 goto use_python
goto env_ready

:use_python
echo Trying the default python command. It must be Python 3.11 or newer.
python -m venv .venv
if errorlevel 1 goto python_error

:env_ready
if not exist ".venv\Scripts\python.exe" goto python_error
".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 goto python_version_error

echo [1/3] Python environment is ready.
if not exist ".venv\.deps_installed" (
    echo [2/3] Installing application dependencies. This is needed only once...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if errorlevel 1 goto pip_error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto pip_error
    echo installed> ".venv\.deps_installed"
) else (
    echo [2/3] Existing application dependencies found.
)

if defined TESSERACT_CMD goto tesseract_ready
where tesseract >nul 2>nul
if errorlevel 1 (
    echo WARNING: Tesseract was not found in PATH.
    echo PDF text extraction can still run, but scanned pages need Tesseract OCR.
    echo Install Tesseract with Vietnamese and English language packs, then restart.
    echo.
)

:tesseract_ready
echo [3/3] Launching the only operator application: app.py
echo Do not launch old OCR Human Review pages or files from another folder.
echo Local URL: http://127.0.0.1:8504
echo Build: v1.2.0-ADDRESS-INFERENCE-FALLBACK
echo Press Ctrl+C in this window to stop the application.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8504
if errorlevel 1 (
    echo.
    echo The application stopped with an error. Read the message above.
    pause
)
exit /b 0

:python_error
echo Could not create the virtual environment. Install Python 3.11+ and try again.
pause
exit /b 1

:python_version_error
echo The existing .venv uses Python older than 3.11. Delete .venv and install Python 3.11+ before retrying.
pause
exit /b 1

:pip_error
echo Dependency installation failed. Check internet/proxy access for pip, then run again.
pause
exit /b 1
