@echo off
rem Запуск в один крок (Windows): створює .venv, встановлює залежності,
rem формує звіт і відкриває PDF. Аргументи передаються в main.py, напр.: run.bat --months 3
setlocal
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.10+ not found. Install it from https://www.python.org/downloads/
    exit /b 1
)

if not exist .venv\Scripts\python.exe (
    echo Creating virtual environment...
    python -m venv .venv || exit /b 1
)

echo Installing dependencies...
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt || exit /b 1

.venv\Scripts\python main.py %*
if errorlevel 1 exit /b 1

if exist output\report.pdf (
    echo Report: %cd%\output\report.pdf
    start "" "output\report.pdf"
)
endlocal
