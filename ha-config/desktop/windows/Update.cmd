@rem Licensed under FCL-1.0-MIT. See LICENSE in the project root.
@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Update.ps1"
pause
