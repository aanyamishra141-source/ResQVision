@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ResQVision Launcher

cls
echo ============================================================
echo                 ResQVision - Launcher
echo ============================================================
echo.

REM Find a working Python installation.
set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 --version >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)
if not defined PYTHON_CMD (
    where python >nul 2>nul
    if not errorlevel 1 (
        python --version >nul 2>nul
        if not errorlevel 1 set "PYTHON_CMD=python"
    )
)

if not defined PYTHON_CMD (
    echo [ERROR] Python 3 was not found.
    echo.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo IMPORTANT: During installation, tick "Add Python to PATH".
    echo Then close this window, reopen the extracted project folder, and double-click run.bat again.
    echo.
    pause
    exit /b 1
)

echo [1/3] Python detected:
%PYTHON_CMD% --version

echo.
echo [2/3] Preparing the project environment...
if not exist ".venv\Scripts\python.exe" (
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto :venv_error
)

set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" goto :venv_error

echo Installing/checking required packages (first launch may take a few minutes)...
"%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :pip_error

"%VENV_PY%" -c "import flask, mesa; print('Flask and Mesa are ready.')"
if errorlevel 1 goto :import_error

echo.
echo [3/3] Starting ResQVision...
echo The browser will open automatically when the server is ready.
echo Keep this window open while using ResQVision.
echo Press Ctrl+C here to stop the server.
echo.
"%VENV_PY%" launch.py
if errorlevel 1 (
    echo.
    echo [ERROR] ResQVision stopped because of an error. Read the message above.
    echo If you need help, send a screenshot of this window.
    pause
)
exit /b

:venv_error
echo.
echo [ERROR] Could not create the Python environment.
echo Check that Python 3.10 or newer is installed correctly.
echo.
pause
exit /b 1

:pip_error
echo.
echo [ERROR] Package installation failed. Check your internet connection and try again.
echo If this continues, send a screenshot of this window.
echo.
pause
exit /b 1

:import_error
echo.
echo [ERROR] Flask or Mesa could not be imported after installation.
echo Send a screenshot of this window so the problem can be identified.
echo.
pause
exit /b 1
