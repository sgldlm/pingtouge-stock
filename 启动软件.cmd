@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0server.py"
  exit /b
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3 is required. Please install it from python.org.
  pause
  exit /b 1
)
python "%~dp0server.py"
