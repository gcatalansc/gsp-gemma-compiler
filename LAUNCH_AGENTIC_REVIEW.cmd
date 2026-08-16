@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch_agentic_review.ps1"
if errorlevel 1 (
  echo.
  echo Fallo el inicio de la revision agentica ciega. Revisa el error anterior.
  pause
)
