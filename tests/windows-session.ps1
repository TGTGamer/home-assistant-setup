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
$functions = $ast.FindAll({param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -in 'Confirm-DesktopPower','Get-PromptDecision'}, $true)
foreach ($fn in $functions) { . ([scriptblock]::Create($fn.Extent.Text)) }
function Get-DesktopSession { return $script:sessions.Dequeue() }
function Request-DesktopApproval { return $script:answer }
foreach ($case in @(
    @($true,32000,60,'approved'), @($true,1,5,'cancelled'),
    @($false,32000,60,'blocked'), @($true,32000,2,'blocked'), @($true,32000,95,'blocked')
)) {
    if ((Get-PromptDecision $case[0] $case[1] $case[2]) -ne $case[3]) { throw 'Unexpected timeout decision' }
}
foreach ($action in 'shutdown','restart','cachyos') {
    foreach ($case in @(
        @('Locked','none','Locked',1,'approved'),
        @('Locked','none','Unlocked',1,'blocked'),
        @('Signed out','none','Signed out',1,'approved'),
        @('Signed out','none','Unlocked',1,'blocked'),
        @('Unknown','none','Unknown',1,'blocked'),
        @('Disconnected','none','Disconnected',1,'blocked'),
        @('Unlocked','blocked','Unlocked',1,'blocked'),
        @('Unlocked','cancelled','Unlocked',1,'cancelled'),
        @('Unlocked','approved','Unlocked',1,'approved'),
        @('Unlocked','approved','Unlocked',2,'cancelled'),
        @('Unlocked','approved','Locked',1,'blocked')
    )) {
        $script:sessions = [Collections.Queue]::new()
        $script:sessions.Enqueue(@{State=$case[0];Id=1;Logon=1;LastInput=1})
        $script:sessions.Enqueue(@{State=$case[2];Id=1;Logon=1;LastInput=$case[3]})
        $script:answer = $case[1]
        if ((Confirm-DesktopPower $action) -ne $case[4]) { throw "Unexpected decision for $action $case" }
    }
}
Write-Host 'All 38 simulated session and timeout decisions passed.'
