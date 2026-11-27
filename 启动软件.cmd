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
  echo 需要 Python 3。本电脑未检测到 Python，请先从 python.org 安装。
  pause
  exit /b 1
)
python "%~dp0server.py"
