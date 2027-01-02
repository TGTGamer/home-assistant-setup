@rem Licensed under FCL-1.0-MIT. See LICENSE in the project root.
@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0RemoteTools.ps1"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" echo Setup failed. Check the error above.
pause
exit /b %RC%
