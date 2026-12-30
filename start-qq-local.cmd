@echo off
setlocal DisableDelayedExpansion
set "PY=%~dp0output\astrbot-local\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo AstrBot environment missing. See deploy\astrbot\README.md
  pause
  exit /b 1
)
"%PY%" -E -s -B -X utf8 "%~dp0deploy\astrbot\windows_local.py" %*
if errorlevel 1 (
  if "%~1"=="" pause
  exit /b 1
)
exit /b 0
