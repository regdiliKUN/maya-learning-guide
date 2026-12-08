@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1" %*
if errorlevel 1 (
  echo Uninstallation failed. Please read the message above.
  pause
  exit /b 1
)
pause
