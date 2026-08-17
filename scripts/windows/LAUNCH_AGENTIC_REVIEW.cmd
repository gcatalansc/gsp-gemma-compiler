@echo off
setlocal
set "ROOT=%~dp0..\.."
cd /d "%ROOT%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\scripts\launch_agentic_review.ps1"
if errorlevel 1 (
  echo.
  echo Fallo el inicio de la revision agentica ciega. Revisa el error anterior.
  pause
)
