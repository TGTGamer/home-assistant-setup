# ------------------------------------------------------------------------------
# File: ha-config/desktop/windows/Install.ps1
# Project: home-assistant-setup
# Last modified: 2026-12-29
#
# Copyright 2026 TGTGamer - All Rights Reserved
#
# Licensed under the Fair Core License, Version 1.0, MIT Future License
# (FCL-1.0-MIT); you may not use this file except in compliance with the
# License in the LICENSE file at the root of this repository. Each version
# becomes available under the MIT license on the second anniversary of the
# date it is made available.
#
# You must not move, change, disable, or circumvent any license key
# functionality in this software, or modify it to remove protected
# functionality.
#
# Contributions are made under the TGTGamer Cooperation Commitment in
# CONTRIBUTING.md, and everyone taking part follows CODE_OF_CONDUCT.md.
#
# DELETING THIS NOTICE AUTOMATICALLY VOIDS YOUR LICENSE
# ------------------------------------------------------------------------------

#Requires -RunAsAdministrator
$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:ProgramFiles 'Home Desktop Monitor'
$task = 'Home Desktop Monitor'
if (![Environment]::Is64BitProcess) { throw 'Use 64-bit Windows PowerShell.' }
$privateFile = Join-Path $PSScriptRoot 'settings.json'
if (Test-Path -LiteralPath "$folder/settings.bin") {
    if (Test-Path -LiteralPath $privateFile) {
        Add-Type -AssemblyName System.Security
        $saved = [Security.Cryptography.ProtectedData]::Unprotect([IO.File]::ReadAllBytes("$folder/settings.bin"),$null,'LocalMachine')
        $current = [Text.Encoding]::UTF8.GetString($saved) | ConvertFrom-Json
        $incoming = Get-Content -LiteralPath $privateFile -Raw | ConvertFrom-Json
        if ($current.client -ne $incoming.client -or $current.key -cne $incoming.key) {
            throw 'Bundle does not match the installed PC. Nothing changed.'
        }
    }
    & "$PSScriptRoot/Update.ps1"
    if (Test-Path -LiteralPath $privateFile) { Remove-Item -LiteralPath $privateFile }
    & "$PSScriptRoot/Streaming.ps1"
    return
}
if (Test-Path $folder) { throw 'Incomplete installation. Check the existing monitor folder.' }
if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) { throw 'Task already exists.' }
$settings = Get-Content -LiteralPath "$PSScriptRoot/settings.json" -Raw | ConvertFrom-Json
if ($settings.key -notmatch '^[0-9a-f]{64}$' -or $settings.client -notin 'windows','second') { throw 'Invalid settings.' }
if ($settings.adapter) {
    $wired = Get-NetAdapter -Physical | Where-Object { ($_.MacAddress -replace '[:-]','') -eq $settings.adapter }
    if (!$wired) { throw 'This setup belongs to a different Ethernet adapter. Check the bundle.' }
}
New-Item -ItemType Directory -Path $folder | Out-Null
try {
    & "$env:SystemRoot\System32\icacls.exe" $folder /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot protect installation folder.' }
    Copy-Item -LiteralPath "$PSScriptRoot/Monitor.ps1" -Destination $folder
    Add-Type -AssemblyName System.Security
    $plain = [Text.Encoding]::UTF8.GetBytes(($settings | ConvertTo-Json -Compress))
    $encrypted = [Security.Cryptography.ProtectedData]::Protect($plain,$null,'LocalMachine')
    [IO.File]::WriteAllBytes("$folder\settings.bin",$encrypted)
    $action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument ('-NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "' + $folder + '\Monitor.ps1"')
    $options = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $task -Action $action -Trigger (New-ScheduledTaskTrigger -AtStartup) -User 'SYSTEM' -RunLevel Highest -Settings $options | Out-Null
    Start-ScheduledTask -TaskName $task
    Start-Sleep -Seconds 5
    if ((Get-ScheduledTask -TaskName $task).State -ne 'Running') { throw 'Monitor did not start. Check the PowerShell policy and Task Scheduler.' }
} catch {
    Unregister-ScheduledTask -TaskName $task -Confirm:$false -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $folder -Recurse -Force
    throw
}
Remove-Item -LiteralPath "$PSScriptRoot/settings.json"
Write-Host 'Monitor started. Check the Desktop dashboard for a Windows check-in.'
& "$PSScriptRoot/Streaming.ps1"
