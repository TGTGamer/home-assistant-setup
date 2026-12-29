# ------------------------------------------------------------------------------
# File: ha-config/desktop/windows/Update.ps1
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
$live = Join-Path $folder 'Monitor.ps1'
$backup = "$live.previous"
if (!(Test-Path -LiteralPath "$folder/settings.bin") -or !(Test-Path -LiteralPath $live)) {
    throw 'Install the original PC-specific bundle first.'
}
$registered = Get-ScheduledTask -TaskName $task -TaskPath '\'
if ($registered.Actions.Arguments -notlike "*$live*") { throw 'Unexpected task configuration.' }
$source = Join-Path $PSScriptRoot 'Monitor.ps1'
if ((Get-FileHash $live).Hash -eq (Get-FileHash $source).Hash) {
    if ($registered.State -eq 'Ready') { Start-ScheduledTask -TaskName $task -TaskPath '\' }
    Write-Host 'Monitor is already up to date.'
    return
}
function Stop-HomeMonitor {
    Stop-ScheduledTask -TaskName $task -TaskPath '\'
    for ($i = 0; $i -lt 20; $i++) {
        if ((Get-ScheduledTask -TaskName $task -TaskPath '\').State -eq 'Ready') { return }
        Start-Sleep -Milliseconds 500
    }
    throw 'Task did not stop.'
}
Copy-Item -LiteralPath $live -Destination $backup -Force
Stop-HomeMonitor
try {
    Copy-Item -LiteralPath $source -Destination $live -Force
    Start-ScheduledTask -TaskName $task -TaskPath '\'
    Start-Sleep -Seconds 6
    if ((Get-ScheduledTask -TaskName $task -TaskPath '\').State -ne 'Running') {
        throw 'Updated task did not start.'
    }
} catch {
    Stop-HomeMonitor
    Copy-Item -LiteralPath $backup -Destination $live -Force
    Start-ScheduledTask -TaskName $task -TaskPath '\'
    throw
}
Write-Host 'Monitor updated. Check the session label on the Desktop dashboard.'
