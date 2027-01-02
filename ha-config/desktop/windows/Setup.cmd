@rem Licensed under FCL-1.0-MIT. See LICENSE in the project root.
@echo off
setlocal
set "SETUP_DIR=%~dp0"
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
"%PS%" -NoProfile -Command "$ErrorActionPreference='Stop'; if (([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Double-click Setup.cmd normally from your Windows account.' }; $p=Start-Process -FilePath $env:PS -ArgumentList ('-NoProfile -ExecutionPolicy RemoteSigned -File ' + [char]34 + (Join-Path $env:SETUP_DIR 'Install.ps1') + [char]34) -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
if errorlevel 1 goto failed
"%PS%" -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0RemoteTools.ps1" -TailRemoteOnly -EnableRemoteUnlock
if errorlevel 1 goto failed
echo Setup complete.
pause
exit /b 0
:failed
echo Setup did not finish. Check the error above before retrying.
pause
exit /b 1
