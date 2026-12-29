# ------------------------------------------------------------------------------
# File: tests/windows-session.ps1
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

$ErrorActionPreference = 'Stop'
$monitor = Get-Content -Raw "$PSScriptRoot/../ha-config/desktop/windows/Monitor.ps1"
$ast = [System.Management.Automation.Language.Parser]::ParseInput($monitor,[ref]$null,[ref]$null)
# Compile the interop declaration only. Never start the monitor or invoke power commands.
$native = $monitor.Split([string[]]@("Add-Type -TypeDefinition @'"),[StringSplitOptions]::None)[1]
Add-Type -TypeDefinition ($native.Split([string[]]@("'@"),[StringSplitOptions]::None)[0])
$function = $ast.Find({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Confirm-DesktopPower'}, $true)
. ([scriptblock]::Create($function.Extent.Text))
function Get-DesktopSession { return $script:sessions.Dequeue() }
function Request-DesktopApproval { return $script:answer }
foreach ($case in @(
    @('Locked','shutdown','none','Locked','approved'),
    @('Locked','shutdown','none','Unlocked','blocked'),
    @('Locked','restart','none','Locked','blocked'),
    @('Signed out','shutdown','none','Signed out','approved'),
    @('Signed out','shutdown','none','Unlocked','blocked'),
    @('Unknown','shutdown','none','Unknown','blocked'),
    @('Disconnected','shutdown','none','Disconnected','blocked'),
    @('Unlocked','shutdown','timed out','Unlocked','timed out'),
    @('Unlocked','shutdown','cancelled','Unlocked','cancelled'),
    @('Unlocked','shutdown','approved','Unlocked','approved')
)) {
    $script:sessions = [Collections.Queue]::new()
    $script:sessions.Enqueue(@{State=$case[0];Id=1})
    $script:sessions.Enqueue(@{State=$case[3];Id=1})
    $script:answer = $case[2]
    if ((Confirm-DesktopPower $case[1]) -ne $case[4]) { throw "Unexpected decision for $case" }
}
Write-Host 'All 10 simulated session decisions passed.'
