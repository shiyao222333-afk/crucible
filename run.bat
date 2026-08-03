@echo off
chcp 437 >nul
title Albedo v0.2.0 - Knowledge Refiner (headless watcher)
setlocal enabledelayedexpansion
set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
cd /d "%PROJECT_DIR%"

echo **************************************************
echo   * Albedo v0.2.0 (Knowledge Refiner)  * Opus Magnum Front-Half
echo   * Headless transit watcher (no web UI)
echo **************************************************
echo.

REM --- Python: prefer project venv; create if missing; fallback to system python ---
if exist "%PROJECT_DIR%\venv\Scripts\python.exe" (
    set "PY=%PROJECT_DIR%\venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        echo [SETUP] First run: creating venv and installing dependencies...
        python -m venv "%PROJECT_DIR%\venv" && "%PROJECT_DIR%\venv\Scripts\python.exe" -m pip install -r "%PROJECT_DIR%\requirements.txt"
        if exist "%PROJECT_DIR%\venv\Scripts\python.exe" (
            set "PY=%PROJECT_DIR%\venv\Scripts\python.exe"
        ) else (
            set "PY=python"
        )
    ) else (
        set "PY=python"
    )
)

REM --- Windowless interpreter (pythonw.exe): watcher must not pop a console window ---
if exist "%PROJECT_DIR%\venv\Scripts\pythonw.exe" (
    set "PYW=%PROJECT_DIR%\venv\Scripts\pythonw.exe"
) else (
    set "PYW=%PY%"
)

REM --- Dependency check (core deps; streamlit UI removed) ---
%PY% -c "import numpy, yaml, dotenv" >nul 2>&1
if errorlevel 1 (
    echo [INSTALL] Installing dependencies...
    %PY% -m pip install -r "%PROJECT_DIR%\requirements.txt"
)

REM --- Cleanup stale watcher instance (PID lock) ---
echo [CLEAN] Cleaning stale watcher instance...
if exist "%PROJECT_DIR%\.watcher.pid" (
    for /f %%p in (%PROJECT_DIR%\.watcher.pid) do (
        taskkill /PID %%p /F >nul 2>&1
    )
    del /q "%PROJECT_DIR%\.watcher.pid" >nul 2>&1
)

REM --- Launch watcher (resident headless process) ---
echo [START] Albedo transit watcher (resident, headless)...
start "" "%PYW%" -m watcher.run
if errorlevel 1 (
    echo [ERROR] Failed to launch watcher.
    exit /b 1
)

echo [OK] Albedo watcher launched. It monitors the transit folder automatically.
echo      (Single-instance enforced by .watcher.pid lock)
exit /b 0
