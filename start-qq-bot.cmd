@echo off
setlocal DisableDelayedExpansion
set "PY=%~dp0output\astrbot-local\venv\Scripts\pythonw.exe"
if not exist "%PY%" (
  echo AstrBot environment missing. See deploy\astrbot\PRODUCTION.md
  pause
  exit /b 1
)
start "" "%PY%" -E -s -B -X utf8 "%~dp0deploy\astrbot\windows_bot.py"
