@echo off
rem Data Inspector installer for Windows.
rem Prefers uv when it is on PATH, otherwise creates .venv and uses pip.
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

where uv >nul 2>nul
if not errorlevel 1 (
    echo uv found, building the environment with uv...
    uv venv
    uv sync --extra dev
    goto verify
)

set PY=python
where py >nul 2>nul
if not errorlevel 1 set PY=py
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo Python 3.11 or newer was not found.
    echo Install it from https://www.python.org/downloads/ and tick
    echo "Add Python to PATH" in the installer, then run this script again.
    pause
    exit /b 1
)

echo Creating a virtual environment with %PY%...
%PY% -m venv .venv
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -e ".[dev]"

:verify
".venv\Scripts\python.exe" -c "import pandas, numpy, scipy, PySide6, matplotlib, chardet" >nul 2>nul
if errorlevel 1 (
    echo Dependency check failed, see the messages above.
    pause
    exit /b 1
)
echo.
echo Installation finished successfully.
echo Start the program with run.bat
echo Russian interface: run.bat --lang ru
pause
