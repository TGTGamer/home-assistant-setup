# ------------------------------------------------------------------------------
# File: ha-config/desktop/windows/Streaming.ps1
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

function Install-StreamPackage([string]$Package) {
    Write-Host "Checking $Package via WinGet..."
    & winget.exe install --exact --id $Package --source winget --silent --disable-interactivity --accept-source-agreements --accept-package-agreements
    # WinGet returns APPINSTALLER_CLI_ERROR_UPDATE_NOT_APPLICABLE when current.
    if ($LASTEXITCODE -notin 0, -1978335189) { throw "WinGet failed for $Package ($LASTEXITCODE)." }
}

function Set-StreamAccess {
    $vpn = Get-NetAdapter -Name 'Tailscale' -ErrorAction SilentlyContinue
    if (!$vpn -or $vpn.Status -ne 'Up') {
        if (!(Test-Path "$env:ProgramFiles/Tailscale/tailscale.exe")) {
            Install-StreamPackage 'Tailscale.Tailscale'
        }
        [void](Read-Host 'Sign into Tailscale on this PC, connect, then press Enter')
        $vpn = Get-NetAdapter -Name 'Tailscale' -ErrorAction SilentlyContinue
        if (!$vpn -or $vpn.Status -ne 'Up') { throw 'Connect Tailscale and run Setup.cmd again.' }
    }
    if (Get-NetFirewallProfile -PolicyStore ActiveStore | Where-Object { $_.Enabled -ne 'True' -or $_.DefaultInboundAction -eq 'Allow' }) {
        throw 'Streaming requires Windows Firewall with default inbound blocking.'
    }
    $dir = Join-Path $env:ProgramFiles 'Sunshine'
    $exe = Join-Path $dir 'sunshine.exe'
    $guard = 'HomeDesktop-Sunshine-Setup'
    if (!(Get-NetFirewallRule -Name $guard -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -Name $guard -DisplayName 'Sunshine setup guard' -Direction Inbound -Action Block -Program $exe | Out-Null
    }
    # Keep the guard on failure. A retry removes it after verifying access.
    Install-StreamPackage 'LizardByte.Sunshine'
    if (!(Test-Path -LiteralPath $exe)) { throw 'Expected the standard Sunshine installation path.' }
    $svc = Get-Service -Name SunshineService
    if ($svc.Status -ne 'Stopped') { Stop-Service -Name SunshineService }
    $config = Join-Path $dir 'config'
    [void][IO.Directory]::CreateDirectory($config)
    $file = Join-Path $config 'sunshine.conf'
    $lines = @()
    if (Test-Path -LiteralPath $file) {
        $lines = @([IO.File]::ReadAllLines($file))
        if ($lines -match '^\s*(port|bind_address)\s*=\s*\S+') {
            throw 'Custom Sunshine ports or bindings detected. Review before enabling streaming.'
        }
        Copy-Item -LiteralPath $file -Destination "$file.previous" -Force
    }
    $lines = @($lines | Where-Object { $_ -notmatch '^\s*(upnp|origin_web_ui_allowed|address_family)\s*=' })
    $lines += 'upnp = disabled','origin_web_ui_allowed = pc','address_family = ipv4'
    [IO.File]::WriteAllLines($file,[string[]]$lines,[Text.UTF8Encoding]::new($false))

    # The vendor creates broad program exceptions on installation and upgrades.
    Get-NetFirewallApplicationFilter -Program $exe | Get-NetFirewallRule |
        Where-Object { $_.Direction -eq 'Inbound' -and $_.Action -eq 'Allow' } |
        Disable-NetFirewallRule | Out-Null
    foreach ($protocol in 'TCP','UDP') {
        $name = "HomeDesktop-Sunshine-$protocol"
        $ports = if ($protocol -eq 'TCP') { '47984','47989','48010' } else { '47998-48000','48002','48010' }
        Get-NetFirewallRule -Name $name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
        New-NetFirewallRule -Name $name -DisplayName "Sunshine over Tailscale $protocol" -Program $exe -Action Allow -Direction Inbound -InterfaceAlias $vpn.Name -RemoteAddress '100.64.0.0/10' -Protocol $protocol -LocalPort $ports | Out-Null
    }
    Set-Service -Name SunshineService -StartupType Automatic
    Start-Service -Name SunshineService
    Remove-NetFirewallRule -Name $guard
    $address = Get-NetIPAddress -InterfaceAlias $vpn.Name -AddressFamily IPv4 | Select-Object -First 1 -ExpandProperty IPAddress
    Write-Host "Add this Tailscale address in Moonlight: $address"
}

Set-StreamAccess
Install-StreamPackage 'MoonlightGameStreamingProject.Moonlight'
Write-Host 'Open https://localhost:47990 on this PC to set up Sunshine and pair Moonlight.'
