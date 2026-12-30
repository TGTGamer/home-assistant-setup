# ------------------------------------------------------------------------------
# File: ha-config/desktop/remote/BootTask.ps1
# Project: home-assistant-setup
# Last modified: 2026-12-30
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
param([Parameter(Mandatory)][ValidatePattern('^S-1-5-21-[0-9-]+$')][string]$UserSid)
$ErrorActionPreference = 'Stop'

# If UAC used another administrator, keep the original desktop user's SID.
$account = [Security.Principal.SecurityIdentifier]::new($UserSid).Translate([Security.Principal.NTAccount]).Value
$name = 't3code-' + $account.Replace('\','-')
$normal = Get-ScheduledTask -TaskName $name -TaskPath '\'
$owner = $normal.Principal.UserId
if ($owner -ne $UserSid -and $owner -ne $account) { throw 'Unexpected T3 task owner.' }
if ($normal.Principal.RunLevel -ne 'Limited' -or $normal.Actions.Count -ne 1) {
    throw 'Unexpected T3 task permissions or action count.'
}
$source = $normal.Actions[0]
$console = Join-Path $env:SystemRoot 'System32\conhost.exe'
if ($source.Execute -ne $console -or $source.Arguments -notlike '--headless *"t3code-task.xml"') {
    throw 'Unrecognised T3 launcher. Keeping only the normal sign-in task.'
}
$bootName = "$name-PreLogin"
$description = 'Home desktop: limited T3 boot attempt with sign-in fallback'
$existing = Get-ScheduledTask -TaskName $bootName -TaskPath '\' -ErrorAction SilentlyContinue
if ($existing -and $existing.Description -ne $description) { throw 'Unexpected existing task.' }

# Reuse the vendor launcher and its single-instance lock. Never run T3 as SYSTEM.
$action = New-ScheduledTaskAction -Execute $console -Argument $source.Arguments -WorkingDirectory $source.WorkingDirectory
$principal = New-ScheduledTaskPrincipal -UserId $UserSid -LogonType S4U -RunLevel Limited
$trigger = New-ScheduledTaskTrigger -AtStartup
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName $bootName -TaskPath '\' -Description $description -Action $action -Principal $principal -Trigger $trigger -Settings $settings -Force | Out-Null
$installed = Get-ScheduledTask -TaskName $bootName -TaskPath '\'
if ($installed.Principal.RunLevel -ne 'Limited' -or $installed.Principal.LogonType -ne 'S4U' -or !$installed.Settings.Enabled) {
    throw 'Boot task verification failed.'
}
