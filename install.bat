@echo off
rem Data Inspector installer for Windows.
rem Tier 1, uv is already on PATH.
rem Tier 2, uv was installed by an earlier run into the user profile.
rem Tier 3, Python exists but uv does not, use venv and pip.
rem Tier 4, nothing exists, download uv, then a standalone Python 3.12.
rem Needs an internet connection on tiers 1, 2 and 4. Windows 10 or 11.
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set UVBIN=%USERPROFILE%\.local\bin
set UV=uv

where uv >nul 2>nul
if not errorlevel 1 goto use_uv

if exist "%UVBIN%\uv.exe" goto use_cached_uv

set PY=python
where py >nul 2>nul
if not errorlevel 1 set PY=py
%PY% --version >nul 2>nul
if errorlevel 1 goto bootstrap
goto use_python

:use_cached_uv
set UV=%UVBIN%\uv.exe
goto use_uv

:bootstrap
echo Neither uv nor Python was found on this machine.
echo Downloading uv, about 15 MB, please wait.
powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
if not exist "%UVBIN%\uv.exe" goto bootstrap_failed
set UV=%UVBIN%\uv.exe
goto use_uv

:bootstrap_failed
echo The download failed. Check the internet connection and run this
echo script again, or install Python 3.11 or newer from
echo https://www.python.org/downloads/ with Add Python to PATH ticked.
pause
exit /b 1

:use_uv
echo Building the environment with uv...
"%UV%" venv --python 3.12
if errorlevel 1 "%UV%" python install 3.12
if errorlevel 1 "%UV%" venv --python 3.12
if errorlevel 1 goto uv_failed
"%UV%" sync --extra dev
if errorlevel 1 goto uv_failed
goto verify

:uv_failed
echo uv could not build the environment, see the messages above.
pause
exit /b 1

:use_python
echo Creating a virtual environment with %PY%...
%PY% -m venv .venv
if errorlevel 1 goto python_failed
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -e ".[dev]"
if errorlevel 1 goto python_failed
goto verify

:python_failed
echo Python is older than 3.11 or broken. Install a newer version from
echo https://www.python.org/downloads/ and tick Add Python to PATH.
pause
exit /b 1

:verify
if not exist ".venv\Scripts\python.exe" (
    echo The environment was not created.
    pause
    exit /b 1
)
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
