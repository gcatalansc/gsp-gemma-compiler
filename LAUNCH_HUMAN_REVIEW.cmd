@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch_human_review.ps1"
if errorlevel 1 (
  echo.
  echo Human review launcher failed. See the error above.
  pause
)
