@rem Licensed under FCL-1.0-MIT. See LICENSE in the project root.
@echo off
setlocal
set "SETUP_DIR=%~dp0"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
"%PS%" -NoProfile -Command "if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Start-Process -FilePath (Join-Path $env:SETUP_DIR 'Setup.cmd') -Verb RunAs -ErrorAction Stop; exit 42 }"
if %errorlevel% equ 42 exit /b 0
if errorlevel 1 goto failed
"%PS%" -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Install.ps1"
if errorlevel 1 goto failed
echo Setup complete.
pause
exit /b 0
:failed
echo Setup did not finish. Check the error above before retrying.
pause
exit /b 1
