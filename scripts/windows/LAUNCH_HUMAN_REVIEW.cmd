@echo off
setlocal
set "ROOT=%~dp0..\.."
cd /d "%ROOT%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\scripts\launch_human_review.ps1"
if errorlevel 1 (
  echo.
  echo Human review launcher failed. See the error above.
  pause
)
